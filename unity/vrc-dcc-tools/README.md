# VRC DCC Tools (`com.vrc-dcc.tools`)

Named 改模 MCP tools on the **existing** CoplayDev HTTP server (`http://127.0.0.1:8080/mcp`). Not a second MCP. Not EditorEye. Not `execute_code` as the default path.

Requires Unity **2022.3**, CoplayDev `com.coplaydev.unity-mcp`, Modular Avatar, VRChat Avatars SDK. `AutoRegister=true`, Group `core`.

Requires a verified avatar project, compatible installed dependencies and an explicit per-avatar overlay. See the [transactional installer](../../docs/INSTALL_TRANSACTION.md); preview the exact target with the Editor closed, and apply only within the owner's authorization. It changes manifest/POLICY bytes only, not client configuration.

After import and compilation, use the existing provider's explicit project-scoped connection. This DCC package does not start MCP on load or change EditorPrefs. Inspect the provider's own startup/configuration behavior separately; do not authorize an automatic global client rewrite. Discover the actual named tools and verify project, scene and descriptor before using them.

For reproducible Editor/MA/NDMF evidence, see [runtime fixture](../../docs/RUNTIME_FIXTURE.md).

## Tools

| Tool | Refuses / dumps |
|---|---|
| `vrc_audit` | bits, missOT, nipples, GoGo Base. `fitted=false`. ErrorResponse `PLAYING` / `NO_DESC` / `MISS_OT` |
| `vrc_ma_wiring` | every MergeAnimator enabled/mode/layer |
| `vrc_ot_inventory` | ObjectToggle miss via `AvatarObjectReference.Get` |
| `vrc_dangling_params` | FX params with no menu/PB/contact driver (skip `VF*`) |
| `vrc_clip_missing_paths` | source FX bindings whose Transform is missing |
| `vrc_prefab_identity` | `NEED_PREFAB_PATH` without `prefabPath`; `NO_BODY_PREFAB` if token mismatch |
| `vrc_pose_bounds` | BakeMesh vs Humanoid bone; wrist `dRH≈0`; weight-0 ParentConstraint |
| `vrc_leftover_menu` | MenuItem / OT / MA param after Owner hand-delete (`POLICY leftover_needles`) |

None of these instantiate a wardrobe prefab. The station HTTP client applies the exact shipped tool registry and local POLICY allow/deny rules; these are not a global access-control filter for provider-native calls. The Editor handlers check the selected descriptor and active scene, reject conflicting identity arguments, and refresh changed POLICY content. Prefab token/hips checks are advisory identity evidence, never fitting approval.

## Python (station, no Unity write)

```
python maps/handshake.py <avatar>
python maps/gate.py <avatar> begin <review-id>
python maps/gate.py <avatar> consume-sku <booth-id>
python maps/gate.py <avatar> reset
```

Playbook: `skills/vrc-dcc/references/slice-loop.md`.
