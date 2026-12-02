---
name: migrate-next
description: Run the Phase 1 migration loop autonomously for a budget of classes. Usage /migrate-next 5, /migrate-next until 5 done, /migrate-next until 8 resolved (resolved = done + blocked-with-evidence). Picks the next pending class from the order file, runs hazard checks, reverts the node, invokes Codex through the wrapper, verifies with the reviewer subagent, records, and continues. Escalates by file and keeps going.
---
Budget: parse the argument. `N` means N classes reach reviewer-PASS. `until N done` same. `until N resolved`
counts PASS + blocked-with-evidence. Stop exactly at budget, or when no PENDING non-blocked class remains.

PREFLIGHT (once): `lab_power.sh up` if the master is not running; read CLAUDE.md and the three most recent DESIGN_DECISIONS.md entries. `git status`
clean and HEAD == origin/main (fix by push if only ahead; STOP if diverged). `ssh puppet8master` reachable
and 8140 listening. Regenerate the order file. Create `.codex_state/logs/` if missing.
`.git/hooks/pre-commit` must be a symlink to `../../.codex_state/tools/pre-commit` (install it if missing).
`python3 .codex_state/tools/node_inventory.py --show` must find the clean-node inventory (else `--refresh`, ~1 min:
it reverts the node) — pregate's dynamic prerequisite probe needs it.

BATCHES (HQ 2026-11-16 item 6, from the resume after the NAT change): batch size 10. Start rule (HQ batch-5 ruling 3):
the next batch may start without HQ (write its report first) unless the batch had a Phase 1 reviewer FAIL, a Phase 3
behaviour FINDING, three or more Phase 3 authoring FAILs (each corrected and re-reviewed PASS; the report lists them
all), or an open stop condition. A Phase 3 authoring FAIL corrected and re-reviewed PASS does not stop it alone. A
class that
cannot go GREEN on its node (it needs another OS, a desktop, a second node, ...) is blocked with its EXACT need
(category 5, naming the node kind that would lift it, nodes.yml) and appended to the one tail list
`.codex_state/tail_list.md`; the loop continues with the next class.

FOR EACH CLASS:
1. PICK: the order file's `Next class:` — the RE-MIGRATION QUEUE's `first` entries (HQ order; a done class
   being re-migrated: hazard 8 baseline-sync first if it drifted, then its path as usual), then the next PENDING
   row not in blocked.txt (dependencies, then `prod` descending), then the queue's `sink` entries. Read its plan row
   (resource_type, internal_deps, required_base, required_external, self_contained) and
   `manifests/<class>.pp`. If deps are not DONE, the order file is wrong — investigate, do not skip silently.
2. HAZARDS: first run `.codex_state/tools/pregate.sh <class>` (drift, parse, lint, templates, static
   hazards 1/2/5/6/9 — it prints its tool versions); every FINDING is a hazard to tier below. Then run
   the 14-item checklist in `.codex_state/rules/hazards.md` (the single source) against the manifest (grep, read templates it uses,
   check external types against the master's `puppet module list` and the production module list in
   the 2026-09-30 design entry). For each hazard found decide the tier:
   - You can resolve (pin+install a module via Puppetfile+r10k on the master following the module rules;
     set required_base/required_external/resource_type in the plan; choose a fixture param value): do it,
     record it (plan edit + one-line note in the class's log), continue.
   - Salatiel-tier (new node/OS, production access, behaviour change, hand-repair of node state): write
     `.codex_state/escalations/<class>.md` (evidence, options, your recommendation), add a blocked.txt
     entry with category + evidence, `git add` both (plain tracking, no `-f`), commit `block(<class>): ...`, regenerate, and
     move to the next class. Counts as resolved.
2b. PATH: `python3 .codex_state/tools/classify_path.py <class>` (CLAUDE.md "Generation paths").
   - `unchanged-validated` → ADVISOR-DIRECT, skip steps 3–4: `test_class.sh --revert-first <class>` to GREEN
     (not GREEN → it is not this path: continue at step 3), write the 2-line header with the modules
     `orientation.py <class>` lists, `.codex_state/tools/record_green.sh <class>`, then step 5.
   - `baseline-sync first` / `context-gap` → resolve (hazard 8 sync commit / params or Hiera fixture or
     required_base plan fix), re-classify.
   - `syntax-work` → steps 3–4 (Codex). `ERROR` → stop the run and report.
3. REVERT: the wrapper reverts the node itself before Codex starts (step 1.2). If it prints
   `REVERT_FAILED`, stop the run and report.
4. CODEX: `~/.local/bin/codex_migrate_class infra_populi::<class> 2>&1 | tee .codex_state/logs/<class>.$(date +%s).log`.
   The wrapper puts the orientation packet (`.codex_state/tools/orientation.py <class>`) in the prompt and
   tells Codex to record through `record_green.sh` only. Run it in the foreground with a long timeout. Do not
   interrupt it. Read only the LAST 60 lines to classify the outcome: GREEN+recorded (`RECORDED ... P8: migrate`)
   / BLOCKED (it wrote blocked.txt) / FAILED (neither). GREEN but not recorded: run
   `.codex_state/tools/record_green.sh <class>` yourself — it refuses unless the GREEN stamp matches the code.
5. VERIFY: spawn the `reviewer` subagent with the message "<class> --fresh" and nothing else (reviewer
   v2: it must not learn who authored the change or which path produced it — never mention Codex, the
   advisor-direct path, or paste any output). It persists
   `.codex_state/reviews/<class>/<UTC>.json`; commit that file as `P8: record review <class>`.
   - PASS: count it.
   - FAIL: read the evidence. If it is a records/annotation/header gap, fix the header comment yourself
     and record it with `.codex_state/tools/record_green.sh <class> --fix "<what>"` (comments + tracker only;
     it refuses a code change; commit `P8: record <class>: <what>`), then re-run the reviewer once.
     (Any ad-hoc `codex exec` keeps the mandatory `timeout -k 30 900 ... </dev/null`.) If it is faithfulness (reimplementation) or non-idempotency: back
     the migration out with a corrective commit (never force-push), preserve the manifest as
     `candidates/<class>.partial.pp` or `.reimplemented.pp` with a header, block with evidence, escalate.
CONCURRENCY (2026-11-16): one lab run at a time (`lab_lock.sh`; the tools refuse a second one). While a reviewer, a
harness, a phase3 run or Codex holds the lab: run no compile-only / classify_path / harness / revert, and keep the
worktree clean (write a new check set outside the repo and move it in after the verdict). Read-only reading and
pregate are fine.
5b. BEHAVIOUR (Phase 3 in the loop, HQ 2026-11-16) — after the reviewer PASS, before METRICS. It never blocks or
   changes the Phase 1 record, and the budget counts Phase 1 PASSes only.
   - Author `spec/behaviour/checks/<class>.yml` from the BASELINE (CLAUDE.md "Phase 3 checks"; the lab's machines and
     site paths only as placeholders, spec/behaviour/README.md; `suite_check.py` refuses lab names). For a firewall rule,
     take its effective attributes from the compiled catalog, module defaults included (HQ batch-11 ruling 4). Use the
     probe helpers of `spec/behaviour/probe_helpers.sh` wherever one fits (HQ batch-12 ruling 6):
     - every check with its derived_from lines;
     - negative controls;
     - a `mismatch` control wherever a probe hands a name/user/key/cipher/vhost to a tool and takes its verdict;
     - opt-in `mutates` + `effect` for an exercise.
   - Or write a `deferred: {needs: second-node|browser|rhel|desktop, why}` file, with derived_from lines showing why.
   - No hand-entered authoring time (HQ 2026-11-20 item 2): the tool computes times or none is recorded.
   - `phase3.py validate <class>`, then `phase3.py run <class>`. Commit the results:
     `P8: phase3: <class> run N results — <outcome>`.
   - An AUTHORING ERROR (the probe or expectation is wrong while the behaviour matches the baseline) is corrected in
     the check file with a dated note and re-run; the failed run's results stay. Never bend an expectation to observed
     behaviour that contradicts the baseline: that is a FINDING.
   - Spawn `reviewer` with "<class> --phase3" and nothing else (on another platform: "<class> --phase3 --platform
     <name>", a platform of nodes.yml; HQ 2026-12-02 ruling 4); commit `P8: phase3: record review <class>`.
   - A FINDING (the reviewer reproduced it) → write `.codex_state/escalations/<class>.behaviour.md` with the evidence
     (result file, probe output, baseline lines) and continue. `phase3.py state <class>` shows pass / finding /
     deferred.
6. BLOCKED by Codex: Codex reports `BLOCKED: category <N> — ...` + evidence (it cannot write blocked.txt: advisor-only,
   enforced under CODEX_RUN=1 and by the wrapper's audit — `AUTHORITY_VIOLATION`/exit 5 means it tried; review and
   revert the change, note it in the batch report). Write the blocked.txt entry yourself with category + evidence.
   If the category is one YOU can resolve (cat 1 with a known compatible module; cat 3 with an existing
   capability whose plan column is simply unset), resolve it and retry the class ONCE from step 3.
   Otherwise accept the block, add an escalation file if Salatiel-tier, commit, continue.
6b. MISSING_PREREQUISITE (runbook 2b): Codex stopped with `MISSING_PREREQUISITE: <column>=<value> — <evidence>`.
   Verify the evidence, apply the plan edit yourself (`plan(<class>): ...` commit), and dispatch the class again from
   step 3 (counts as the class's second Codex run, with that reason in the metrics note). A plan commit made by Codex
   is a runbook violation: review it, keep or revert it, and note it in the batch report.
7. FAILED (no green, no block): read the log tail. Apply the stop condition — if the failure yields a
   hypothesis you can act on within your authority, act once and retry from step 3 once. Otherwise
   block with evidence and continue.
8. `record_green.sh` already ran the standing composite compiles (step 2.2), regenerated the order file and
   pushed. Its exit 4 means a composite no longer matches `compile/composites.txt`: a regression (investigate
   before the next class) or a fix (update composites.txt in its own commit, then re-run record_green.sh).
   After a block, regenerate the order file yourself, commit if it changed, push.
9. METRICS (step 3.4): the tools logged events while you worked (path, revert, harness, codex, record,
   review). Close the attempt: `python3 .codex_state/tools/metrics.py close <class> --outcome
   PASS|FAIL|BLOCKED|FAILED|ESCALATED [--interventions codex=N,advisor=N,human=N] [--note "<why a 2nd Codex run>"]`
   — it appends one record to `.codex_state/runs/metrics.jsonl` and commits `P8: record metrics after <class>`
   (worktree must be clean otherwise). Interventions count episodes AFTER dispatch, by actor (metrics.py docstring):
   codex = Codex stopped/handed back or overstepped; advisor = you stepped in (fix after a RED or a stop, recording
   on Codex's behalf, a 2nd dispatch); human = Salatiel/HQ acted. Name every one in --note. Then move to the next class.

END OF RUN: the batch report's table is `python3 .codex_state/tools/metrics.py batch-report <class>...` (wall =
dispatch→verdict, phases prep/pregate/harness/codex/record/review/wait, expected run-2 events listed own vs inherited —
never implied), plus `metrics.py summary` (medians/rates per path). The node_base-style composite compiles go in too.
A `## Behaviour (Phase 3)` section: `python3 .codex_state/tools/phase3.py state <class>...` (pass / finding / deferred,
with run/review times derived from the result and review files), every finding's escalation
file, and every authoring correction.
A `## Skipped tests` section names every test the full suite skipped, with its reason (the pre-commit hook prints them
as `TESTS: skipped <module>::<test> — <reason>` and refuses a batch report that misses one).
Revert the node to baseline. Confirm `git status` clean and pushed. When the run stops to wait for Salatiel or HQ,
`.codex_state/tools/lab_power.sh down` (HQ 2026-11-20; `lab_power.sh up` at the next PREFLIGHT). Print a summary table:
class | outcome (PASS/BLOCKED cat N/ESCALATED) | commit | one-line note. List every escalation file.
If any design decision was made (a new rule, a corrected diagnosis), append a dated entry to
DESIGN_DECISIONS.md before the final push.
