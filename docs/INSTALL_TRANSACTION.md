# Offline installation: inspect, apply, recover

The portable installer changes only `Packages/manifest.json` and
`Assets/VrcDcc/POLICY.json`. It does not launch Unity, resolve packages, modify
Editor preferences, generate a Cursor rule or publish an Avatar. The installed
Editor package has its own lifecycle. The DCC package itself does not start
a provider or change EditorPrefs on import. The [synthetic Editor fixture](RUNTIME_FIXTURE.md)
tests named handlers and a generated wardrobe against explicitly installed packages;
it does not certify package resolution or MCP/client behavior in the owner's project.
Those owner-project checks remain NOT_RUN until separately executed.

## Explicit identity, not the folder basename

Use the current user's project, saved scene and observed root name. A map id is
not a Unity root name. Existing `maps/<id>/POLICY.json` must match that explicit
id/root. Do not invent a root just to pass preflight. The file check establishes
consistency, not proof of a live Descriptor. Documents-based projects are allowed.

From the selected Avatar project directory, with the Editor normally closed:

```sh
python /path/to/station/scripts/install_dcc_tools.py --project . --station /path/to/station --avatar my-avatar --scene Assets/avatar.unity --root-name AvatarRoot
```

Default is a read-only plan. Inspect the target paths and hashes. Only after the
owner has authorized this installation, repeat with `--apply`. PowerShell users
can use `install-vrc-dcc-tools.ps1 -Avatar my-avatar -Scene Assets/avatar.unity
-RootName AvatarRoot`; it is also dry-run unless `-Apply` is supplied. Paths are
arguments, not interpolated shell code. Existing conflicting dependencies or
POLICY files are refused, not force-copied. Repeating an identical install is
`NO_CHANGE`. Embedded packages are refused because Unity can prefer them over
the manifest dependency.

## Transaction and rollback

A project-local exclusive lock coordinates this installer. Source package,
scene, version, policy and both destination preimages are rechecked immediately
before writes. Private receipts default to station `Reports/installs/`, outside
the Avatar tree. A PREPARED journal contains original bytes before the first
write; each file is replaced atomically. COMMITTED means file bytes match the
plan, **not** successful package resolution or a working avatar.

```sh
python /path/to/station/scripts/install_dcc_tools.py --project . --rollback /path/to/private-receipt.json
```

Rollback validates every current destination before changing any. Unexpected
owner edits cause refusal rather than being erased. The original file bytes are
restored; a newly created policy file is removed. Empty created directories may
remain. No paid content or scene file is deleted. This is not rollback of Unity's
later package resolution, Library cache, meta generation or arbitrary user edits.

If an install or rollback is interrupted, retain its receipt and lock. Recovery
accepts only the recorded before/after states and fixed two-file write set. A
`RECOVERY_REQUIRED` result must not be hidden by retrying a new installation.
Only after independently confirming the recorded process stopped and that the
project is exclusively held, use the same rollback command plus `--recover-lock`.
That flag explicitly releases only a lock pointing to the selected unfinished
receipt. Do not infer that a lock is stale from age or PID alone.

The lock does not stop other programs editing files. Keep the Editor closed and
hold exclusive ownership. Per-file atomic replacement is not a multi-file OS
transaction or a malicious-filesystem security boundary.

## Strict MCP routing after installation

The optional station HTTP client now requires `--instance Name@hash16`,
`--project-root /absolute/project`, and `--scene Assets/avatar.unity`, in addition
to a current map POLICY and JOB lease. It checks provider-reported instance,
project, scene, Edit/ready state and session continuity before the named call,
then rechecks lease identity and POLICY. It refuses arbitrary `vrc_*` prefixes;
the registry must exactly match this checkout's shipped C# registrations.

This resource shape was derived from the locally reviewed CoplayDev 10.3.0
adapter. Unsupported provider schemas fail closed; do not downgrade a working
installation to the old manifest example. These checks are provider preflight,
not an atomic scene lock or proof of correct geometry. Never install a second
bridge just to satisfy the checker. The client may discover tools without a
mutation; it cannot prove that an arbitrary provider is trustworthy.

## Evidence

Disposable-project tests cover both the Python API and the real PowerShell
wrapper, conflict and identity rejection, mid-write failure, receipt failure,
rollback drift and explicit recovery. No real avatar is used by these tests.

References: [Unity 2022.3 project manifest](https://docs.unity3d.com/2022.3/Documentation/Manual/upm-manifestPrj.html)
and [Python os.replace](https://docs.python.org/3/library/os.html#os.replace).
