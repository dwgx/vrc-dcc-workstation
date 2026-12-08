# Agent evolution: failures become tested changes

Improve the existing workstation rather than accumulating new constitutions,
services or mandatory skill copies. This is repository/process improvement,
not model retraining and not proof that an arbitrary agent will comply.

## Recover only what this task needs

Use private `notes/CURRENT.md` for the avatar task and `notes/HANDOFF.md` for
station maintenance. Read the current owner decision before old plans. Keep
source messages, agent suggestions, measured facts and unknowns distinct.
A user changing a choice supersedes only that choice, not every earlier feature.
Do not re-ingest the whole archive on each task.

## Evidence -> counterexample -> correction -> reuse

1. Save a bounded failure note with the exact inputs, observable defect, failed
   assumption and attempted change. A user complaint is not disproved by a
   static success; determine the current target and reproduce the symptom.
2. Identify the smallest rule/tool change that would have prevented it.
3. Write a synthetic counterexample that fails before the correction. Fix the
   method or implementation, not merely its pass threshold; rerun the relevant
   complete regression suite and record skipped or untested domains separately.
4. Review the strongest counterexample and applicability limits. A self-score,
   number of agents, or number of green tests is not behavioral acceptance.
5. Promote only the reusable part. Reconcile with an existing rule; replace or
   retire contradictory guidance instead of appending another duplicate.

| Where it belongs | What to keep |
|---|---|
| This avatar only | Private `maps/<avatar>/` and notes: preferences, exact paths, asset identity, rollback and unresolved cases |
| Reusable technique | Existing `skills/vrc-dcc/references/` or [repair-first](REPAIR_FIRST.md): trigger, method, evidence and limits |
| Mechanical failure prevention | Tested scripts or named Editor tools; include negative cases and a correct failure exit code |
| Unconfirmed hypothesis | Private candidate note, not a default instruction or automatically applied fix |

A changed source version or counterexample can demote a verified lesson back
to candidate. Record what superseded it. Never erase failure evidence to make
a score or dashboard look cleaner.

## Optional machine-readable lesson

Copy [LESSON.example.json](../templates/LESSON.example.json) to the ignored
`notes/lessons/` directory, adapt its fields, and attach actual private receipts.
Do not copy its synthetic approval or FAIL/PASS declarations as your evidence.

```sh
python -B scripts/repair_review.py lesson notes/lessons/my-lesson.json
```

The checker validates schema, scope alignment and existence of the named test.
`READY_FOR_REVIEW` means metadata is ready for a reviewer, NOT that the test ran,
that reviewer identity is authentic, or that publication is authorized. Execute
the named regression and inspect original evidence before merging. `RETIRED`
means do not apply the lesson. Exit 2 identifies missing/invalid evidence fields.
Do not execute arbitrary shell commands copied from a lesson or outside file.

## Keep the next agent effective

After a slice, record the accepted change, exact unclosed defect and next
minimal action using [AFTER_ACTION](../templates/AFTER_ACTION.md). Existing
[upstream reconciliation](../skills/vrc-dcc/references/upstream-updates.md)
separates published toolkit code from consumers actually updated to it.
A new release does not silently replace a running project's plugins or rules.
No automatic background run, public upload, global install or model mutation
is implied by a note or repository update.
