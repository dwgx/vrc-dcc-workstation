# Real Editor runtime fixture

This is a finite, synthetic regression, not an SDK Build, MCP transport test,
client test or evidence that a real owner's garment fits. The fixture is source
only; no licensed SDK, vendor meshes, private configuration or generated assets
are redistributed.

## Run with a local Editor

Prepare a new, disposable Unity 2022.3 project directory with **empty** `Assets`,
`ProjectSettings/ProjectVersion.txt`, and `Packages/manifest.json`. Use your
legitimately installed VRChat base/avatars SDK, Modular Avatar, NDMF, CoplayDev
and compatible Unity packages. Resolve their transitive dependencies, including
required built-in modules (for example Video and Android JNI). Embed the exact
checkout's `unity/vrc-dcc-tools` at `Packages/com.vrc-dcc.tools`. Do not copy
an owner's Assets, Library, credentials, or runtime settings. Do not import a
second bridge or change an existing project's configuration.

Create `FixtureOnly.marker` at the disposable project root with exactly
`synthetic fixture; no production assets`. The runner refuses a nonempty Assets
directory, prior Library/Temp, missing marker, or mismatched DCC package sources.
Keep other Editor instances closed for this experiment. With an installed
compatible Editor, invoke from the station checkout:

```sh
python -B tests/run_unity_runtime_fixture.py --project /path/to/disposable-project --editor /path/to/Unity
```

The runner copies only the synthetic C# test into the new project, starts a
bounded batch process, and checks the exit code, exact fixture case list,
Unity version, receipt and DCC source hashes. It does not install dependencies,
configure global clients, start a provider server or publish an avatar. The
provider's own batch-mode behavior is a separate prerequisite. Do not enable
provider batch auto-start for this fixture. Preserve the project,
`fixture-unity.log` and `fixture-candidate.json` on failure.

## What is actually exercised

- Exact active-scene avatar descriptor identity, duplicate names, conflicting
  arguments, same-path POLICY changes and malformed policy fields.
- Prefab identity checks, finite hips constraints and refusal to override
  the configured expected height. A matching token is not fit approval.
- Actual Unity animation clip inspection, including ambiguous sibling paths
  and missing root-level BlendShape bindings.
- Real MA/NDMF processing of a generated synthetic avatar, checking the
  resulting menu, parameters and FX controller. AnimatorControllerPlayable
  evaluates outfit A/B/off, round trips, invalid selector values and a
  separately toggled accessory. The source assets must remain byte-identical.

An empty non-avatar object may be pruned by NDMF; the fixture deliberately
uses a renderable synthetic accessory instead. The result establishes
generated-controller behavior for this limited test only, not rendering,
networked parameters, PhysBone, VRCFury, SDK build or client acceptance.
All publishing and model-promotion flags remain false.

## Scope of automated tests

The ordinary hosted CI checks the receipt contract and policy regressions.
It does not contain a Unity installation or run the licensed Editor fixture.
The local Editor experiment is a separate verification domain, as is the
existing Blender fixture in `tests/blender_measurement_fixture.py`.
An agent without these executables should record NOT_RUN, not synthesize a pass.

See [repair first](REPAIR_FIRST.md) and [installation](INSTALL_TRANSACTION.md).
