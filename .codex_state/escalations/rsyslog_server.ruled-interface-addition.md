# RESOLVED (HQ 2026-12-17 ruling 1, the ruled addition) — rsyslog_server: the review has no form for an HQ-ruled interface addition (Phase 1 FAIL, run stopped)

**Resolved 2026-12-17:** HQ ruled a third registry form, the ruled addition (stricter than option 1: it also asks for
the catalog identical with the addition off, by digest compare, and a check of the addition on). rsyslog_server's two
parameters are its first use: rules/ruled_additions.md #1; reviews PASS (Phase 1, Phase 3 on 24.04 and 26.04).

**For HQ.** HQ 2026-12-15 (5) item 8 ruled two opt-in parameters for rsyslog_server (`manage_firewall`,
`manage_apparmor`, both off by default). They are in place, recorded in `rules/class_rulings.txt` (their entry, line 18)
and in the plan (`required_external firewall`). The harness is GREEN, and the set's runs are ALL_PASS on 24.04
(results/rsyslog_server/20261217T071123Z-author) and 26.04 (platforms/ubuntu2604/results/rsyslog_server/20261217T071854Z-author).

The Phase 1 review FAILed on faithfulness (reviews/rsyslog_server/20261217T075304Z.json). The reviewer found the
added hunks match the ruling exactly, and that with both defaults off the catalog is the baseline's. But the reviewer
rubric (.claude/agents/reviewer.md, step 2) admits only two kinds of non-translation change:
- an upstream defect, with its `upstream defect fixed:` marker and its ruled entry in `upstream_defects.md`;
- a policy-B purpose fix, with its `local changes: #N` marker and its row (a check failing before and passing after).

An interface addition HQ rules on its own merits is neither. The tracker marker is the plain `[from: release-0.9.10]`,
so DIFF A's added parameters, resource and class declaration are "new logic" and FAIL.

Under the run rule (batch-12 ruling 5) a Phase 1 FAIL stops everything, so this leg stops here; the rest of what was
not done is in the leg-2 report.

## Options
1. **A third registry form, as for upstream defects (recommended).** The marker gains `ruled change: <short>`, which
   record_green.sh writes from a `--ruled "<short>"` option. The option is accepted only when `class_rulings.txt` has an
   entry for the class with that short text and an HQ reference. The review tool prints that entry to the reviewer, as
   it prints a ruled upstream defect, and DIFF A may then also contain exactly that change. Changes: review_class.py,
   record_green.sh, the reviewer rubric (one paragraph), tests. The class's Phase 3 reviews follow as usual.
2. **Record it as a local-change row.** This fits the mechanics today, but it would misstate the change: policy B is
   for purpose fixes driven by a failing check, and this one was ruled as a new option. Not recommended.
3. **Leave the options out until the review has a form.** The class goes back to the baseline (a corrective commit),
   and the parameters wait.

## Meanwhile
- The class stays recorded with the parameters (1928884c), off by default; no production node is affected.
- The page draft (Rsyslog Centralized Logging) describes the parameters. It stays a local draft.
