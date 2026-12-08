# Job init (drop this folder)

Not station **install**. Same split as debugger-workstation: the skill description is a **guiding prompt** (auto-apply when the task is clearly DCC). Do not require a passphrase. Chat may be any language; this file stays English.

`INIT_QUESTIONNAIRE.md` is only when the owner asks to **bootstrap / install / set up this clone**.

## Classify (intent, not a keyword lock)

| Owner intent | Path |
|---|---|
| Initialize / install / set up **this clone** | `AGENTS.md` section 2 (questionnaire) |
| Improve / expand **this clone** (maps CLI, slices, i18n, not Unity mutate) | `docs/MAINTAIN.md` + `skills/vrc-dcc/references/maintain-loop.md`; live board gitignored `notes/HANDOFF.md` |
| Edit a VRChat avatar, clothes, menus, visemes, PhysBones, avatar Blender/Unity DCC | **This file** + `skills/vrc-dcc/references/dcc-session.md` |
| Edit or audit a VRChat **World** / Udon / scene | `skills/vrc-world` + `docs/WORLD.md` (not avatar handshake) |
| Unrelated software in **another** git root (app, web, library, non-VRC game) | **Stop.** Wrong tree. [docs/DROP_ON_AGENT.md](../docs/DROP_ON_AGENT.md) |
| Blender / Unity without VRChat avatar or Worlds intent | **Stop.** Out of scope |
| Unclear, and `session-probe` `station_memory: yes` | Job path. One question if needed. Do not dump the install questionnaire |
| Unclear, empty station, owner said “set up” | Install path |

Do **not** treat any fixed phrase as the switch. Wording varies. If the task is clearly VRChat avatar/DCC work **in this station or a named avatar project**, start. Do not wait to be named. There is **no default avatar**. `handshake.py` requires `<avatar>` from `notes/CURRENT.md` or the owner. A user-global skill copy does **not** make a random repo a DCC job.

Read [repair-first](../docs/REPAIR_FIRST.md); use current context before asking questions.

## When this clone is the DCC job

Cwd may be home, this folder, or the avatar Unity project.

1. If an actual `session-probe` tool exists, use its observed identity; otherwise verify repository/project/scene identity using available read tools. Do not invent this tool or require a particular agent harness.
2. This clone is the **station** (contract, skills, `notes/` memory). It is **not** the avatar workspace.
3. Product writes go to `local.json` `unity_project`, in **that** project's window. Home cwd must not write the avatar Unity project. Station cwd may patch **this clone** only.
4. `AGENTS.md` once (stop lines). Then station `notes/CURRENT.md` (door, not INDEX) → freeze if CURRENT names it → **must** load `skills/vrc-dcc/references/slice-loop.md` for 改模 → `python maps/handshake.py <avatar>` then `python maps/gate.py <avatar> begin <review-id>` → `python maps/review.py next <avatar>` only if the Owner did not name a slice → **one** other playbook if needed. Named `vrc_*` **only if this chat has `unityMCP`**. If Unity MCP is off or another product owns 8080: station-only, do not POST 8080. If a tool is missing in the selected project: inspect the package and use [explicit dry-run installation](../docs/INSTALL_TRANSACTION.md) only when authorized. Do not invent `execute_code`. Handshake errors require their named cause to be resolved; do not mechanically start a new chat.
5. Fingerprint: `notes/` (**when / why / what**) + REVIEW upsert. Chat jsonl is not memory. Do not continue a window the snapshot marked closed.
6. MCP: `unityMCP` in this chat before mutating. Never user-global. Human clicks SDK Publish.

If Cursor is already on the Unity folder, the owner pastes **only the task**. Checkpoint on stalled evidence or uncertain identity, not a fixed tool-call count.

Copying `templates/avatar-project/` is **optional** on a machine that already has `session-probe` `kind: dcc`.

Reuse a valid session and save a bounded handoff when context integrity is uncertain. Do not invent a second constitution.

Station clone self-improve (identity, maps CLI, playbooks): [docs/ITERATION.md](../docs/ITERATION.md) and gitignored `notes/HANDOFF.md`. Not a Unity mutate.
