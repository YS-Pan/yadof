# Module blueprint: administrator cluster configuration

The root `admin_config.pyw` imports `admin_tool.cluster_config.app`. Administrator
code stays outside the user wheel and core imports; MSI stages the launcher,
administrator subtree and a relative private-runtime `yadof-admin.exe` launcher.

`model.py` owns typed settings, STCP proxy/visitor collections, validation, native
Condor generation, frpc TOML serialization/import, legacy metadata cleanup and
ClassAd adaptation. GUI state JSON stores selections/topology without credentials;
native FRP configuration alone owns secrets. Role and execution are independently
selectable, except worker requires execution. LAN uses selected local IPv4 and an
explicit manager endpoint. STCP uses shared ports, loopback private addresses and
one common private-network name, with unique node ports and symmetric visitors.
CCB is cleared. Runtime eviction owns PREEMPT, STARTD.PREEMPT and retirement policy.
CPU, memory and disk declarations are positive integers and reflect the
administrator's scheduling policy independently of detected host capacity.

The Python tab defaults to the private interpreter beside the installed
administrator entry. It prefers `R:/Temp` on an available local R: drive and
otherwise uses the ProgramData scratch directory. Old state JSON receives
missing defaults through Settings and retains explicit scratch paths.
Interpreter inspection runs the selected executable and reports its actual prefix,
version and optional task dependencies. Work directories are validated separately
from runtime directories.

`package_runtime.py` invokes pip in the MSI's private Python independently of the
job interpreter selected in the form. It accepts a package name and optional
exact version, verifies version-qualified removals, and serializes changes to
the prefix. The GUI reports completion through its Tk event queue. The window
title uses the installed yadof version.

`python_runtime.py` prepares the native STARTER Python verb and its machine-wide
registry command. An existing .py ProgID keeps its Open action and receives the
dedicated Yadof verb. A machine without a .py type receives Yadof.PythonScript.
The native verb invokes the selected interpreter directly with quoted script and
argument placeholders. Loaded legacy yadof_job.exe assignments are removed.
The default TEMP/TMP values merge with raw native job environment entries so
existing macro references retain their evaluation boundary. Explicit
submit-file values retain precedence. Registry plans include exact previous
default values and newly created keys for rollback and concurrent-change checks.

`runtime.py` discovers effective native configuration sources, builds a single-local
plan, validates it using native parsers, snapshots file/lifecycle state, applies
atomically per file, and rolls back on failure. Dynamic includes are rejected.
LOCAL_CONFIG_FILE uses existing Windows short directory paths when needed because
its parser splits on whitespace. Legacy cleanup reads backslash continuations with
their assignments, removes loaded YADOF_* metadata and attribute list entries, and
keeps native job wrapper paths. A remaining macro dependency reports the source
file, line, and referenced name before files are applied. Staging, backups and JSON
live below ACL-restricted ProgramData/Yadof.

The PowerShell helper manages the local condor service and Yadof-frpc startup task,
and prepares directory ACLs for slot accounts. Runtime and base-prefix directories
receive inherited Users RX, work directories receive inherited Modify, and necessary
ancestors receive non-inheritable Traverse. Existing sufficient grants are reused.
Failed application restores existing directory DACLs, registry values, files and
lifecycle. Newly created work directories and data remain. The FRP task runs as
SYSTEM. Leaving clears routing, disables local components and retains data.

Python-only application uses the effective native EXECUTE directory and preserves
other saved fields and native network/resource/policy settings. It restarts the
local condor service only when it was running and keeps the FRP lifecycle
independent. Full application still owns the complete form. Both operations hold
one cross-process configuration lock throughout preparation, publication and
rollback. The backup records native source bytes, registry state and existing ACLs.

Tk stays on the main thread. Loading, polling and application run on workers and
return through a queue. Polling is scheduled every ten seconds and never overlaps
itself or an apply. Tab selection is independent of connection mode. A single save
applies the complete form. Local address files remain readable during collector
failure, which clears stale rows. No Machine column appears. Offline tests use
synthetic native configs, isolated registry keys, competing processes and
deterministic lifecycle failures. MSI acceptance constructs all four tabs and
checks the installed interpreter default and native binding plan.
