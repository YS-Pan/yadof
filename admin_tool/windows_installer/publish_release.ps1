# Run after the selected acceptance checks and release_metadata.py from the repository root.
$ErrorActionPreference = 'Stop'
$tag = "v$env:YADOF_VERSION"
$api = "repos/$env:GH_REPO/releases"
$files = @(Get-ChildItem -LiteralPath dist -File)
if (-not $env:GITHUB_SHA -or -not $env:YADOF_VERSION -or -not $files.Count) {
    throw 'Missing release identity or artifacts'
}

# A draft can exist while /releases/tags/{tag} still returns 404.
$ids = @(gh api "$($api)?per_page=100" --paginate --jq ".[] | select(.tag_name == `"$tag`") | .id")
if ($LASTEXITCODE -ne 0 -or $ids.Count -gt 1) { throw 'Cannot uniquely identify the release' }
if ($ids.Count) {
    $draft = gh api "$api/$($ids[0])" | ConvertFrom-Json
} else {
    $draft = gh api $api --method POST -f "tag_name=$tag" -f "target_commitish=$env:GITHUB_SHA" `
        -f "name=Yadof $env:YADOF_VERSION" -F draft=true -F 'body=@temp/q/release-notes.md' | ConvertFrom-Json
}
if ($LASTEXITCODE -ne 0 -or -not $draft.id -or -not $draft.draft -or
    $draft.tag_name -ne $tag -or $draft.target_commitish -ne $env:GITHUB_SHA) {
    throw 'Expected an unpublished draft for this exact tag and commit'
}
$upload = "https://uploads.github.com/$api/$($draft.id)/assets"
if ($draft.upload_url.Split('{')[0] -ne $upload) { throw 'Unexpected upload destination' }
if ($draft.assets | Where-Object { $_.name -notin $files.Name }) { throw 'Unexpected draft asset' }

foreach ($file in $files) {
    $digest = 'sha256:' + (Get-FileHash -Algorithm SHA256 -LiteralPath $file.FullName).Hash.ToLowerInvariant()
    $existing = $draft.assets | Where-Object { $_.name -eq $file.Name }
    if ($existing) {
        if ($existing.state -eq 'uploaded' -and $existing.digest -eq $digest) { continue }
        gh api "$api/assets/$($existing.id)" --method DELETE
        if ($LASTEXITCODE -ne 0) { throw "Could not replace draft asset $($file.Name)" }
    }
    $uri = $upload + '?name=' + [uri]::EscapeDataString($file.Name)
    $asset = Invoke-RestMethod -Method Post -Uri $uri -InFile $file.FullName `
        -Headers @{ Authorization = "Bearer $env:GH_TOKEN" } -ContentType 'application/octet-stream'
    if ($asset.id -and -not $asset.digest) {
        $asset = gh api "$api/assets/$($asset.id)" | ConvertFrom-Json
        if ($LASTEXITCODE -ne 0) { throw 'Asset lookup failed' }
    }
    if ($asset.state -ne 'uploaded' -or $asset.name -ne $file.Name -or $asset.digest -ne $digest) {
        throw "Upload verification failed for $($file.Name)"
    }
    Write-Output "Verified $($file.Name)"
}

gh api "$api/$($draft.id)" --method PATCH -F 'body=@temp/q/release-notes.md' `
    -F draft=false -f make_latest=true --jq .html_url
if ($LASTEXITCODE -ne 0) { throw 'Release publication failed' }
