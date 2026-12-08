# Repair first: preserve the good avatar, close one real defect

This is an execution guide, not a new approval service. Use the current owner's
request and existing authorization. Do not force every local repair through a
second adviser or a complete repository archaeology pass. The station contains
methods and tools, not a guarantee that every agent can fit every garment.

## Start from the user's task

Recover the current target and relevant decisions from the provided context and
clone-local notes. Ask only for missing identity, consequential ambiguity or
new authorization. Do not ask the user to repeat known paths or choices.
A repository URL is permission to inspect that repository, not to publish an
avatar, install global tools, or overwrite an unknown Unity project.

Run `python -B scripts/vrc_agent_bootstrap.py --check --json` from this clone.
This is environment inventory, not Editor connectivity or avatar acceptance.
Missing tools permit useful offline work. Use the installed project's supported
versions; manifest defaults are dated suggestions, never a downgrade command.
Discover named tools from the actual connected Editor before calling them.
For an authorized install or migration, use [the transactional installer](INSTALL_TRANSACTION.md); do not overwrite a working setup.

## Pick a lane, not an entire replacement pipeline

| Task | First useful action | Acceptance specific to that task |
|---|---|---|
| Add adapted clothing | Reuse the vendor prefab and the existing wardrobe selector; inspect actual bones, shape mappings and material slots | Outfit switch round-trip, intended independent parts, correct icons/defaults, no lost original function |
| Add a menu or feature | Trace the current descriptor root, installer target, parameters and animation writers | Inspect the generated menu and actual controls, not only the source asset or object count |
| Stocking, glove or sleeve defect | Identify the actual renderer, body shape, clothing state and reproducing pose; inspect the original image, not a summary | Paired before/after geometry and renders, held-out poses, layers and physics; preserve appearance and other clothing |
| Material or memory cost | Attribute actual generated dependencies by renderer/material/texture | Same-view quality comparison plus comparable resource metrics; resolution reduction is lossy |
| Broken workflow/tool | Reproduce a bad claim or unsafe behavior on a disposable fixture | Failing counterexample, correction, full relevant regressions and explicit untested domains |

Unadapted clothing is a Blender adaptation task, not a reason to pretend that
Merge Armature repaired it, and not a reason to abandon all assistance. Do only
the adaptation work that is authorized and supported by actual tools.

## The short working loop

1. **Identify and protect.** Record the project, scene, descriptor, active profile,
   versions, dirty state and relevant dependency fingerprints. Preserve the
   last accepted features; the best baseline may differ by feature. Do not
   replace the whole avatar with an old snapshot to recover a single menu.
2. **Reproduce one observable defect.** Select a real renderer and action.
   Compare original, current and candidate under matched conditions. Folder
   selection in a screenshot does not identify the rendered outfit.
3. **Explain the change.** Name the current hypothesis, smallest edit and rollback.
   Reuse successful prior tests while their inputs still match. Keep one writer
   for the target. Preserve paid/vendor originals.
4. **Make a reversible candidate.** Prefer editor APIs and explicit asset copies.
   Record scene/asset bindings. Restore sampled pose and temporary components
   in a transaction even on failure; never save a measurement pose as production.
5. **Inspect the real result.** Check generated menu/controllers/renderer meshes,
   then relevant runtime behavior. Compare accepted features and hold-out cases.
   A file exported into Assets is not proof the intended renderer uses it.
6. **Deliver or change method.** Report exactly what improved and remains open.
   Repeated failed guesses require a new explanation or a scoped manual-DCC
   task, not more global shrink, inflated meshes, or relaxed pass thresholds.
   Stop at a useful finite deliverable; do not manufacture new prerequisite work.

Use per-outfit underlayer rules. Do not silently force the base underwear into
every outfit or hide accessories the owner explicitly wants to keep. Preserve
palette scope: a hair color control must not unexpectedly recolor shared tail,
ear or accessory materials.

## Fit evidence: more than one green number

Check identity, units, evaluated body shapes, bind poses, finite coverage, topology,
UV seams, skin weights, transparency and layer visibility. Nearest-surface signed
distance is a proxy, not a complete inside/outside or visible-intersection proof.
Fewer intersecting vertices can coexist with deeper and more noticeable clipping.
Static poses do not prove time-integrated PhysBone behavior or networked FBT.

For the optional Blender refit report shape (`params`, `results[].before/after`):

```sh
python -B scripts/repair_review.py fit Reports/candidate-fit.json
```

For a task-scoped comparison, establish an independent contract before running
the solver. Adapt [FIT_CONTRACT.example.json](../templates/FIT_CONTRACT.example.json)
to the actual body, intended poses and visible regions, then pass
`--contract Reports/fit-contract.json`. It checks required objects/poses on both
sides, minimum coverage, declared sample-identity hashes and a local raw-strain
limit. Hash declarations are not independently measured correspondence. Legacy
reports without a contract remain readable but `contract_verified` is false;
they cannot establish completeness. Do not infer the contract from whichever
measurements survived the solver.

Exit 2 means `DO_NOT_PROMOTE` or invalid input. Exit 0 means only
`MEASUREMENT_REVIEW_ONLY`. The checker rejects missing/changed coverage, mismatched
poses, non-finite values, deeper penetration, increased deep intersections and
strain warnings. Residuals and extreme local edges remain visible warnings.
It does not run a solver, edit a model, validate vertex correspondence, or grant
permission to replace an asset. Do not change thresholds just to turn it green.
If the proxy is inappropriate, document why and obtain better evidence instead.

## Separate evidence domains

Source inspection, generated behavior, SDK local build, client behavior, remote
observation and owner aesthetic acceptance are different claims. Inspect nested
results: process exit 0, HTTP success and an outer `OK` do not override an inner
failure, `NOT_RUN`, absent bundle or skipped test. A failed unrelated historical
reference check must not block independent diagnosis; it does prevent claiming
that the entire avatar is release-certified.

To inspect a JSON receipt for explicit nested failures and unexecuted domains:

```sh
python -B scripts/repair_review.py receipt Reports/build-or-audit.json
```

Exit 2 reports failures or evidence gaps; inspect their paths and scope. Exit 0
is only `RECORD_REVIEW_ONLY`, not execution proof. Unknown schemas are not silently
accepted. This reader is diagnostic and does not change the existing build gate.

For a source change to an Editor handler or wardrobe generation route, use the
[real Editor fixture](RUNTIME_FIXTURE.md) if compatible local dependencies are
available. Keep synthetic generated behavior separate from the owner's actual
avatar and from VRChat client behavior.

The owner reporting the defect again reopens that experience question. Keep
previous successes and determine the exact tested version; do not conclude
that every feature is broken, or dismiss the user because an offline test passed.

## Learn without accumulating another rulebook

Use [the existing evolution loop](AGENT_EVOLUTION.md). A portable lesson needs
an applicability scope, changed behavior, failure counterexample, regression and
limits. Candidate notes stay private; only reviewed generic rules and synthetic
tests enter this repository. No raw conversation, paid mesh or personal setting
is required to teach the failure mode.

## Primary references (checked 2026-12-08)

- [MA Menu Installer](https://modular-avatar.nadena.dev/docs/reference/menu-installer):
  default root installation, generated menu sources and other installers' submenus
  mean an empty author menu alone is not a broken generated menu.
- [MA Blendshape Sync](https://modular-avatar.nadena.dev/docs/reference/blendshape-sync):
  synchronizes existing shape mappings; it is not a generic garment-fit solver.
- [NDMF execution model](https://ndmf.nadena.dev/execution-model.html):
  processing phases and ordering matter; inspect the final relevant builder output.

Verify the installed package's implementation when these mechanisms affect a
change. These references do not certify any particular avatar or candidate.
