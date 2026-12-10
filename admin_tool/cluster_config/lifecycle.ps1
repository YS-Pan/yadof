param(
    [ValidateSet('Snapshot','Stop','Start','Restore','Protect','ExecuteAcl','PythonAcl','StopPython','StartPython')][string]$Action,
    [string]$PlanPath,
    [string]$TargetPath
)
$ErrorActionPreference = 'Stop'
$OutputEncoding = [Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = $OutputEncoding
$taskName = 'Yadof-frpc'
function Stop-Condor {
    $service = Get-Service -Name condor -ErrorAction Stop
    if ($service.Status -ne 'Stopped') {
        Stop-Service -Name condor -Force
        $service.WaitForStatus('Stopped', [TimeSpan]::FromSeconds(45))
    }
}
function Stop-FrpcTask {
    $task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    if ($task) {
        Stop-ScheduledTask -TaskName $taskName
        $deadline = [datetime]::UtcNow.AddSeconds(20)
        while ((Get-ScheduledTask -TaskName $taskName).State -eq 'Running') {
            if ([datetime]::UtcNow -gt $deadline) { throw 'The managed frpc task did not stop' }
            Start-Sleep -Milliseconds 200
        }
    }
}
function Grant-PythonAccess($target) {
    $path = [IO.Path]::GetFullPath($target.path)
    if (-not (Test-Path -LiteralPath $path)) {
        New-Item -Path $path -ItemType Directory -Force | Out-Null
    }
    $rights = [Security.AccessControl.FileSystemRights]$target.rights
    $inheritance = [Security.AccessControl.InheritanceFlags]'ContainerInherit,ObjectInherit'
    $permission = '(OI)(CI)RX'
    if ($target.rights -eq 'Traverse') {
        $inheritance = [Security.AccessControl.InheritanceFlags]::None
        $permission = '(X)'
    } elseif ($target.rights -eq 'Modify') {
        $permission = '(OI)(CI)M'
    }
    $acl = Get-Acl -LiteralPath $path
    $rules = $acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier])
    $present = @($rules | Where-Object {
        $_.IdentityReference.Value -eq 'S-1-5-32-545' -and
        $_.AccessControlType -eq 'Allow' -and
        ($_.FileSystemRights -band $rights) -eq $rights -and
        ($_.InheritanceFlags -band $inheritance) -eq $inheritance
    })
    if (-not $present.Count) {
        & icacls.exe $path /grant ('*S-1-5-32-545:' + $permission) | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Cannot grant Python job access to $path" }
    }
}
function Restore-PythonAccess($snapshot) {
    foreach ($original in @($snapshot.python_acl) | Sort-Object { $_.path.Length } -Descending) {
        if ($original.existed) {
            $acl = Get-Acl -LiteralPath $original.path
            $acl.SetSecurityDescriptorSddlForm($original.sddl, [Security.AccessControl.AccessControlSections]::Access)
            Set-Acl -LiteralPath $original.path -AclObject $acl
        }
    }
}
switch ($Action) {
    'Protect' {
        $identity = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
        $acl = New-Object Security.AccessControl.DirectorySecurity
        $acl.SetAccessRuleProtection($true, $false)
        foreach ($sid in @($identity, 'S-1-5-18', 'S-1-5-32-544') | Select-Object -Unique) {
            $principal = New-Object Security.Principal.SecurityIdentifier($sid)
            $rule = New-Object Security.AccessControl.FileSystemAccessRule($principal, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
            $acl.AddAccessRule($rule)
        }
        Set-Acl -LiteralPath $TargetPath -AclObject $acl
    }
    'ExecuteAcl' {
        & icacls.exe $TargetPath /grant '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-545:(OI)(CI)M' | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Cannot grant HTCondor execute-directory permissions' }
    }
    'PythonAcl' {
        $plan = Get-Content -LiteralPath $PlanPath -Raw -Encoding UTF8 | ConvertFrom-Json
        foreach ($original in $plan.python_acl) {
            if ($original.existed -and (Get-Acl -LiteralPath $original.path).Sddl -ne $original.sddl) {
                throw "Permissions changed during validation $($original.path)"
            }
        }
        foreach ($target in $plan.acl_targets) { Grant-PythonAccess $target }
    }
    'Snapshot' {
        $service = Get-CimInstance Win32_Service -Filter "Name='condor'"
        if (-not $service) { throw 'HTCondor Windows service condor is not installed' }
        $task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
        $snapshot = @{ startMode=$service.StartMode; running=($service.State -eq 'Running'); taskXml=$null; taskRunning=$false }
        if ($PlanPath) {
            $plan = Get-Content -LiteralPath $PlanPath -Raw -Encoding UTF8 | ConvertFrom-Json
            $snapshot.python_only = [bool]$plan.python_only
            $snapshot.python_acl = @($plan.acl_targets | ForEach-Object {
                $exists = Test-Path -LiteralPath $_.path
                @{ path=$_.path; existed=$exists; sddl=$(if ($exists) { (Get-Acl -LiteralPath $_.path).Sddl } else { $null }) }
            })
        }
        if ($task) {
            $snapshot.taskXml = Export-ScheduledTask -TaskName $taskName
            $snapshot.taskRunning = ($task.State -eq 'Running')
        }
        $snapshot | ConvertTo-Json -Compress
    }
    'Stop' {
        Stop-Condor
        Stop-FrpcTask
    }
    'StopPython' { Stop-Condor }
    'StartPython' {
        $snapshot = Get-Content -LiteralPath $PlanPath -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($snapshot.running) {
            Start-Service -Name condor
            (Get-Service condor).WaitForStatus('Running', [TimeSpan]::FromSeconds(45))
        }
    }
    'Start' {
        $plan = Get-Content -LiteralPath $PlanPath -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($plan.detached) {
            Set-Service -Name condor -StartupType Disabled
            $task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
            if ($task) { Disable-ScheduledTask -TaskName $taskName | Out-Null }
            break
        }
        if ($plan.mode -eq 'frp') {
            $taskAction = New-ScheduledTaskAction -Execute $plan.frpc_exe -Argument ('-c "' + $plan.frpc_config + '"') -WorkingDirectory (Split-Path -Parent $plan.frpc_exe)
            $trigger = New-ScheduledTaskTrigger -AtStartup
            $principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
            $settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
            Register-ScheduledTask -TaskName $taskName -Action $taskAction -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
            Start-ScheduledTask -TaskName $taskName
            Start-Sleep -Seconds 2
            if ((Get-ScheduledTask -TaskName $taskName).State -ne 'Running') { throw 'frpc task did not stay running; check frpc configuration and token-file permissions' }
        } else {
            $task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
            if ($task) { Disable-ScheduledTask -TaskName $taskName | Out-Null }
        }
        Set-Service -Name condor -StartupType Automatic
        Start-Service -Name condor
        (Get-Service condor).WaitForStatus('Running', [TimeSpan]::FromSeconds(45))
    }
    'Restore' {
        $snapshot = Get-Content -LiteralPath $PlanPath -Raw -Encoding UTF8 | ConvertFrom-Json
        Stop-Condor
        Restore-PythonAccess $snapshot
        if ($snapshot.python_only) {
            if ($snapshot.running) { Start-Service -Name condor }
            break
        }
        $task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
        if ($task) {
            Stop-FrpcTask
            Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
        }
        if ($snapshot.taskXml) {
            Register-ScheduledTask -TaskName $taskName -Xml $snapshot.taskXml -Force | Out-Null
            if ($snapshot.taskRunning) { Start-ScheduledTask -TaskName $taskName }
        }
        $startMode = @{ Auto='Automatic'; Manual='Manual'; Disabled='Disabled' }[$snapshot.startMode]
        Set-Service -Name condor -StartupType $startMode
        if ($snapshot.running) { Start-Service -Name condor }
    }
}
