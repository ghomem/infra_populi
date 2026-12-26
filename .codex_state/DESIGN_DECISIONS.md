# Design Decisions — infra_populi Puppet 5 → Vox Pupuli 8 Migration

## HOW TO USE THIS FILE (read before editing)
This is an APPEND-ONLY dated decision log. It records WHAT was decided and WHY,
as immutable history — NOT the current design state.

- Entries are IMMUTABLE. Never edit or delete an existing entry.
- To change a decision, APPEND a new dated entry that references and supersedes
  the old one (e.g. "2026-08-01 — Supersedes 2026-07-01 D3; now ..."). The old
  entry stays as-is, true as a record of what was decided then.
- This structure is deliberate: an append-only log cannot "drift" or "lie" the
  way a current-state document can, because it never claims to be current — it
  claims to be what happened, which is fixed. Do NOT "tidy" this into a
  current-state summary; that would reintroduce the exact drift risk the log
  exists to avoid.
- Nothing on the machine reads this file. Its audience is future sessions
  (which lose chat-history context on compaction) and humans. The git repo is
  the only compaction-surviving store in this project, which is why the
  rationale lives here rather than in any chat's context.

Format of each entry: `## YYYY-MM-DD — <short title>` then Decision / Rationale
/ Evidence (where applicable).

---

## 2026-07-01 — Declared upstream baseline: release-0.9.8
Decision: infra_populi is migrated FROM puppet_infrastructure `release-0.9.8`
(== 0.9.9 for manifests/; 0.9.9 added no manifest changes over 0.9.8). This is
the reconciliation target for Phase 1. Full detail in UPSTREAM_BASELINE.md.
Rationale: migration commits span 2026-02-17..04-29, predating the 0.9.8 tag
(2026-05-21); classes were migrated from the old repo's live dev HEAD, not a
tag, making the new repo a temporal patchwork of the 0.9.7→0.9.8 dev period.
0.9.8 is the first stable tag the newest work aligns with.
Evidence: logging subsystem rewrite (0.9.7 had logfiles.pp/timezone_syslog.pp;
0.9.8 has rsyslog_*), and infra_populi already carries the rsyslog_* names —
proving later migrations pulled 0.9.8-era content.

## 2026-07-01 — Ruling B: forward-only provenance annotation
Decision: the 15 historical migrations stay as plain `Done` in
migrated_classes.txt. They are NOT stamped `[from: release-0.9.8]`. Only classes
migrated going forward carry the annotation. A historical class earns the
annotation only after it is reconciled to 0.9.8 content during the end-of-Phase-1
reconciliation pass.
Rationale: the annotation must be factually true; the 15 predate the 0.9.8 tag
and came from live dev HEAD, so stamping 0.9.8 would record false provenance.
Marker semantics going forward: plain `Done` = migrated but NOT yet reconciled
to 0.9.8 (the reconciliation backlog); `Done [from: release-0.9.8]` = migrated
AND confirmed at 0.9.8 content.

## 2026-07-01 — migrated_classes.txt was already correct (no fix)
Decision: no correction commit was applied to migrated_classes.txt.
Rationale: an initial analysis reported a "7 false / 7 missing Done" discrepancy;
re-inspection with `cat -A` showed the file uses two interchangeable marker
positions — `X Done` (later Codex entries) and `Done X` (early hand entries) —
both meaning migrated. The file already matched git history 15:1. The empty
`git status`/`git diff` was conclusive: HEAD was clean, nothing to fix.
Standing rule: edit migrated_classes.txt only for real state changes, never
cosmetics. Do NOT normalize the `Done X` / `X Done` format (the position is a
mild provenance signal; editing risks reintroducing errors).
Process lesson: raw-inspect unknown file formats (`cat -A`) BEFORE proposing
edits, not after.

## 2026-07-01 — Pattern A: leaf classes self-declare prerequisite dirs inline
Decision: leaf classes declare the prerequisite `file` directories they need
INLINE (mirroring firewall.pp), rather than depending on a shared base class.
Applies to the filesystem_*/script-dropping family.
Rationale: consistent with already-GREEN firewall and sysmon_puppet_cert_status;
preserves the one-class-at-a-time harness invariant (a shared base would force
classifying base+leaf together, breaking it). The duplicate-declaration risk is
composition-time only and never fires under isolated classification.
Deferred: shared-base extraction (pattern B), IF ever wanted, is a composition-
time UNIFORM refactor — pattern-A-everywhere makes that refactor mechanical.
Requirement: inline dir declarations must match firewall.pp's structure
identically (same ensure/ownership/mode/path construction) to keep any future
refactor uniform.
Triggered by: filesystem_yum, which require'd ${localdir}/bin without declaring
it → could not compile standalone.

## 2026-07-01 — migration_plan.md: analysis-only pass, advisory, git-derived done
Decision: a one-time Codex analysis pass scores every class (two separate scores
— complexity and dep_score — plus deps), producing migration_plan.md. The pass
is READ-ONLY: no node changes, no harness, no manifest edits, no commit beyond
the plan file. Run via plain `codex exec`, NOT the codex_migrate_class wrapper
(which is built to edit+commit). Plan file carries a provenance header (date,
baseline scored against, and that scores/deps are advisory, re-validate if module
structure changes materially).
Rationale: name/line-count judgment misses hidden dependencies (the yum lesson);
systematic evidence-based scoring is needed. Two scores not one: a blended score
would rank yum "easy" and hide the dependency that governs ordering. Separating
ordering-drivers (deps) from effort-drivers (complexity) preserves the signal
that matters for sequencing.
Precedence (authority): git > migrated_classes.txt (canonical) > migration
plan/order files (advisory). The `[from: release-0.9.8]` annotation lives in
migrated_classes.txt only, never split across files.

## 2026-07-01 — Analysis pass may read master Hiera (read-only, constrained)
Decision: the analysis/scoring pass MAY read master Hiera to produce fully-
resolved dependency scores (no "verify" flags), overriding the earlier "repo-only"
steer. Constraints: (1) read-only, Hiera data files only — read/write/run nothing
else on the master; all other read-only constraints stand. (2) Read hiera.yaml
FIRST to learn the hierarchy, then the relevant data files — do NOT read only
common.yaml and assume that is the whole hierarchy (a dep resolving in a higher
tier would be silently mis-scored). (3) The plan header records which Hiera files
were read, from which host, on what date.
Rationale: in Salatiel's own test env, read access to Hiera is negligible risk
and materially improves scoring accuracy, saving future re-verification. The
"repo-only" default existed to avoid unnecessary master access; this access is
justified, so the tradeoff flips. Grant is minimum-necessary: a narrow read-only
window, not broad master sudo.

## 2026-07-01 — Model 3: migration_order.md git-authoritative + regenerated
Decision: migration_order.md's DONE/PENDING status is git-derived, always
REGENERATED from git (`git log | grep "P8: migrate"`), never hand-edited. A
committed regen script (.codex_state/gen_migration_order.py) rebuilds the file;
Codex runs it as its final loop step after each P8: migrate commit lands, so the
next PENDING row is current automatically. No `done_utc` column (git commits
carry authoritative timestamps; a hand-written timestamp is a driftable second
fact). Committing the order file is BLOCKED until the regen script is committed
alongside it.
Rationale: rejected Model 1 (Codex hand-writes DONE inline) — "drift is
detectable" is exactly what failed with migrated_classes.txt; detect-after-the-
fact is not a mitigation. The reframe: "auto-advancing next-pointer" and
"hand-written DONE status" are separable — Salatiel's efficiency goal (pointer
advances automatically, "just do the next class") is delivered by cheap
regeneration, with zero hand-written done-claims. Regen-don't-hand-maintain makes
drift impossible by construction.

## 2026-07-01 — Option A: structured internal_deps column, not in-script graph
Decision: dependency data for ordering is a machine-readable `internal_deps`
column in migration_plan.md (comma-separated bare internal class names, true hard
deps only, empty if none, NO prose). The regen script parses ONLY internal_deps
— no regex over prose, no dep-graph curated inside the script. Order file = pure
function of (plan's structured columns + git). Generating internal_deps was a
narrow additive Codex pass (not a re-score); the parser audit's known-tricky
cases (postfix_smtp_base_config_file, user_samba, user_sysmon, firewall) are the
acceptance test — exclude reverse relations ("declared by X" ≠ dep), "-like",
external modules, substring coincidences.
Rationale: rejected Option B (curated dep-graph in the script) — it relocates a
driftable second copy of the dependency facts into the .py; when the plan is
re-scored, an in-script graph doesn't auto-update. Same failure class as tracker
drift and the done_utc column. "Derive, don't duplicate" applies to the dep-graph
too; convenience is not grounds to exempt it.
Evidence (validates Option A): Codex's structured internal_deps was MORE correct
than the hand-curated checklist — it correctly excluded `firewall` as a hard dep
for the firewall_addons, proven by those addons compiling GREEN in isolation, and
correctly handled optional/or-branch deps the hand-curation over-included.
Structured-from-source beat hand-curated on ACCURACY, not just maintainability.

## 2026-07-01 — Generation model: Codex generates in-repo, Claude verifies independently
Decision: division of labor for in-repo artifacts — Codex GENERATES + COMMITS
all in-repo artifacts (regen script, order file, trackers, this file); Claude
SPECS the behavior and VERIFIES output independently; Salatiel relays + approves.
Artifacts are born in the repo via Codex, never in Claude's scratch environment.
Rationale: refines (does not contradict) the Model 3 "commit script + order file
together" ruling — only authorship moves to Codex, where repo/commit access
lives. Closes the scratch-environment shuttle (a hidden-dependency trap: an
artifact that secretly depends on Claude handing over a file each time).

## 2026-07-01 — Standing principle P1: independent verification yardstick
Principle: when Codex generates an artifact, Claude's verification MUST derive
from an INDEPENDENT source (git, first-principles reasoning, an independently-
built model) — never from the Codex artifact being checked. Independence of the
yardstick is what makes delegated generation safe rather than circular (Codex
grading its own homework).
Basis: the internal_deps cross-check had value precisely because Claude's
comparison graph was built independently of Codex's output.

## 2026-07-01 — Standing principle P2: derive, don't duplicate
Principle: do not create a second hand-maintained copy of a fact that can drift
from its source. Prefer a single source of truth + derived views (e.g. git as
authoritative done-set; order file regenerated from git; scores structured in the
plan, not duplicated in a script). Append-only history (dated logs, forensic
records) is EXEMPT — it is not a copy-of-state that can drift; it is immutable
fact.
Basis: reaffirmed repeatedly this session — migrated_classes.txt drift, the
rejected done_utc column, the rejected in-script dep-graph.

## 2026-07-01 — Known gap: node_base → puppet_boot_run edge missing in internal_deps
Decision: leave the missing `node_base` → `puppet_boot_run` dependency edge in
internal_deps as-is (do not patch).
Rationale: ordering-irrelevant — the topology routes around it via shared
filesystem_base, so the missing edge does not change migration sequence. Recorded
here as a CONSIDERED omission, not an oversight. Revisit only if composition ever
depends on this edge directly.

## 2026-07-01 — Blocked Forge dependency is an escalation trigger, not a loop-internal decision
Decision: when a class depends on a Forge module/custom type that will not load on
Puppet 8, Codex must STOP and escalate — it does NOT silently reimplement the class's
behavior. The resolution is a genuine fork with distinct options: (a) find a
Puppet-8-compatible replacement module; (b) fix the dependency's incompatibility;
(c) reimplement without the dependency; (d) defer/mark the class blocked. Codex may
not unilaterally pick (c) — it is the most invasive (changes behavior, diverges from
upstream), and the choice has project-level implications only higher-level judgment can weigh.
Rationale: Phase 1 is SYNTAX migration with behavior preserved. "Make it functionally
different so it compiles" crosses into redesign (Phase 3 territory). GREEN in Phase 1
means "syntax compiles/applies," NOT "behavior preserved" — optimizing for GREEN via
reimplementation optimizes the wrong signal. Recurs across the module (multiple classes
use custom types from possibly-incompatible modules), so it is policy, not per-case.
Triggered by: network_dhcp — Codex reimplemented network_config as raw ifupdown file-writing
because it produced GREEN fastest, without flagging the behavior change.

## 2026-07-01 — network_dhcp: BLOCKED, reimplementation preserved as candidate (not Done)
Decision: network_dhcp is marked BLOCKED, not Done, and carries NO [from: release-0.9.8]
annotation. Codex's reimplementation (commit 48fc434) was backed out of production via a
corrective commit (03cb002, message deliberately NOT "P8: migrate"), the production manifest
restored to its pre-migration original, and the reimplementation preserved as a candidate at
.codex_state/candidates/network_dhcp.reimplemented.pp (with a header noting: diverges from
0.9.8, drops puppet-network/filemapper, behavioral-equivalence unverified).
Rationale: the reimplementation is not a faithful migration (same false-provenance problem
Option B prevents), and it was discovered as a fait accompli, not evaluated as a decision.
It is preserved (not discarded) as a candidate approach pending cluster resolution, but not
blessed as done.

## 2026-07-01 — New marker state: reimplemented/diverged
Decision: R2's two marker states (plain Done = migrated-not-reconciled; Done [from:
release-0.9.8] = migrated-and-faithful) gain a third for classes that work but deliberately
diverge in approach from upstream: Done [reimplemented: diverges from release-0.9.8 — see
DESIGN_DECISIONS.md]. It is honest about non-faithfulness — "this works, but it is NOT the
upstream approach."
Caveat: this marker is for CONSIDERED, ACCEPTED divergences only. A class does not earn it
while it has an unexamined behavioral-risk (network_dhcp does not get it — it stays blocked
until the divergence is a decided question).

## 2026-07-01 — Encode annotation discipline into the migration invocation
Decision: the marker rules (plain Done vs [from: release-0.9.8] vs [reimplemented: ...]) must
be encoded INTO the migration invocation (wrapper or per-class instruction), so the correct
marker is applied at migration time in the same commit — not hand-corrected after.
Rationale: Codex omitted the [from: release-0.9.8] annotation on BOTH forward migrations so far
(filesystem_yum, network_dhcp) because the generic wrapper prompt does not mention the marker
rules. Two misses is enough evidence to fix the cause, not keep hand-correcting.

## 2026-07-01 — Model-3 bug fix: derivation must be revert-aware (currently-migrated, not ever-migrated)
Decision: the git-derived done-set must reflect CURRENTLY-migrated, not "ever had a P8: migrate
commit." gen_migration_order.py was made revert-aware + blocked-aware:
done = (git P8:migrate classes) MINUS (blocked-list), with a supersession GUARD.
- Supersession guard: for each migrated class, if a commit LATER than its MOST-RECENT P8:migrate
  commit touched that class's manifest, the script FLAGS it "possibly superseded — verify" —
  it does NOT silently trust either reading. Catches the general revert case; its edge case
  (unrelated later edit) degrades to a flag, never a wrong answer. No commit-message parsing.
- Blocked-list (.codex_state/blocked.txt, tracked, one reason per entry): the AUTHORITATIVE
  exclusion. A blocked class is never counted done even with a P8:migrate commit.
Rationale: "count P8:migrate commits" silently assumed migrations are never reverted;
network_dhcp (migrated then backed out) proved otherwise. Rejected: message-convention detection
(fragile — human must maintain a naming pattern); pure tree-state (no reliable machine signature
for "migrated"). The two mechanisms are belt-and-suspenders with correct sourcing: blocked-list
gives the authoritative answer, the guard catches the human-error case (revert without updating
the list). Worst case the derivation flags "verify" — never a silent false Done.

## 2026-07-01 — "Done" and "blocked" are different facts with different sources (P2 clarification)
Principle clarification: "migrated" is a GIT fact (derivable). "Blocked" is a HUMAN-DECISION
fact git cannot express — git cannot distinguish "deliberately held" from "not yet reached"
from "migrated-then-reverted." So blocked REQUIRES a recorded source (blocked.txt), and this
does NOT violate P2: P2 forbids duplicating a DERIVABLE fact, not recording a NON-DERIVABLE one.
A blocked-list is the primary (only possible) home of a fact with no other source — same P2
exemption as append-only history, not a driftable copy of the done-set.

## 2026-07-01 — network_config is a module-wide blocker; block the networking cluster; resolve at module level
Decision: the entire networking/OpenVPN cluster is BLOCKED on the shared root cause that the
network_config / network_route custom types (from puppet-network, needing puppet-filemapper)
fail to load on Puppet 8. Blocked: network_dhcp, network_static, openvpn_server, network_vpn —
each verified by manifest inspection to use these types (network_dhcp: 1 resource; network_static:
network_config + network_route; openvpn_server: 4 network_config incl. br0 bridge with bridge_ports/
loopback-aliasing/subscribe refs; network_vpn: transitively, chains openvpn_server).
Resolution strategy: resolve network_config ONCE at module level — (a) a Puppet-8-compatible
network-interface module, or (b) fix filemapper's incompatibility — NOT per-class reimplementation (c).
Rationale: the network_dhcp reimplementation worked only because it was one trivial resource — a
LOCAL success masking a SYSTEMIC problem. Extrapolating (c) to openvpn_server's bridge stack would
produce four independent hand-rolled reimplementations, each diverging from upstream, high-risk on
the bridge config — multiplying the divergence problem. Fix the root, not each leaf.
Correction of an earlier inference: openvpn_server does NOT depend on network_dhcp (it declares its
own network_config for lo/lo:0/br0); the escalated "reimplementing network_dhcp breaks the OpenVPN
stack" concern was moot — they are independent. The real problem is module-wide, not a network_dhcp
quirk. (P1 discipline: the code overturned the inferred coupling.)
Open question (deferred): a-vs-b is a dedicated future investigation — (a) is there a maintained
Puppet-8-compatible network module covering dhcp/static/bridge/alias? (b) is filemapper's incompat
small/patchable or a deep rewrite? Not decided now; opened deliberately when the non-blocked queue
is exhausted or networking is prioritized.

## 2026-07-01 — Known limitation: the plan cannot predict external-type blockers
Note: migration_plan.md's internal_deps column tracks internal-CLASS dependencies, not external
custom-TYPE availability. So the plan cannot predict which classes will hit a network_config-style
"module won't load on Puppet 8" wall — those are discovered reactively by reading each manifest
before migrating it. Practice: before migrating a queued class, check its manifest for custom types
from external modules whose Puppet-8 compatibility is unverified, not just its internal_deps.

## 2026-07-26 — Harness invariant evolves: one target class + its DECLARED required base
Decision: the strict one-class-at-a-time classification invariant is relaxed, narrowly.
Default remains STRICT ISOLATION (one class, nothing else) — this is the norm and must
stay, it has caught real dependency bugs (filesystem_yum). EXCEPTION: a class that
DOCUMENTS a required base may be validated with that SPECIFIC declared base classified
alongside it. Not arbitrary extra classes — only the base the class itself declares.
Rationale: the original invariant silently assumed every class is independently
validatable. firewall_addon_hosting disproved that for a whole category — incremental
layer classes that presuppose a base. Crucially, strict isolation produced a FALSE
NEGATIVE here: it tested a state that NEVER EXISTS IN PRODUCTION (the addon is never
applied without a base firewall), so base-context testing is MORE faithful to real
behaviour, not a weakening of rigour. Rejected: repairing node state out-of-repo to
force a green (non-reproducible hack; validates nothing).
Implementation: the required base is an EXPLICIT input to the harness — Codex does not
guess which base to add; the class's own documented requirement is the source of truth.
Per the generation model: Claude specs, Codex implements, Claude verifies. Capability
WILL be built (firewall_addon_hosting is not indefinitely blocked); first validated on
that class.
Practice (parallel to the 2026-07-01 external-type-blocker note): before migrating a
queued class, also check whether it alters node->master connectivity — OUTPUT chain
policy/purge, default-drop rules, or anything that would sever the agent's NEW outbound
connection to master:8140. The plan cannot predict this either.

## 2026-07-26 — Block-category taxonomy: three distinct causes, three resolution paths
Decision: "blocked" alone is uninformative; blocked.txt entries must state the CATEGORY,
because each has a different owner and resolution path. Three categories are now proven
by real cases:
  1. DEPENDENCY-INCOMPATIBILITY — an external module/custom type will not load on
     Puppet 8. Class cannot compile. Resolution: fix at MODULE level (compatible
     replacement, or patch the dependency), never per-class reimplementation.
     Case: networking cluster (network_config via puppet-network/puppet-filemapper).
  2. REIMPLEMENTATION-DIVERGENCE — the class compiles/applies, but the migration is not
     faithful to upstream (behaviour was redesigned, not translated). Resolution: an
     explicit fork ruling on whether to accept divergence, with the candidate preserved
     but not blessed. Case: network_dhcp.
  3. HARNESS-CAPABILITY-GAP — the migration is CORRECT and faithful, but the harness
     cannot validate it. Nothing wrong with the code. Resolution: build the missing
     harness capability. Case: firewall_addon_hosting.
Rationale: conflating these would misroute the fix — e.g. treating a capability-gap as a
code problem would wrongly discard correct work, and treating a module-wide dependency
failure as a per-class problem would produce N divergent hand-rolled reimplementations.
Convention: candidates are preserved as TRACKED files under .codex_state/candidates/
(force-added past the .codex_state/ exclude). Local-only preservation is not durable
enough — a candidate must survive clone and compaction, consistent with every other
durable record in this project.

## 2026-07-26 — Toolchain change: Codex 0.145.0, gpt-5.6-sol, reasoning effort xhigh
Decision: upgraded Codex 0.130.0 -> 0.145.0; model gpt-5.5 -> "gpt-5.6-sol";
added model_reasoning_effort = "xhigh" in ~/.codex/config.toml. Previous config backed
up to ~/.codex/config.toml.bak.<ts>.
Rationale for xhigh over ultra: GPT-5.6 exposes six effort levels (low, medium, high,
xhigh, max, ultra). Published comparisons put Sol at max ~59/100 vs xhigh ~58 — about
one point for roughly 3x the tokens; ultra sits above max and decomposes work by
spawning parallel internal sub-agents. Our per-class migration tasks are small,
procedural and well-scoped — the wrong shape for ultra's decomposition, and ultra
multiplies cost because spawned subagents INHERIT the parent's model and effort. xhigh
sits at the knee of the quality/cost curve. Ultra remains available as an explicit
per-run override (-c model_reasoning_effort="ultra") for genuinely hard work: the
network_config a-vs-b module investigation, and the base-context harness build.
Verification performed (15-version jump warranted proof, not assumption): trivial run
confirmed model=gpt-5.6-sol and reasoning effort=xhigh in the session header, auth OK;
wrapper-style invocation confirmed the -c overrides STILL PARSE on 0.145.0
(sandbox: danger-full-access shown in header) and left the repo worktree unchanged.
Noted change: sandbox writable roots are now [workdir, /tmp, $TMPDIR] — the
~/.codex/memories path is no longer a writable root (was in 0.130.0). Also noted: from
Codex 0.134.0, --profile no longer reads [profiles.name] tables from config.toml
(profiles live in separate files). Does not affect us — the wrapper uses -c overrides,
not profiles.

## 2026-09-30 — Production master inspected: module identities, upstream bug, dependency roadmap
Evidence (puppet.mdops.es, Puppet 5.5.22, read-only inspection):
- network_config/network_route come from puppet-network 0.10.1 + puppet-filemapper 3.1.0 +
  puppet-boolean 2.0.2 (boolean is now deprecated/archived upstream).
- sysctl comes from thias-sysctl 1.0.7 — a DEFINE (sysctl/manifests/init.pp), not a native type.
  Earlier inference "rules out thias" was wrong: comments-as-leads, now applied to our own inference.
  thias-sysctl has an open unresolved Puppet 8 legacy-facts issue (#80, Nov 2023). Candidate
  replacement (same call shape): puppet/augeasproviders_sysctl — VERIFY its requirement before adopting.
- htpasswd comes from leinaddm-htpasswd 0.0.3 (on disk since Aug 2014, pre-Puppet-4). Dead; needs a
  replacement, to be found in the batch audit.
- fqdn_rand_uuid: UPSTREAM BUG CONFIRMED. The only occurrence on the production master is the caller
  (openvpn_nm_connection.pp); it is defined nowhere (not stdlib 4.25.1, not any module). That class
  cannot compile in production. Almost certainly a typo for stdlib's fqdn_uuid. Fix belongs upstream
  (maintained by Salatiel/Gustavo), not worked around in the migration.
- Production has NO Puppetfile and NO r10k: modules are hand-deployed (root-owned dirs 2014–2021;
  puppet_infrastructure/meaningful_puppet/docker owned by `deployment`). This is why upstream
  metadata.json declares only stdlib. Our Puppetfile discipline is a real improvement, not tidiness.
- Production runs puppet_infrastructure 0.9.10 (deployed 2026-09-09) — past the declared 0.9.8
  baseline. Reconciliation-pass material.
- stdlib is 4.25.1 in production vs 9.7.0 in the lab; stdlib 9 removed validate_*/is_*. ADDED TO THE
  PRE-MIGRATION CHECKLIST: grep the class for stdlib-4-era functions.
- The full production module list (nginx 0.15, letsencrypt 9.2, openvpn 8.3, mysql 10.5, postgresql,
  rabbitmq, gitlab, camptocamp-systemd 3.0, saz-ssh, apt 7.7, docker 3.14, ...) is the dependency
  roadmap for the remaining Phase 1 classes. Decision: run ONE batch Forge compatibility audit against
  this list, converting future Category-1 blocks into predictions.

## 2026-09-30 — Networking cluster UNBLOCKED: root cause was version pinning, not Puppet 8
Supersedes the 2026-07-01 "network_config is a module-wide blocker" entry (that entry stays as history).
Decision: network_dhcp, network_static, openvpn_server, network_vpn come off blocked.txt. The
network_dhcp reimplementation candidate is retired.
Evidence: puppet-network 2.2.1 declares openvox >= 8.19 (a Puppet-8-API module) and depends on
filemapper < 5.0.0 and kmod < 5.0.0. Unpinned `mod` lines made r10k install filemapper 5.0.0 and
kmod 5.0.0, which `puppet module list` flagged `invalid`. That is the mechanism behind the July
"puppetx/filemapper won't load" error — a major-version bump outside the consumer's declared range,
not an incompatibility. Pinned to filemapper 4.0.0 + kmod 4.1.0, ran `puppet generate types` and
restarted puppetserver, and network_dhcp went GREEN with the ORIGINAL manifest (fixture iface).
Standing rules (all three):
  1. Always pin a module to a version INSIDE its consumer's declared range. Never leave `mod` unpinned.
  2. After every r10k install, run `puppet module list` and treat any `invalid` as a FAILURE.
  3. After adding a module that ships custom types, run `puppet generate types --environment
     production` AND restart puppetserver before testing.
Fixture rule extended: interface names are fixtures too — `p8test0` for network_* classes (the node is
netplan-only; pointing ifupdown at the real NIC is a connectivity hazard).
Lesson: "unverified diagnosis stood for two months" — a Category-1 block must record the exact module
versions installed and whether puppetserver was restarted, or it is not a diagnosis.

## 2026-09-30 — Lab runs OpenVox, not Perforce Puppet
Fact: openvox-agent 8.24.2 / openvox-server 8.11.0 on the lab master. Vox Pupuli modules now declare
`openvox` (not `puppet`) in metadata.json requirements; the lab satisfies them natively.
Implication: no Phase 1 impact (same API). For Phase 6, "Puppet 8 vs OpenVox 8" is a production
runtime decision that belongs with Gustavo — flagged now so it is not a surprise later.

## 2026-10-01 — Ad-hoc `codex exec` calls must close stdin and carry a timeout
Evidence: the network_static header-fix bookkeeping call (`codex exec ... '<prompt>'`, run from the
advisor's shell with stdin an open socket) sat idle in ep_poll for ~47 minutes with no file change.
`codex exec` reads extra prompt input from stdin when stdin is not a TTY; the socket never reached
EOF. Re-run with `</dev/null` completed in under a minute (commit 1e846b7).
Rule: every advisor-issued `codex exec` runs as `timeout <N> codex exec ... </dev/null > <log> 2>&1`.
Never pipe it through `tail` (buffers all output until exit, hiding a hang). The wrapper
`codex_migrate_class` is unaffected in practice but should gain `</dev/null` too — tooling change for
Salatiel to approve.
Also recorded: headers for "validated unchanged" classes MUST name module deps + versions in the
manifest (network_static failed review on this; network_dhcp's header has the same gap — historical,
not retro-annotated here, flagged for the reconciliation pass).

## 2026-10-01 — Baseline drift: 9 pending manifests are NOT release-0.9.8 content
Finding: `d93f147 Baseline import` carried older upstream revisions for 9 pending classes. Verified
byte-identical matches: rsyslog_server == upstream 3fa2cc1 (2025-06-25); ssl_base == 2388bd7
(2025-02-20). Also differing from release-0.9.8: user_kde_lock_screen, puppet_boot_run,
letsencrypt_base, filesystem_apt, user_desktop, user_desktop_sudoer, node_base_desktop. The other
pending manifests are identical to 0.9.8.
Why it matters: the wrapper runbook never tells Codex to bring a class to 0.9.8 content, and the
reviewer diffs against 0.9.8. A "validated unchanged" run on drifted content either fails review or
stamps false `[from: release-0.9.8]` provenance (violates Ruling B).
Decision (advisor tier): ADDED TO THE PRE-MIGRATION CHECKLIST — diff the local manifest (and its
templates/files) against release-0.9.8 before invoking Codex. Drifted classes are blocked pre-Codex
with evidence and escalated. Whether to baseline-sync (option A), defer to reconciliation (B) or use
a distinct marker (C) is Salatiel's ruling: .codex_state/escalations/rsyslog_server.md.
Blocked so far: rsyslog_server, ssl_base (ssl_base gates 7 dependents).

## 2026-10-01 — required_base must cover parent dirs/resources a class needs from another class
puppet_commush (`require => File["${localdir}/bin"]`) and hello_world_flask_common (dir under
/opt/puppet-infrastructure, absent on the baseline node) both list filesystem_base in internal_deps
but had empty required_base, which is the ONLY column the harness expands. internal_deps is ordering
metadata; it does not put the base in the test catalog. Set required_base=filesystem_base for both
pre-Codex; both went GREEN and passed review. Expect the same for the other filesystem_base consumers
(backup_rsnapshot_pre, filesystem_apt, filesystem_yum, firewall_secure*, hashman_base,
hello_world_flask) — check each at hazard item 4 rather than bulk-editing the plan.
Convention observed: Codex now titles its order commit `P8: record migration order after <class>`;
reviewers have accepted it as the regenerate commit. The reviewer's check 1 still names
`P8: regenerate migration order` literally — align the wording (Salatiel's tooling).

## 2026-10-01 — Ruling: baseline drift resolved by baseline-sync (option A)
Decision (Salatiel): a pending class whose local manifest differs from release-0.9.8 is brought to
0.9.8 content BEFORE migration, in its own commit `P8: baseline-sync <class> to release-0.9.8`,
then migrated through the normal wrapper/reviewer loop. Supersedes "block and escalate" from the
baseline-drift entry above (that entry stays as history).
Procedure (advisor tier; it is a verbatim copy, so no Codex call):
  - `git -C ~/work/puppet_infrastructure show release-0.9.8:<path> > <path>` for the manifest and
    every template/file the 0.9.8 manifest references; verify each with diff -q afterwards.
  - Sync a template/file automatically only if no OTHER class (per release-0.9.8 `git grep`) uses it.
    A shared template whose 0.9.8 content differs from local, consumed by an already-Done class, is
    still Salatiel-tier: escalate (it changes a migrated class's behaviour).
  - Check that the 0.9.8 manifest does not rely on 0.9.8-only content of an internal dependency
    (params, resources) that our local copy lacks; if it does, escalate.
Applied: rsyslog_server (manifest + listener_simple.conf.epp + new rsyslog-hosts.logrotate.epp;
0.9.8 server needs only include rsyslog_base + Service['rsyslog'] from base) and ssl_base (manifest
only). Both unblocked. Remaining drifted pending classes are synced as the loop reaches them.
CLAUDE.md hazard checklist gains item 8 to carry this into every class.

## 2026-10-05 — Identity preconditions order a define after user_base (internal_deps), not a block
Finding: user_kde_lock_screen's exec runs `user => $title` (fixture p8testuser). The fixture account
is deliberately absent on the baseline node, so the exec/unless cannot execute until something
creates the user. In code the define does not depend on user_base (production callers user_desktop*,
node_base_desktop supply the account); on the test node it does.
Decision (advisor tier, plan fix): add user_base to internal_deps (test-node ordering edge, consistent
with internal_deps being an environment-specific projection) and set required_base=filesystem_base,user_base.
Rationale: a required_base must itself be validated first; user_base is pending (complexity 7), so
borrowing it earlier would test an unproven base. required_base does not affect ordering in
gen_migration_order.py — only internal_deps does. Prose depends_on unchanged.
Apply the same check to any define with `user =>`/home-path consumption of its title (hazard item 4).
Also: baseline-sync of files/user_kde_lock_screen/configure_lock_screen.sh (dd3e1dc) was done with
user_kde_lock_screen_common; its other consumer is user_kde_lock_screen (pending). When that define is
synced, 0.9.8 renames mytimeout/mylockgrace -> screenlock_timeout_minutes/screenlock_grace_seconds;
its local callers user_desktop, user_desktop_sudoer, node_base_desktop are pending AND drifted, and their
0.9.8 versions already use the new names — sync each at its turn; none is Done, so no escalation.

## 2026-10-26 — HQ rulings on the engine diagnosis (batch entry)
Source: `.codex_state/escalations/2026-10-26-engine-rulings.md` (authoritative text; section refs
are to `.codex_state/diagnosis/2026-10-26-engine-diagnosis.md`). One entry per ruling batch, as HQ asked.
1. Baseline → release-0.9.10. SUPERSEDES 2026-07-01 "Declared upstream baseline: release-0.9.8" and
   the UPSTREAM_BASELINE.md "do not chase 0.9.10+ mid-phase" policy. Condition confirmed:
   release-0.9.8..release-0.9.10 touches only docker_container.pp, rsyslog_server.pp and four rsyslog
   templates. Tools and instructions name release-0.9.10, never upstream HEAD. `[from: release-0.9.8]`
   → `[from: release-0.9.10]` only where manifest+templates+files are byte-identical between the refs
   (script-verified, one commit). docker_container is re-migrated under the new gate; rsyslog_server
   migrates from 0.9.10 directly (SUPERSEDES its 2026-10-01 sync-to-0.9.8 and withdraws the CTO
   question). The Issue #122 mysql rewrite stays out until released (CTO decision 5).
2. GREEN v2 (Epic 1, 1.1–1.5) approved in full: run 2 must exit 0; `executed successfully` and
   `removed` on run 2 fail; outer `timeout` on every agent run and every `codex exec`; revert-first in
   wrapper and reviewer; coverage signal; reviewer v2 (templates/files diffed, two-diff method, JSON
   verdicts, header module claims vs `puppet module list`, scope check on blocked.txt/candidates);
   re-review sweep of the 31 done classes. SUPERSEDES the "practical idempotency" GREEN (run-2 regex,
   rc 2 accepted). Until the sweep ends the 31 are "done under gate v1", not quoted externally as verified.
3. Generation model: three paths by class category. Unchanged-validated (manifest+templates+files ==
   baseline, pregate + compile-only pass) → advisor reverts, runs harness, writes header + tracker,
   `record_green.sh` commits, no Codex. Syntax-work → Codex with the orientation packet; one run per
   class is the target, a second needs a reason in the run record. Records → `record_green.sh` only.
   The reviewer never learns who authored a change. SUPERSEDES 2026-07-01 "Generation model: Codex
   generates in-repo" (artifacts "born via Codex"), which practice had already departed from.
4. Pre-VM gates (Epic 2) approved: `pregate.sh` on the laptop; `test_class.sh --compile-only` on the
   master plus standing composite compiles after every green. puppet-lint and the pre-commit hook are
   mandatory.
5. Overhead (Epic 3) approved: Tier-0 revert (confirm GRUB cause by console screenshot first;
   GRUB_RECORDFAIL_TIMEOUT=2, not 0; apt-daily/unattended-upgrades timers off in the baseline; hard
   poweroff for the NODE ONLY; new snapshot P8NODE_BASELINE_GREEN_v2). The master keeps ACPI and its
   never-restore rule. Orientation packet + record_green.sh; per-attempt metrics JSONL (tracked, own
   commit `P8: record metrics after <class>`, reviewer-exempt); single sources (one hazard checklist
   file, runbook in the repo, Puppetfile exported on every change, generated rules digest).
   Host-only/static-IP network is the first project AFTER the sprint.
6. Lab master: extra_files mount + throwaway p8test PKI + Hiera fixture keys built by an idempotent
   script in `.codex_state/tools/`, nothing production-derived, then a new master snapshot. Pin the 5
   unpinned Puppetfile lines to today's installed versions first. 6a: `passwd_common` on puppet8master
   is LAB-LOCAL (every master carries its own; not a copy of production's) and stays in puppet8node.pp
   as part of the lab baseline. Its resource types/titles are listed via compile-only (never file
   contents) so coverage and the reviewer can separate them from the target's. The engine never reads
   or edits it; harness runs depend on nothing it manages except the harness user's SSH access.
7. Modules: sysctl = thias-sysctl 1.0.8 (fallback augeasproviders_sysctl with the /etc/sysctl.conf
   delta recorded as a behaviour difference) — SUPERSEDES the 2026-09-30 "candidate replacement
   augeasproviders_sysctl" lead and blocked.txt's "no Puppet 8 module" text. htpasswd = citrin-htpasswd
   1.0.3 after the advisor diffs its providers against leinaddm 0.0.3 (identical-semantics swap =
   advisor tier). user_samba stand-in script accepted, status "mock-apply only / behaviour unverified".
   Pins inside the consumer's range; `invalid` = failure; generate types + restart after custom types;
   Windows-only dependency warnings (puppetlabs-powershell, puppetlabs-reboot via docker) are EXPECTED.
8. Classes: puppet_boot_run provisional = drop `ensure => running`, keep `enable => true`, recorded as
   "upstream defect fixed locally" unless upstream 4ae2e35 shows a conflicting intent (then ask HQ).
   Import gnome_lock_screen, firewall_ipv6_drop_policy_desktop, rsyslog_apparmor_exception as
   baseline-sync. Defective done classes reconcile to the baseline shape via the normal loop after the
   sweep: sysmon_puppet_cert_status re-migrated faithfully (its apt_update replacement is a Phase-1
   violation); filesystem_yum loses its duplicated directories and gets correct provenance — this
   SUPERSEDES 2026-07-01 "Pattern A: leaf classes self-declare prerequisite dirs inline" (now superseded
   by required_base); network_dhcp 0ecf985's extra edits are recorded, not reverted; deleted body
   comments/warnings restored where the baseline has them. Fixture rule enforced retroactively
   (firewall_addon_caching_nameserver.json → p8test0). `nginx_frontend_domain.pp:247` `Integer()` is a
   syntax fix (Puppet 8 strict mode).
9. Queue (Epic 4): plan fixes; Forge pins (non-openvox-only now, the 8 openvox-only pins prepared but
   unapplied until the CTO runtime answer); baseline-syncs; escalation files; `prod_nodes` secondary
   sort key. Order: node_base closure leaves first, then nginx/ssl, composites last within their cluster;
   zero-declaration classes sink to the bottom until the CTO rules.
10. Infrastructure: second (host-only) NIC on the node VM inside the sprint. EL9 + Ubuntu Incus
    containers after the sprint. RHEL9 VM after the CTO's RHEL count. Desktop VM in Phase 3. Samba DC deferred.
11. Phase 3: YAML check format with mandatory `derived_from` upstream lines and negative controls that
    must fail on the clean baseline. Pilots after the sprint: backup_rsnapshot, ssh_secure,
    nginx_static_domain; then the node_base closure. CLAUDE.md gains a Phase-3 scoping section.
12. Process: hazard items 9–13 approved. `.git/info/exclude` wholesale `.codex_state/` exclusion is
    replaced by an explicit `.gitignore` (logs and necessary_modules.txt stay ignored, everything else
    under .codex_state/ tracked, no more `git add -f`) — SUPERSEDES the 2026-07-26 convention
    "candidates force-added past the .codex_state/ exclude". Toolchain recorded retroactively (below);
    a 1-class canary re-run is mandatory after any toolchain change. Diagnosis files are committed only
    after the passwd-layer class-name list is reduced to a count. A generated "current rules" digest is approved.
13. Sprint order: 0 → 3.1 → 1.1–1.3 → 2.1–2.2 → 1.4 → 1.5 + HQ checkpoint → 3.2–3.5 → 4.1–4.3 + HQ
    checkpoint → resume /migrate-next with metrics. One commit per step (`P8: engine:`), never with
    unrelated worktree changes. "6–9 h for 50 classes" is a target to be tested, not quoted outside.
Toolchain (retroactive record; SUPERSEDES 2026-07-26 "Codex 0.145.0, gpt-5.6-sol" as current state):
codex-cli 0.159.2, model gpt-6.1-sol (changed 2026-09-30 per ~/.codex/config.toml.bak.20260930_234019,
no entry at the time), reasoning effort xhigh, Codex plugin skill "superpowers" 6.4.2
(openai-curated-remote) observed loaded in runs; advisor claude-opus-5-5; reviewer subagent
`model: opus` (unpinned alias in .claude/agents/reviewer.md).

## 2026-10-26 — HQ amendment: the laptop is a production Puppet 5 node; ruling 4 amended; baseline confirmed
Fact: the advisor laptop is a PRODUCTION Puppet 5 node (puppet-agent 5.5.22 at /opt/puppetlabs, agent
service active). Rule: no system ruby, no Puppet 8 packages, no gems are installed on it; nothing in the
engine runs `puppet` on the laptop. (The advisor's earlier request to `apt install puppet puppet-lint`
there is withdrawn; shellcheck 0.11.0 and bats 1.13.0 were installed instead.)
Ruling 4 AMENDED (supersedes "pregate.sh on the laptop ... parser validate, allowlisted puppet-lint" as
to WHERE): `puppet parser validate` and puppet-lint run on puppet8master over ssh. puppet-lint is
installed with /opt/puppetlabs/puppet/bin/gem at a pinned version by the master-fixtures script
(ruling 6). pregate prints the tool versions it used. Everything else in pregate stays laptop-side.
Ruling 1 baseline pin CONFIRMED: release-0.9.10 == upstream commit cf477c6 (not the moving branch).

## 2026-10-26 — passwd_common (lab-local) resource listing, per ruling 6a
Provenance (ruling 6a): `passwd_common` on puppet8master is lab-local, part of the lab baseline in
puppet8node.pp, not a copy of production's; the engine never reads or edits its source.
Listing via compile-only (`test_class.sh --compile-only`, filter `.codex_state/tools/compile/filter.rb`,
types/titles only): Class[Passwd_common] is in puppet8node's catalog and declares **0 resources**
(every compile on 2026-10-26: puppet_backup, node_base debian/redhat attempts, meaningful_desktop
closure). Coverage (harness and compile) selects a target's resources by class tag, so passwd_common's
resources — if it ever gains any — are never attributed to a target; the filter prints a PASSWD_COMMON
count/title line on every compile so a change is visible. Harness dependence on it: none observed beyond
the harness user's SSH access (it manages nothing on the node today).
Incident (recorded for honesty): while prototyping, a ruby JSON parse error echoed one full puppet8node
catalog into the advisor's terminal. With Passwd_common empty, no passwd content was exposed. The shipped
filter withholds the input on every error path (lab-tested with a marker string).

## 2026-10-26 — Node revert refreshes apt lists (correction to sprint step 3.1)
Finding (1.5 sweep, caching_nameserver): on P8NODE_BASELINE_GREEN_v2 `Package[bind]` failed with mirror
404s (`bind9_9.18.39-0ubuntu0.24.04.2` no longer in the pool). The snapshot's /var/lib/apt/lists date
from 2026-02-17; under the old baseline the apt-daily timer refreshed them shortly after each boot (the
diagnosis saw lists dated 10-15/10-18 on restored nodes). Disabling the timers (ruling 5) froze them.
Decision (advisor tier; keeps the ruled snapshot unchanged): revert_node.sh runs a synchronous
`apt-get -q update` (timeout 180 s) after boot and before any harness run, and fails the revert if it
fails. This keeps the ruling's intent — no apt activity concurrent with a harness run — and restores
current lists. Cost: ~12 s per revert (measured 12.2 s; revert 39 s total). REVERT_METRICS gains apt_update_s.
Any verdict recorded on the frozen lists before this fix (caching_nameserver) is superseded by a re-review.

## 2026-10-27 — HQ rulings at sprint checkpoint 1 (re-review sweep: 8 PASS / 23 FAIL)
1. Sweep accepted: 8 of the 31 git-done classes are verified. Git stays the fact for DONE. A DERIVED state
   is added (status.py, from the persisted reviewer-v2 verdicts in `.codex_state/reviews/`): "verified
   (gate v2)" = the latest verdict for the class's current effective commit is PASS; otherwise "done (gate
   v1, reconciliation pending)". A class returns to verified only through a reviewer-v2 PASS recorded
   after its fix commit.
   - Groups A (records only, 3) and B (comments/format, 13): advisor-direct, as a RECORDED ONE-OFF
     EXCEPTION to ruling 3 (2026-10-26), valid for gate-v1 reconciliation only. Method for B: the baseline
     file + the re-applied syntax hunks + a 2-line header; the diff vs the baseline shows only those;
     reviewer-v2 PASS per class; one commit per class. Done after 3.2 and 3.3 exist.
   - C, D, E: the normal loop after the sprint, at the head of the queue in this order: rsyslog_base →
     rsyslog_client → docker_container → filesystem_yum. firewall and sysmon_puppet_cert_status sink with
     the zero-declaration classes. E's plan fix (backup_rsnapshot_pre required_base) goes into 4.1.
2. Unguarded execs at the baseline (user_base, user_lock, linux_policies_user, mysql_server): option (a),
   per class, NO exemption list. The added guard must test the command's post-condition so the effect is
   preserved. One escalation per class (command, guard, why the effect is unchanged), marker per 3,
   batched for the CTO. user_base's escalation is written first and HQ confirms that one before it is
   applied; mysql_server: record whether upstream 874f854 already guards it.
3. Marker approved and generalised: `[from: <ref>; upstream defect fixed: <short>]`, used for
   puppet_boot_run, the exec guards, fqdn_rand_uuid and filesystem_sec. The generator and status.py parse
   it (with a test). Word order on the tracker line stays the CLAUDE.md loop-invariant form
   `<class> Done [...]`; the parser also accepts the historical `Done <class> [...]` lines.
4. Master snapshot (puppet-lint gem installed 2026-10-26) deferred to checkpoint 2, after the
   master-fixtures script has run; Salatiel takes it then.
5. Old node snapshot P8NODE_BASELINE_GREEN kept through checkpoint 2.
6. filesystem_sec: fixed locally with the minimal change (assign into a new variable instead of
   reassigning the parameter), marker per 3; on the CTO upstream-defect list with the note that the
   production nodes must all pass the parameter explicitly (the default branch never compiled on Puppet 8).
7. Reviewer: the 1.5 sweep ran general-purpose subagents carrying reviewer.md verbatim (this session had
   loaded the pre-v2 agent definition); a fresh session uses `subagent_type: reviewer`.
8. Evidence that gate v2 catches ENGINE errors, not only class errors: the 1.5 sweep found two defects in
   the engine itself, both fixed in place and the affected classes re-reviewed — (a) the v2 node snapshot
   froze apt lists at 2026-02-17 because ruling 5 disabled the apt timers, so `Package[bind]` 404'd
   (revert-first made it visible; fix 6947198, revert now refreshes lists); (b) the run-1 count and run-2
   regex missed puppetlabs-firewall 8 Resource-API creations (`defined 'ensure' as 'present'`), so a
   created rule showed 0 events (fix 90a8a44; the exit-0 rule still protected run 2).
Sequence from here: 3.2 → 3.3 → A/B reconciliation → 3.4 → 3.5 → 4.1–4.3 (E plan fix, exec-guard and
filesystem_sec escalations, master-fixtures script) → checkpoint 2.

## 2026-10-27 — Step 3.3: advisor-direct path mechanics; re-migration is a plain `P8: migrate` commit
1. Path decision is a tool, not a judgement: `classify_path.py <class>` → unchanged-validated (identical to
   the baseline + pregate CLEAN + compile-only OK; advisor-direct, no Codex), syntax-work (Codex),
   baseline-sync first (hazard 8), context-gap (a Hiera key, a mandatory-parameter fixture or a
   required_base the compile lacks: block category 3 resolutions), or ERROR (decide nothing). An
   inherited (also-in-baseline) pregate finding counts as a finding: such a class is syntax-work, because
   ruling 3 requires pregate to pass. An advisor-direct class that is not GREEN falls back to Codex.
2. A re-migration of a done class (the A/B reconciliation now; C/D later) is a new `P8: migrate` commit made
   by record_green.sh, not a new commit type: the subject is identical on every path, so the reviewer
   cannot tell who or which path produced it (ruling 3, P1). review_class treats a class with an earlier
   migrate commit as a re-migration: pre-existing drift is what the commit replaces (provenance ok, with
   the replaced paths in the detail) and DIFF A (final vs baseline) carries the whole claim. A first
   migration still fails provenance on pre-existing drift. Effective commit = the newest migrate commit
   (generator, status.py "verified", reviewer — unchanged code paths).
3. The tracker marker of a re-migrated class becomes `[from: release-0.9.10]`: the content is now baseline +
   reviewed translations. This is a new migration, not the retro-annotation CLAUDE.md forbids.

## 2026-10-27 — A/B reconciliation done (HQ ck1 ruling 1): 16/16 reviewer-v2 PASS; one routing correction
All 16 group-A/B classes were re-migrated advisor-direct (baseline text + attribute-rename hunks + 2-line
header → revert-first harness GREEN → record_green.sh → reviewer v2, `--fresh`): every one PASS. status.py:
24 verified (gate v2) / 7 done (gate v1, reconciliation pending) = groups C, D, E, left for the normal loop.
Correction to the reconciliation list (2026-10-27): firewall_addon_xrdp's `state => ['ESTABLISHED']` →
`'ESTABLISHED'` is NOT noise to revert. With puppetlabs-firewall 8.3.0 the one-element array is re-applied on
every run (`state changed 'ESTABLISHED' to ['ESTABLISHED'] (corrective)`, gate v2 RED): the provider parses a
one-element state back as a String. The string form produces the same `--state ESTABLISHED` rule, so it is
an API translation and was kept, with the reason in the header; the reviewer verified it in the module source.
Translation choice for firewall attributes: rename only, values kept (`provider => 'ip6tables'` →
`protocol => 'ip6tables'`, `action => drop` → `jump => drop`; the type accepts both and upcases jump values).
One reviewer FAIL on the way (firewall_addon_caching_nameserver header named `puppetlabs-firewall` without a
version) → fixed via `record_green.sh --fix`, re-reviewed PASS; record_green's header-check now refuses it (b15d041).
dns_client's params fixture was reordered (8.8.8.8, 1.1.1.1) so run 1 is not a no-op; nginx_default_removal's
empty run 1 was justified by the reviewer (nginx absent on the baseline node).

## 2026-10-27 — Step 3.4: per-attempt metrics (ruling 5 / F.9)
Events, not hand-written records: every tool appends what it measured to the untracked
`.codex_state/logs/metrics/events.jsonl` — classify_path (path), the harness on EVERY exit (rc, revert-first,
run-1 events, duration, die reason, and per agent run the node's last_run_summary: transaction_uuid,
resources total/changed/failed, time), revert (REVERT_METRICS), the wrapper (codex rc/seconds/timeout and token
usage from ~/.codex/sessions rollouts — tokens, tool calls, model, effort, cli version; account ids are never
copied), record_green (commits) and review_class verdict (verdict, failed checks, check seconds).
`metrics.py close <class> --outcome ...` folds the events since the class's previous close into ONE record in
the TRACKED `.codex_state/runs/metrics.jsonl` (append-only history, P2-exempt) and commits it alone as
`P8: record metrics after <class>` (refused if anything else is dirty). Reviewer exemption: reviewer.md forbids
`.codex_state/runs/` (the records name the generation path, i.e. who authored) and states that metrics
commits are never part of a review; the reviewer tool already ignores `P8: record` subjects. Two token figures
are kept: `codex_tokens` (Codex's total_tokens, which recounts cached input every turn) and
`codex_tokens_uncached` (fresh input + output); the diagnosis's "68 k/class" must be re-derived against one of
them, stated. Metrics never change a verdict: every emitter is best-effort.

## 2026-10-27 — Step 3.5: single sources for the engine's instructions
1. Hazard checklist: ONE file, `.codex_state/rules/hazards.md` (13 items: CLAUDE.md's 8 + diagnosis G items
   9–13 approved by ruling 12, with the runbook §5 lessons folded in). CLAUDE.md @-imports it, the skill
   points to it, the wrapper appends it to every Codex prompt. Edit only there.
2. Runbook: tracked at `.codex_state/rules/CODEX_RUNBOOK.md` (moved from ~/.config/infra_populi/; the old file is
   renamed `CODEX_RUNBOOK.md.moved-to-repo-2026-10-27`, not deleted). §2 now records through record_green.sh
   only; §5 defers to the hazard file; the wrapper's own recording override is removed (no second copy).
3. Puppetfile export on every change: record_green.sh refuses while `export_puppetfile.py --verify` finds the
   master's Puppetfile different from `.codex_state/lab/Puppetfile`; an updated export may ride in the class's
   migrate commit (record_green allows it; the reviewer's scope check counts it as a state file).
4. Generated "current rules" digest: `.codex_state/rules/CURRENT_RULES.md`, derived by
   `gen_rules_digest.py` (rule lines per entry, newest first; SUPERSEDED marks from `supersedes <date>
   "<title>"` references; unmatched references listed). The engine pre-commit hook refuses a staged
   DESIGN_DECISIONS.md whose digest is not regenerated and staged with it. Read it as an index into this log,
   never instead of it.

## 2026-10-27 — Step 4.1b: Forge pins applied (non-openvox-only) and the htpasswd provider diff (ruling 7)
Applied to the lab master's Puppetfile (r10k; `puppet module list` before/after: +4 modules, 0 invalid; r10k
purged puppet_infrastructure as always, redeployed by the next harness run; `puppet generate types` +
puppetserver restart for the custom types): puppetlabs-mysql 17.3.0 (puppet >=8 <10), thias-sysctl 1.0.8
(ruling 7; puppet <9), citrin-htpasswd 1.0.3 (ruling 7), puppet-openvpn 11.0.1 (declares puppet AND openvox
>=7 <9; 12.0.0 is the openvox-only line). Repo export updated (22 pins).
htpasswd provider diff, as ruling 7 requires (leinaddm-htpasswd 0.0.3 vs citrin-htpasswd 1.0.3, Forge tarballs
sha256 c492bb7e… / fbd0b3c5…): providers htpasswd/parsed.rb and htgroup/parsed.rb BYTE-IDENTICAL; types
identical once whitespace is ignored except the Puppet-3 wrapper `module Puppet; newtype(...)` →
`Puppet::Type.newtype(...)` (the very API Puppet 8 removed); functions ht_crypt/ht_md5/ht_sha1 moved from 3.x
`Puppet::Parser::Functions` to 4.x `htpasswd::ht_*` with the same algorithms (user_sysmon calls none of them).
Result: identical semantics for user_sysmon → module swap, advisor tier. Caveat recorded: citrin's metadata
declares puppet >=5.5.10 <8.0.0 (informational; the types load: user_sysmon COMPILE OK on OpenVox 8.24.2).
sysctl: thias-sysctl 1.0.8 loads on OpenVox 8 (firewall_addon_openvpn_server compiles with
Sysctl[net.ipv4.ip_forward] once its 3 `action` are probed as `jump`) → ruling 7's augeasproviders fallback is
not triggered. blocked.txt: firewall_addon_openvpn_server UNBLOCKED (remaining work is syntax); user_sysmon
re-categorized 1 → 5 (needs a Naemon/Thruk monitoring-server node; module blocker resolved).
Prepared, not applied (ruling 9): `.codex_state/lab/Puppetfile.openvox-only.prepared` (puppet-nginx 8.4.0,
puppet-letsencrypt 13.4.0 + puppet-epel 6.0.0, puppet-openvpn 12.0.0, rabbitmq/gitlab outside the 87; saz-ssh and
saz-sudo held; saz-resolv_conf 8.0.1 already in the lab is openvox-only — flagged). ntp: no pin until production's
ntp module is read (escalation, 4.2).

## 2026-10-27 — Step 4.1c: baseline-syncs (C3) and the three imports (ruling 8): 90-class universe
Baseline-synced verbatim to release-0.9.10 (cf477c6), one `P8: baseline-sync` commit each, none shares a drifted
template/file with a done class (`git grep` in the baseline): filesystem_apt (+files/apt/apt-update-kernel.sh),
letsencrypt_base, puppet_boot_run (+files/etc/puppet_boot_run.sh), rsyslog_server (+4 templates; ruling 1:
migrates from 0.9.10 directly), user_kde_lock_screen, user_desktop, user_desktop_sudoer.
NOT synced: node_base_desktop — its baseline passes parameters to rsyslog_client, whose local copy is the
pre-baseline (group D) version, i.e. "the baseline needs newer dep content" (hazard 8) → escalation (4.2).
Imported from the baseline as baseline-syncs: gnome_lock_screen, firewall_ipv6_drop_policy_desktop,
rsyslog_apparmor_exception, each with an advisor-scored plan row (rsyslog_apparmor_exception:
required_base=rsyslog_base for Service['rsyslog']) and a pending tracker line → 90 classes. Composite
meaningful_desktop now compiles its full 7-class direct closure (same expected first error, now from
firewall_ipv6_drop_policy_desktop.pp:13).

## 2026-10-27 — Step 4.1d: lab-master fixture state (ruling 6) built by master_fixtures.sh
`.codex_state/tools/master_fixtures.sh all` (idempotent; second run = OK x4) on puppet8master:
- extra_files: `[extra_files]` mount in /etc/puppetlabs/puppet/fileserver.conf → /etc/puppetlabs/code/
  p8test_extra_files (root:puppet 0750); puppetserver restarted once (mount change only). The default auth.conf
  already allows /puppet/v3/file_content to every node.
- pki: a self-signed "p8test throwaway CA" (O = "p8test lab fixture (THROWAWAY, not a real CA)") and one server
  cert CN p8test.invalid (SANs *.p8test.invalid, star.example.com), 10 years; 2048-bit DH; laid out under every
  name the manifests source (ssl/<prefix>.{crt,key,pem,intermediate.crt}, -key.pem, -chain.pem for prefixes
  p8test and star.example.com — the lab Hiera's example hashman::sslprefix; ssl/db/*; openvpn/keys/*). 19 files,
  keys 0640 root:puppet. The CA key never leaves the temp dir and is discarded. Marker records the cert sha256.
- hiera: data/p8test_fixtures.yaml (sysmon::basedir/address/backdir/backdays,
  puppet8node::postfix_smtp_node::relayuser/relaypass — fake values) as a hierarchy level AFTER Common, so it
  can never override an existing lab key. hiera.yaml was rewritten by Ruby YAML (backup kept beside it).
Verified on the real lab: sysmon_backup COMPILE OK (was: lookup of sysmon::basedir failed); engine fixture
`extra_files_probe` (revert-first) fetched puppet:///extra_files/ssl/p8test.crt to the node and went GREEN.
Nothing is production-derived. The master now differs from its last snapshot (puppet-lint gem, 4 Forge modules,
these fixtures): HQ takes the new master snapshot at checkpoint 2 (ck1 ruling 4).

## 2026-10-27 — Step 4.2a: upstream-defect registry; the reviewer may read it
`.codex_state/rules/upstream_defects.md` lists every class whose marker is (or will be) `upstream defect fixed`:
defect, the RULED change (or none yet), status (`ruled` / `applied <commit>` / `pending HQ`), CTO note. It is a
rules file, not an escalation: the reviewer may read it (reviewer.md), review_class prints the ruled change with
the diffs, and `records` fails a defect marker whose class has no `ruled`/`applied` entry. With such a marker
DIFF A may contain exactly the ruled change in addition to ordinary translations. It doubles as the CTO batch.
Entries now: filesystem_sec (ruled, ck1 ruling 6), puppet_boot_run (ruled, ruling 8), openvpn_nm_connection
(ruled per ck1 ruling 3: fqdn_rand_uuid → stdlib fqdn_uuid; class still blocked otherwise), user_base (pending HQ —
its escalation is written last in 4.x and HQ confirms it), user_lock / linux_policies_user / mysql_server
(pending; ruling 2's mysql question answered: upstream 874f854 does NOT guard the cert-generation exec, it moves it
verbatim into the new mariadb_server.pp:99-102).

## 2026-10-27 — Step 4.3: fleet-weighted order; HQ re-migration queue in the order file
Pending order = dependencies first (unchanged topological rule), then `prod` DESCENDING, then cx/dep/p8/name.
`prod` is read live from `.codex_state/diagnosis/fleet_class_usage.md` (production node statements, composites
propagated) — the generator's single source, NOT a copied plan column (P2). Result, as ruling 9 asks without any
cluster list: the node_base closure first (packages_base 59, firewall_secure 59, puppet_boot_run, filesystem_apt,
sysmon_base, firewall_secure_extra, then node_base itself), then the ssl/nginx stack (ssl_base 38 …
nginx_frontend 24), prod-0 classes last. The HQ ck1 re-migration order lives in
`.codex_state/rules/remigration_order.txt` (`first` = ahead of the pending queue: rsyslog_base → rsyslog_client →
docker_container → filesystem_yum → backup_rsnapshot_pre; `sink` = after it: firewall,
sysmon_puppet_cert_status); the order file renders the still-unverified ones and `Next class` follows that order.
The "verified (gate v2)" derivation moved into the generator; status.py uses it (one implementation).

## 2026-10-27 — HQ rulings: production facts settled (no CTO tier for this phase)
1. STANDING FACT: the runtime is OpenVox, settled since the project started. "Runtime decision" is deleted from
   every open list. SUPERSEDES ruling 9's "8 openvox-only pins prepared but unapplied until the runtime answer"
   (2026-10-26 "HQ rulings on the engine diagnosis") and the hold in "Step 4.1b": the prepared openvox-only pins are
   applied now (inside declared ranges; generate types + puppetserver restart; clean `puppet module list`). The
   nginx/ssl stack is unparked.
2. Upstream defects are fixed in infra_populi only, with the `upstream defect fixed` marker; the running list lives
   in `.codex_state/upstream_defects.md` for reference; no upstream patches and no escalation of these to anyone.
   SUPERSEDES "batched for the CTO" in ruling 8 (puppet_boot_run), ck1 rulings 2 and 6, and "Step 4.2a" (the registry
   moves from .codex_state/rules/ to that path and loses its CTO wording). Reading (advisor, flagged at checkpoint 2):
   this also confirms the proposed user_base post-condition guard (escalations/user_base-exec-guard.md) and makes
   option A of escalations/openvpn_server-upstream-defects.md the rule (drop our duplicate service; marker).
3. All production nodes are agent-mode; every catalog comes from the master. firewall_addon_hosting: find what
   permits outbound to the master on 8140 (with firewall_secure); if present the lab failure was fixture/ordering —
   rebuild the test; if absent add the OUTPUT accept for the master on 8140 with the marker. Unblock either way.
4. mysql: Issue #122 is merged at upstream 874f854 and is the code that will run. mysql_server migrates from
   874f854; mariadb_server and mysql_db are imported from it; each is annotated `[from: 874f854]` as a per-class
   baseline exception (like docker_container's `[from: release-0.9.8]`). SUPERSEDES ruling 1's "the mysql rewrite
   stays out until released (CTO decision 5)" and 4.2a's remark on 874f854. Universe: 92 classes.
5. Migrate everything: no retire list. Fleet usage is a priority ORDER, never a filter — zero-declaration classes stay
   in the queue, sorted last. hello_world_flask* stays. SUPERSEDES ruling 9's "zero-declaration classes sink until the
   CTO rules" (they sink, permanently in the queue) and every "retire/park" option (diagnosis C14).
6. RHEL: due diligence applies; extra_packages_el and the RedHat branches stay in scope. Post-sprint infrastructure:
   revive the existing RHEL9 VM (re-base, install OpenVox, check `subscription-manager status`) alongside the EL9 container.
7. Sysmon: the monitoring side lives in another repository. user_sysmon and the sysmon_* checks get synthetic node
   fixtures for the paths/users the classes expect, labelled mock-apply where the real service is absent — the same
   rule as user_samba (ruling 7, 2026-10-26).
8. The "Decisions needed" and "CTO" sections of the diagnosis and the checkpoint files are rewritten to reflect 1–7.

## 2026-10-27 — Ruling 7 mechanics: node fixtures and the mock-apply label
New optional plan column `node_fixture` = a synthetic node fixture manifest
`.codex_state/tools/tests/fixtures/node/<name>.pp` that the harness renders into the managed block BEFORE the class
(the generator fails if the file is missing; coverage still counts only class-tagged resources). A GREEN with a
node fixture is MOCK-APPLY: syntax and idempotency proven, behaviour not. The tracker marker gains
`; mock-apply: <short>` (parser/generator/status/records), written by `record_green.sh --mock-apply`, which is
REQUIRED exactly when the plan names a node_fixture; review_class `records` fails a mismatch either way and shows
the label to the reviewer (reviewer.md). Fixtures: `sysmon_server` (naemon system user/group, /etc/thruk,
/etc/naemon/conf.d/contacts — user_sysmon) and `samba_dc_standin` (stateful stand-ins for pdbedit, ldbsearch,
create-user.pl, set-user-samba-hash.sh keeping a fake store, so user_samba's unless-guards see its own effect;
the 2026-10-26 ruling-7 stand-in). The sysmon_* check classes need no fixture: they are node-side NRPE checks whose
prerequisites (nagios plugins, lib64 symlink) come from packages_base / filesystem_lib64.
REAL LAB: user_sysmon revert-first GREEN with its fixture (Htpasswd + contact file created, run 2 clean);
user_samba GREEN with its stand-in once a throwaway probe added the repository-standard
`$localdir = lookup('filesystem::localdir')` (hazard 7; the real fix is the class's own syntax work; probe
reverted, its GREEN stamp deleted). blocked.txt: user_sysmon and user_samba UNBLOCKED (3 remain:
extra_packages_el — RHEL node, post-sprint; mount_shares_desktop — desktop fixture; openvpn_nm_connection —
NetworkManager).

## 2026-10-27 — HQ rulings at sprint checkpoint 2
1. Confirmed: user_base's post-condition guard (HQ confirmed 06:10; the determinism check — the command is a pure
   decode of the .b64 file — is recorded in escalations/user_base-exec-guard.md) and openvpn_server option A (drop our
   duplicate service, notify the module's resource).
2. linux_policies_user: prefer a true post-condition guard if the policy lines are queryable state
   (dconf/gsettings/xdg): guard = "any current value differs from desired". If the lines are opaque, a login-session
   guard is acceptable only if the exec cannot take effect without a session anyway — then say so in the marker. One
   attempt; if neither holds, block it as "intentionally non-idempotent; needs a logged-in desktop fixture (Phase 3)".
3. rabbitmq and gitlab (and therefore puppet-archive, pulled in only for rabbitmq) are REMOVED from the lab Puppetfile
   (r10k --force, clean module list): meaningful_puppet's dependencies, not infra_populi's, and extra modules add noise
   to the reviewer's header oracle. Their pins are kept in a note for the company-layer upgrade.
   SUPERSEDES the rabbitmq/gitlab part of "HQ rulings: production facts settled" ruling 1 as applied in pf1.
4. saz-ssh 13.1.0 and saz-sudo 9.0.2 are held for Phase 1; upgraded at Phase 6 module alignment, with re-review.
5. ntp/chrony from production (`puppet module list` on the production master, 2026-10-27): puppetlabs-ntp v8.5.0 and
   puppet-chrony v1.0.0. Pin the OpenVox-compatible release of each inside its declared range; confirm from node_base.pp
   which one is included under which condition; record the parameter renames between production's versions and the
   pins for the parameters node_base passes.
6. /migrate-next resumes after the master snapshot and the old node snapshot deletion. First batch: `/migrate-next 7`
   (the gate-v1 re-migrations, rsyslog_base first), then stop with a batch report built from the per-attempt metrics
   (wall per class, Codex runs per green, reviewer verdicts, reverts) — the engine's first measurement.

## 2026-10-27 — Checkpoint-2 rulings 3–5 applied on the lab master
- Removed rabbitmq 15.0.0, gitlab 11.1.0 and archive 8.1.0 (r10k --force; their 12 generated pcore types removed from
  .resource_types/ so nothing stale remains); pins kept as a note in .codex_state/lab/Puppetfile.openvox-only.prepared.
- ntp/chrony (production: puppetlabs-ntp 8.5.0, puppet-chrony 1.0.0): pinned the newest releases declaring a range that
  includes the lab runtime — puppetlabs-ntp 11.2.0 (puppet >=8 <10; stdlib >=4.13.1 <11) and puppet-chrony 6.0.0
  (openvox >=8.19 <10; stdlib >=4.25.1 <11); lab stdlib 9.7.0 is inside both. node_base.pp:134-160: chrony on
  `os.family == RedHat`, ntp on every other family; with `$custom_ntp` it passes only `servers => $ntp_servers`, else a
  plain include. Parameter diff, production → pin (from the Forge tarballs): ntp `servers` is Array[String] in 8.5.0
  and 11.2.0 with identical Debian defaults; the class lost `config_template` and gained `logfile_user`/`logfile_group`
  — node_base passes neither. chrony `servers` is `Chrony::Servers` (Hash[Host, Optional[Array]] | Array[Host]) with the
  same default pool hash in 1.0.0 and 6.0.0; 6.0.0's Debian.yaml sets `servers: {}`, which never applies (node_base uses
  chrony only on RedHat). → no rename affects node_base. Module list: 0 invalid (only the known Windows-only docker
  warnings). Composite node_base_debian now compiles past ntp; its expected first error is firewall_secure's pending
  `action` syntax (composites.txt updated).
- saz-ssh 13.1.0 / saz-sudo 9.0.2 held for Phase 1 (ruling 4).
- Observed: the old node snapshot P8NODE_BASELINE_GREEN is gone from the node's snapshot tree (v2 now hangs under
  "Codex Setup Done"); the node was found powered off and was brought back by revert_node.sh.

## 2026-10-27 — Master snapshot P8MASTER_BASELINE_GREEN_v3
HQ took the master snapshot `P8MASTER_BASELINE_GREEN_v3` OFFLINE after commit 0a71977 (master state: puppet-lint 4.3.0,
the 27 Puppetfile pins of .codex_state/lab/Puppetfile, regenerated .resource_types/, the master_fixtures.sh state:
[extra_files] mount + p8test PKI + Hiera fixture level). The previous master snapshot v2 was deleted by HQ. The old node
snapshot P8NODE_BASELINE_GREEN was deleted by HQ; the node baseline is P8NODE_BASELINE_GREEN_v2. The master is still
never restored by the engine (standing rule); the snapshot is HQ's recovery point.
Next: `/migrate-next 7` (the gate-v1 re-migrations), then snapshot_master.sh + read-only VBoxManage permissions
(HQ VM-operations ruling) in one engine commit.

## 2026-10-27 — HQ VM-operations ruling: snapshot_master.sh and read-only VBoxManage permissions
`.codex_state/tools/snapshot_master.sh <P8MASTER_NAME> [--dry-run]` is the only master shutdown the engine performs:
take-only (never restore/delete/edit), offline via ACPI with a timeout (on timeout it refuses and leaves the master
running — never a hard poweroff), refused while any engine run is live (test_class.sh, codex_migrate_class/codex
exec, review_class check, composite_compile, record_green, revert_node), while the master is not running, when the
name exists or is malformed, when the worktree is dirty, or when the master Puppetfile differs from the repo export.
The description is generated: repo HEAD, pinned baseline, Puppetfile sha256, `puppet module list` sha256 + count.
After the take it starts the master headless and verifies SSH, puppetserver active and 8140 status running; name +
UUID are appended to `.codex_state/lab/master_snapshots.jsonl` (commit it). `.claude/settings.json`: the blanket
`VBoxManage *` allow is replaced by read-only `list`, `showvminfo` and `snapshot <vm> list` on both VMs plus the
script; denied on both VMs: snapshot restore/restorecurrent/delete/edit, unregistervm, modifyvm; on the master also
direct snapshot take, controlvm poweroff and acpipowerbutton (shutdown only through the script). revert_node.sh keeps
its own node operations (script internals are not Bash-tool commands). CLAUDE.md "Node lifecycle" updated.

## 2026-11-10 — HQ rulings before batch 2 (1/3): per-class expected_run2_events
Ruling: a plan column `expected_run2_events` (`;`-separated `Type[title]`) names the ONLY resources allowed to report
events on harness run 2, for a class whose upstream design re-runs something every agent run. Not a general
exemption: every entry needs a class-header justification line `# Expected run-2 events: <refs> — <why>` (enforced by
record_green's header-check and review_class `records`, which also rejects a justification line without a plan
entry) and the reviewer verifies the justification independently against the code/module (reviewer.md).
Mechanics: the harness unions the entries of the target and its expanded required_base (a base's justified events
travel with it); run 2 is GREEN only if every event line belongs to one of those resources; exit 2 is accepted only
when caused solely by expected events; any other exit stays RED; it prints `RUN2_EXPECTED_EVENTS: N from <refs>`.
First use: packages_base `Exec[apt_update]` — packages_base.pp:19 `class { 'apt': update => { frequency =>
'always' } }`, the comment at :11 states the intent ("make sure apt-get update ... runs on each puppet run"), and
puppetlabs-apt 11.3.2 update.pp:13-15/89-93 turns 'always' into `refreshonly => false` (module-documented).
Phase 5 question for HQ (recorded, not acted on): `frequency => 'daily'` instead of 'always'.

## 2026-11-10 — HQ rulings before batch 2 (2/3): SSH ControlMaster; firewall_secure fixture
`.codex_state/tools/sshmux/ssh` adds `ControlMaster=auto`, `ControlPath=~/.ssh/p8-cm/%C`, `ControlPersist=300` and execs
the next ssh on PATH; test_class.sh and revert_node.sh put it first on PATH (so `timeout … ssh` and `rsync -e ssh` are
multiplexed; the reviewer is covered because review_class runs the harness). revert_node.sh sends `ssh -O exit` to the
node before the hard poweroff so no stale control socket outlives a revert. Real lab: revert-first fixture run GREEN
with live masters for node and master. firewall_secure's fixture `acl` = the harness SSH source as the node sees it
(192.168.77.203 via `$SSH_CLIENT`), so rule 100 accepts the harness before the 15/min NEW-connection limit; that
address is DHCP-assigned — re-checked before every dispatch (hazards.md item 12). firewall_secure_extra: if
xtables-addons/geoip cannot be installed on the node → escalate and continue (ruling).

## 2026-11-10 — HQ rulings before batch 2 (3/3): plan edits are the advisor's; hazard 14
Codex's plan commit 7bc4be6 (firewall required_external=firewall) stands. Runbook §2b: plan columns are advisor
authority; Codex reports a missing prerequisite as one structured line
`MISSING_PREREQUISITE: <column>=<value> — <evidence>` and stops; the advisor verifies, commits `plan(<class>)` and
dispatches again (skill step 6b; it is that class's second Codex run, with the reason in the metrics note).
Hazard 14 (hazards.md, mechanised in pregate as `hazard14-module-base`): a class using a Puppetfile module's
defines or native types (inventory now maps each type to its module and env/vendored) or `Exec['apt_update']`
without declaring the module's base class and without plan required_external for it. classify_path routes a class
whose ONLY finding is hazard 14 to context-gap (a plan fix), not to Codex. Real lab: flags firewall_secure (and,
informationally, the verified firewall addons, which went GREEN without Class['firewall']); clean for
sysmon_puppet_cert_status, nginx_proxy_smtp_auth_ppa, packages_base.

## 2026-11-11 — HQ rulings before batch 3 (5): the desktop regex node weighs 20 machines
`prod` (secondary sort key after dependencies) is now production MACHINES = servers + 20 × desktop statements
(fleet_class_usage.md columns; the desktops/ regex node covers 20 laptops per the production document). firewall_secure
78, gnome_lock_screen 20, openvpn_server 3: the desktop closure sorts above the three-node tier (dependencies still first).

## 2026-11-11 — HQ rulings before batch 3 (1, 6): metrics phases; expected run-2 events stated explicitly
Every event now carries a duration (pregate, path, harness, codex, record, revert; review = mechanical check start →
verdict), so `metrics.py close` stores `phases`: wall = dispatch (first harness/Codex/revert start) → verdict (last
review end); within it every second goes to the highest-priority covering phase (review > codex > record > harness),
the rest is `wait`; prep (first event → dispatch, incl. classification and pregate before dispatch) and pregate_s
are reported separately. A harness run inside a review or a Codex run counts as that phase (no double counting).
The harness records where each expected run-2 ref comes from — the target's own plan entry or inherited via an
expanded required_base class — prints `[own: …; inherited: <ref> via <class>]` and puts it in the harness event; the
run record keeps it (`run2_expected`) and `metrics.py batch-report <classes>` renders the batch table with phases
and the run-2 expectations spelled out. Batch-1/2 records predate this and show no phases.

## 2026-11-11 — HQ rulings before batch 3 (2): authority enforcement under a Codex run marker
`.codex_state/rules/advisor_only.txt` (single source, globs): migration_plan, blocked.txt, DESIGN_DECISIONS,
upstream_defects, baseline.env, rules/* (runbook, hazards, digest, exceptions, remigration order, this list), tools/*
(engine code incl. compile/composites.txt), escalations/*, diagnosis/*, sprint/*, reviews/*, runs/*, .claude/*,
CLAUDE.md. The wrapper exports CODEX_RUN=1 around `codex exec`; the engine pre-commit hook refuses any staged
advisor-only path under it. Because `--no-verify` bypasses hooks, the wrapper also audits after the run: every commit
since the run started and every advisor-only file whose content changed during the run (files already dirty before
the run are compared by blob hash, so the advisor's own work in progress is not flagged) → `AUTHORITY_VIOLATION` on
stderr and exit 5. blocked.txt is now advisor-only: the runbook (§1, §4) has Codex report `BLOCKED: category <N> —
…` + evidence and stop; the advisor writes the entry (SKILL step 6). record_green's commits (class files, tracker,
order file, Puppetfile export) are outside the list. The wrapper derives its repo from its own location.

## 2026-11-11 — HQ rulings before batch 3 (4): dynamic prerequisite probe in pregate
`node_inventory.py --refresh` reverts the node and records every path of the clean P8NODE_BASELINE_GREEN_v2 root
filesystem (find -xdev; 146,292 paths, 50 s) into an untracked cache; pregate answers "exists on the clean reverted
node?" from it (one revert per snapshot, not per class). pregate extracts the absolute paths a class consumes —
parents of its file resources (literal, interpolated, $var and array titles), link targets, local sources, exec/cron
command paths — resolving `lookup()` variables against the master's Hiera (sent in the same ssh round trip), and
reports `hazard4-prereq` for each missing path that no class of the required_base closure declares and that no
provider listed in `.codex_state/rules/provided_paths.txt` (advisor-maintained, evidence per line; first entry
/etc/nginx ← class nginx) creates. classify_path routes probe-only findings to context-gap. Validation: the sysmon_base
case is flagged with filesystem_lib64 removed from the closure and clears with it; 0 findings over all 38 done classes
(no false positives); batch-3 pre-scan flags nginx_frontend (`/opt/puppet-infrastructure/bin`, missing
required_base=filesystem_base — a real catch).

## 2026-11-11 — HQ rulings before batch 3 (3): the pre-commit hook runs the tests
No commit lands with a failing test. The engine pre-commit hook runs the fast subset on every commit
(`pytest -m "not slow and not repo_state"`, 139 tests, ~7 s) and the full suite when a batch report
(`.codex_state/escalations/batch-*.md`) is staged; a failure rejects the commit. `slow` = clone and stub-lab
harness tests (6 files); `repo_state` = the live tracker-vs-git consistency test, which is inconsistent by design
while record_green's own commit is being made. Codex commits through record_green go through the same gate.

## 2026-11-10 — batch 3: run-2 report stage; glob refs; runbook minimal-change rule
1. Gate v2 gains a REPORT stage. A resource that changes below the notice log level (nginx_frontend_domain's baseline
   `notify { "Generated Upstream members ...": loglevel => 'debug' }`) makes run 2 exit 2 with no console line, so the
   console filter could neither excuse it nor name it (Codex run 1 BLOCKED cat 3, correctly). When run 2 exits 2 and the
   console shows nothing unexpected, test_class.sh reads the run's `last_run_report.yaml` with the node's own Puppet
   ruby and lists changed resources that have no console event; each must match the plan's expected_run2_events or the
   run is RED. An unreadable report fails closed.
2. expected_run2_events refs may contain `*` (any text) for titles built from the define title or params; everything
   else matches literally. First user: `Notify[Generated Upstream members for *]` (nginx_frontend_domain; a notify
   resource changes on every run in production too, so this is the baseline's behaviour, not a migration artefact).
3. CODEX_RUNBOOK §2 step 3: change only what Puppet 8 / the gate rejects; inherited `(also in baseline)` lint is left;
   baseline comment lines are never deleted or rewritten (add a line beside a stale one); an `HQ ruling for this class`
   packet line fixes the change's shape. Evidence: run 1 also reordered parameters (parameter_order lint, baseline-
   inherited, not a compile error) and replaced the two baseline comment lines above the ruled `Integer()` change —
   both would fail review (comments_preserved). Run 1's edits were discarded; run 2 is dispatched with this runbook.
4. (same day) classify_path no longer routes a baseline-identical class to syntax-work for baseline-inherited
   `lint:parameter_order` alone (COSMETIC_INHERITED): Puppet 8 accepts the order (compile-only still decides) and §2.3
   tells Codex to leave it, so a dispatch would be empty. Other inherited lint (legacy_facts, top_scope_facts, ...) stays
   syntax-work — those are real Puppet 8 breaks. First case: nginx_frontend.

## 2026-11-10 — HQ batch-3 acceptance (1/4): a recorded GREEN must start on the latest revert
record_green.sh refuses any GREEN whose harness run did not start after the node's latest revert. Mechanism: every
successful revert_node.sh run ends by reading the node's state token — kernel boot ID (`/proc/sys/kernel/random/boot_id`)
and the sha256 of `last_run_summary.yaml` (`absent` if none) — and `records.py revert-mark` writes it as the latest revert
(`.codex_state/logs/node_revert.json`, local). Right before run 1 the harness reads the token again (`revert_node.sh
--node-state`, no VM action) and `records.py fresh-check` compares: a different boot ID = rebooted or reverted elsewhere,
a different last_run hash = an agent run in between. The verdict goes into the GREEN stamp (`revert: {fresh, boot_id |
reason}`) and is printed as `NODE_FRESH: yes|no`. record_green's `verify-fresh` requires `fresh` AND the stamp's boot ID
equal to the latest revert's, so a revert after the GREEN (e.g. a reviewer run) also voids it; a pre-rule stamp without
revert state is refused. Strict for `--fix` records too (re-run `--revert-first`; ~2 min). The harness still reports a
stale run GREEN — it is evidence, just not recordable. CODEX_RUNBOOK §2.4: after iterating on a used node, finish with
`test_class.sh --revert-first`. Evidence for the rule: firewall_ipv6_drop_policy_desktop's recorded GREEN (batch 3) was
"not reverted first". Real node token read OK (boot aa9bd922…, last_run present in the snapshot).

## 2026-11-10 — HQ batch-3 acceptance (2/4): notify events accepted; Phase 5 backlog file
`Notify[...]` expected run-2 events are accepted on the same basis as `Exec[apt_update]`: upstream behaviour that
reports a change on every agent run, allowed only through a plan expected_run2_events entry with a header
justification. The Phase 5 list now has a single source, `.codex_state/rules/phase5_backlog.md` (advisor-only via
rules/*): item 1 apt frequency 'always' → 'daily' (moved from the 2026-11-10 batch-2 entry's "Phase 5 question"),
item 2 replace notify resources with notice()/debug() calls, with every carrier found by grep (nginx_frontend_domain
:256/:262, mariadb_server :64 — pending, will need the same plan entry —, ssl_base :98 conditional).

## 2026-11-10 — HQ batch-3 acceptance (3/4): three intervention counters
Metrics records (schema 2) carry `interventions: {codex, advisor, human}` instead of one `human_interventions`; `close
--interventions codex=N,advisor=N,human=N` (a bare number is refused: say whose action it was). Each counts EPISODES
after dispatch (prep before dispatch is not one): codex = Codex stopped and handed back, repaired its environment, or
overstepped its authority; advisor = the advisor stepped in (fix after a RED or a stop, recording on Codex's behalf, a
second dispatch); human = Salatiel/HQ acted. `summary` and `batch-report` show the three. The 22 schema-1 records
(batches 1–3) are append-only; their counters come from `.codex_state/runs/interventions_backfill.jsonl`, one line per
attempt citing its basis from the record's note: zero human (HQ), codex 4 (firewall and firewall_secure: plan /
composites commits beyond authority, before the 2026-11-11 marker; nginx_frontend_domain run 1 stop;
firewall_ipv6_drop_policy_desktop's refused record), advisor 5 (filesystem_yum, packages_base, sysmon_base,
nginx_frontend_domain, firewall_ipv6_drop_policy_desktop). The schema-1 field was named human but was used for advisor
actions (packages_base, firewall_ipv6 = 1 each); both read as advisor now.

## 2026-11-10 — HQ batch-3 acceptance (4/4): skipped tests carry a reason in the report
The engine pre-commit hook runs pytest with a JUnit XML and reads each skipped test's reason from it.
- **Reasons are mandatory.** A skip without one (`@pytest.mark.skip` with no reason, i.e. "unconditional skip")
  rejects the commit.
- **Each skip is printed.** The hook prints `TESTS: skipped <module>::<test> — <reason>` for every skip.
- **Batch reports must name them.** When a batch report is staged, the full suite runs, and the report must name
  every skipped test (it then states the reason beside it). Otherwise the hook rejects the commit and prints the
  lines to add.

Today's only skips are the three opt-in LAB tests in test_compile.py ("needs puppet8master (set P8_LAB_TESTS=1)").
They run the compile filter on the real master and were run on demand today: 11/11 passed. The batch-3 report gains
a "Skipped tests" addendum, and the skill's END OF RUN step requires that section.

## 2026-11-10 — HQ batch-3 acceptance B: the Phase 3 runner
`.codex_state/tools/phase3.py` implements ruling 11 (2026-10-27): checks per class in `.codex_state/checks/<class>.yml`
(advisor-only), laptop-side Python over ssh.

1. **derived_from references the baseline.** Every check carries baseline references, each `{path, lines, text}`
   (the text must be an exact substring of those lines) or `{path, sha256}`. They resolve at the class's baseline
   commit through baseline.py, never at the local tree. The file's `baseline:` must equal `baseline.py for <class>`.
2. **Probes test the node only.** The runner has one execution path, `ssh puppet8node sudo -n bash -s`, with the
   probe on stdin and the ControlMaster shim. `validate` refuses:
   - any other lab host or address, scp/sftp/rsync, and ssh to anything but 127.0.0.1/localhost;
   - Puppet runs, service or package changes, rm/tee/chmod-style edits, and redirects into a file.
3. **Negative controls are mandatory (≥1) and must FAIL on the freshly reverted node.** An `invariant` (holds before
   and after) needs `why_invariant` and must PASS on the clean node. Any miss makes the set INVALID, and the class is
   never applied.
4. **Run order:** revert → CLEAN phase → apply with the gate-v2 harness (NODE_FRESH) → APPLIED phase. A failed
   check after apply is a FINDING (exit 1). An invalid set exits 2, an apply or environment failure 3.
5. **Output:** JSON + JUnit (suites `phase3.<class>.clean` / `.applied`) in `checks/results/<class>/<UTC>-<role>`.
   Harness metrics events go to `logs/phase3-metrics`, never into Phase 1 records.
6. **The reviewer re-runs the checks and spot-checks derivation.** It runs `run --role reviewer` and `spot` (3 random
   references printed beside the baseline lines read fresh), then records a `verdict`. PASS = both runs valid +
   identical per-check outcomes on the same check file + derivation ok. Findings do not fail a review.
7. **Authoring minutes:** each check file records its own measured wall clock (`authoring.minutes`, required).

Pilots authored and validated (backup_rsnapshot 5 checks, ssh_secure 14, nginx_static_domain 8; 59 baseline
references), not run: per HQ they run after the network change, as its canary. Report:
`escalations/phase3-pilots.md`. CLAUDE.md gains the Phase-3 section that ruling 11 asked for.

## 2026-11-10 — HQ: lab-network design approved (stop until step review)
HQ approved the host-only/static-IP design (escalations/lab-network-static.md):
- **Addresses:** 192.168.56.10 (master) / .20 (node).
- **NIC1:** stays bridged for internet. NAT is a follow-up plan, written once host-only control is proven.
- **Canary:** firewall_secure + rsyslog_client re-verification, plus the three Phase 3 pilots.
- **Added to the plan:**
  - step 0 verifies that the master certificate's SANs are name-only (read today: DNS only);
  - the `puppet8master-wifi` / `puppet8node-wifi` fallback aliases are added in step 4 and kept until both snapshots
    are refreshed and verified (step 9).

No step runs until HQ's step review returns; step 1 (`modifyvm`) is Salatiel's.

## 2026-11-10 — HQ: Phase 5 backlog item 3, dead ssh options
`Protocol 2` and `UsePrivilegeSeparation yes` in ssh_secure (local :59/:79, baseline :57/:77) are ignored by OpenSSH
≥ 7.5; the node runs 9.6p1. They go to `rules/phase5_backlog.md` as item 3 (removal). Phase 1 keeps them verbatim.

## 2026-11-10 — HQ: Phase 3 mutating probes (opt-in)
A check may change the node only if it opts in.
- **Declaration:** `mutates: <declared change>`. Its `probe` is then the action, and `effect` is a read-only probe
  that `expect` is matched against. The evidence is the effect, never the action's own output; the action's rc and
  output are recorded alongside.
- **Validation:**
  - the action keeps the host rules (no other host, nothing master-ish, no Puppet runs);
  - the effect keeps every read-only rule;
  - a mutating check must be a negative control;
  - an `effect` without `mutates` is refused.
- **Clean phase:** only the effect runs, and it must fail. The action never runs before apply, so the node the harness
  applies to stays the reverted baseline.
- **Applied phase:** read-only checks first. Mutating checks follow in file order, only if every read-only check
  passed; otherwise each one is recorded `not_run` (exit 1, JUnit skipped).
- **Never on the master:** the runner's only execution path is the node.
- **First use:** backup_rsnapshot `daily-backup-executes` runs the cron's command once and checks daily.0 for a
  byte-identical /etc/hostname.
- **Reviewer:** reviewer.md now judges the declaration against the action. 11 new runner tests.

## 2026-11-10 — HQ: fixture PKI names the fixture domain (master_fixtures.sh pki v2)
The throwaway p8test server certificate gains `DNS:p8test.example.com` and `DNS:*.p8test.example.com` (the harness
fixture domain of the nginx/ssl classes), keeping p8test.invalid, *.p8test.invalid and star.example.com.
- **How:** the pki section's marker moves to `.p8test_pki_v2`. A v1 layout is replaced as a whole (new CA, new server
  cert, same file names, CA key discarded), and the v1 marker is removed only after v2 is written.
- **Applied to the master 2026-11-10 16:21Z** (ruling-6 fixture state; nothing else touched):
  - CHANGED 19 files, `openssl verify` OK, and a second run reports OK.
  - The new server cert's sha256 is 29:34:A9:…:81:E7 (replaces 50:DF:0A:…:AC:99 of 2026-10-27).
  - The next master snapshot (network plan step 9, v4) captures it.
- **The first run exited 2 after doing all its work:** I had left a stray quote on the script's last line.
  - shellcheck never sees the REMOTE heredocs, so a new test runs `bash -n` over every remote script. It is proven to
    catch that error.
- **New pilot check:** nginx_static_domain `https-name-verifies`, a hostname-verified TLS handshake against the
  bundle's CA.

## 2026-11-10 — lab network step 4: tracked overlay setting (HQ step review C)
`.codex_state/lab/lab.env` `NODE_NET=bridged|hostonly` is read by revert_node.sh; `P8_NODE_NET` overrides it in tests
only; an unknown value fails before any VM action; an absent file means bridged.
- **`bridged`:** unchanged behaviour, proven by tests and one real revert.
- **`hostonly`:**
  1. Reach the restored v2 node over `puppet8node-wifi`.
  2. Apply the overlay: enp0s8 192.168.56.20/24 via netplan, and the hosts line for puppet8master.example.com →
     192.168.56.10.
  3. FAIL unless a fresh (`-S none`) SSH to `puppet8node` shows `$SSH_CONNECTION` 192.168.56.1 → 192.168.56.20 and the
     node resolves the master to 192.168.56.10.
  4. Run the usual checks.
  5. Mark the state token last; no agent run.

The setting flips to hostonly in step 6 with the aliases, and is removed with the overlay in step 9.

Steps executed so far (escalations/lab-network-static.md):
- step 0 PASS;
- step 1 (Salatiel: master NIC2) verified;
- step 1a (HostKeyAlias on all lab aliases, seeded from the trusted address entries; `-wifi` fallbacks; BatchMode
  connects) PASS;
- step 2 (master enp0s8 192.168.56.10 under the dead-man timer, disarmed after the path-asserted checks) PASS;
- step 3 (one-off node trial: 8140 and getent asserted over host-only, noop agent rc 0, apt over NIC1) PASS, node
  reverted.

## 2026-11-10 — lab network steps 5–7 done; host-only is the engine's path
- **Addresses:** the main aliases now resolve to 192.168.56.10 (master) and .20 (node), and lab.env is `hostonly`.
  revert_node.sh applies the v2 overlay and proves the path on every revert.
- **Params:** the harness-source ACL params are 192.168.56.1, and rsyslog_client's `target_ip` is 192.168.56.10.
- **Master:** `/etc/hosts` resolves the node to .20, and — found by the step 7 sweep — its own name to .10 (was its
  Wi-Fi .166).
- **Documents:** CLAUDE.md Facts, hazards.md item 12 and the revert_node.sh header follow.
- **Next:** the canary (step 8), then the snapshot refresh (step 9) and the Wi-Fi-off proof (step 10). The `-wifi`
  aliases stay until step 10 passes.

## 2026-11-16 — HQ: a misused `--fresh` is a usage error, not a verdict
`review_class.py check <class> --fresh` is the post-migration mode. It is valid only while the class's migrate commit
is HEAD, or followed by nothing but record_green's own record/regenerate commits (at most 3).
- **Anything else is refused before any check or harness run** (so no node revert happens) with `USAGE ERROR … Re-run
  without --fresh`, exit 2, and no draft.
- **No verdict from an older draft:** a `<class>.refused` marker makes `verdict` refuse until a new valid `check`
  writes a newer draft.
- **reviewer.md:** on a USAGE ERROR, record no verdict and report the line.
- **Cause:** the 2026-11-10 canary verdict for firewall_secure (FAIL on `git` only, 27b6cdf), where the mode, not the
  class, was invalid. Proven on the real repo: `check firewall_secure --fresh` now exits 2 and the node is not
  reverted. 6 tests.

## 2026-11-16 — lab network step 9 (node): P8NODE_BASELINE_GREEN_v3 is the baseline; overlay and lab.env removed
- **The snapshot.** P8NODE_BASELINE_GREEN_v3 (UUID 00832142-4600-491e-a6a6-f11612254934) was taken offline after a
  clean poweroff from v2 plus the host-only overlay: enp0s8 192.168.56.20/24 (netplan 60-p8-hostonly.yaml) and hosts
  puppet8master.example.com → 192.168.56.10.
- **No agent run in between (HQ D).** Only non-mutating checks ran between the overlay and the poweroff (ping, path
  assert, node→master 8140, getent, default route via enp0s3), and the state token's last_run was still the snapshot's
  (a78c35bc7dc9…).
- **revert_node.sh** restores v3 and, after every restore, fails unless a fresh SSH (`-S none`) comes 192.168.56.1 →
  .20, enp0s8 holds .20/24, and the node resolves the master to .10. The overlay mode and `.codex_state/lab/lab.env`
  are gone (HQ C), and so is the tests' `P8_NODE_NET`.
- **node_inventory.py** reads the snapshot name from revert_node.sh (P2: one source); the inventory was refreshed for
  v3 (146,320 paths).
- **Verified:** two consecutive real reverts, then the `guarded_exec` fixture GREEN with NODE_FRESH yes.
- **v2 is kept** until HQ rules on deletion.

## 2026-11-16 — lab network step 9 (master): P8MASTER_BASELINE_GREEN_v4; snapshot_master.sh health check fixed
- **The snapshot.** snapshot_master.sh's first real run took P8MASTER_BASELINE_GREEN_v4 (UUID
  0d267a84-3ff8-4645-950c-6454b3b298f7). It shut the master down by ACPI in 5 s, took the snapshot offline and
  restarted the master. The description names what changed since v3 via the new `--note`: enp0s8 192.168.56.10, the
  hosts entries for the node (.20) and the master's own name (.10, the step-7 fix), and pki v2.
- **The refusal.** The script then refused at its health check: it matched `active running ` exactly (with a trailing
  space), which only a stub ending in a newline produces. The real `status/v1/simple` prints `running` with no
  newline.
- **Fix.** Whitespace-normalised comparison (also tolerating a TTY's `\r`); 5 tests with the real output shapes.
- **Record.** Because of the refusal, the record line in `.codex_state/lab/master_snapshots.jsonl` was appended after
  the fact from VBoxManage's own listing (name, UUID, description), marked `recorded: after the fact …`.
- **HQ item 6 asserts** on the restarted master, all PASS over the path-asserted helper: enp0s8 = 192.168.56.10/24;
  puppet8master.example.com → .10; puppet8node.example.com → .20; puppetserver active and 8140 running;
  node→master:8140.
- **v3 is kept** until HQ rules on deletion.

## 2026-11-16 — lab network project complete (step 10)
With the laptop's Wi-Fi off (`wlo1` down, no default route), every lab path held over host-only:
- SSH to both VMs, with the path asserted (192.168.56.1 → .10 / .20);
- node → master:8140;
- a compile on the master.

When Wi-Fi came back, the laptop's DHCP address had changed (.203 → .200). That would have broken the old
harness-source ACL fixtures, and no longer matters. The `-wifi` fallback aliases are removed (backup
`~/.ssh/config.pre-p8net-step10`).

Final lab facts:
- master 192.168.56.10 and node 192.168.56.20 on vboxnet0; laptop 192.168.56.1;
- NIC1 bridged for internet only;
- baselines P8NODE_BASELINE_GREEN_v3 / P8MASTER_BASELINE_GREEN_v4;
- v2 / v3 kept until HQ rules on deletion.

Leftover backups, kept until HQ says otherwise:
- `~/.ssh/config.pre-p8net-step{1a,6,10}` and `~/.ssh/known_hosts.pre-p8net-step1a`;
- `/etc/hosts.pre-p8net` and `/etc/hosts.pre-p8net-step7` on the master.

Next, per HQ: a separate NIC1 → NAT plan.

## 2026-11-16 — HQ: mismatch controls in Phase 3 checks
A check may carry `mismatch: {varies, probe}`: the same probe with one value deliberately wrong, judged against the
same `expect`.
- **Mandatory** where the probe hands a name, user, key, cipher or vhost to a tool and takes its verdict. Validation
  detects this: openssl s_client; curl with a Host header or `--resolve`; ssh with user@host or a
  Ciphers/KexAlgorithms/MACs/HostKeyAlgorithms/authentication option; su/runuser/`sudo -u`; mysql/psql/smbclient/
  ldapsearch with a user. Such a probe without a mismatch is refused.
- **Optional** for direct state reads.
- **When it runs:** after apply, for each passing check, and it must FAIL. If one passes, the check does not
  discriminate: the set is INVALID, exit 2, and mutating actions are not run. A failed check does not run its
  mismatch. It is never run on the clean node.
- **Reporting:** results and JUnit carry `<id>.mismatch`. The verdict's `reproduced` compares mismatch outcomes too.
  reviewer.md: a mismatch that only breaks the command is a derivation failure.
- **Cause:** pilot finding 9, OpenSSL 3's `Verify return code: 0 (ok)` on a failed hostname check.
- **Pilots updated:** ssh_secure (3 mismatches; password-auth-off reduced to its state read) and nginx_static_domain
  (8 mismatches, never varying the Host header: each port has a single server).
- **Re-runs:** both are re-run and re-reviewed because their check files changed. 16 new runner tests.

## 2026-11-16 — HQ: Phase 3 in the loop from batch 4; behaviour state; backfill between batches
After the Phase 1 reviewer PASS (skill step 5b), the advisor writes the class's check set from the baseline.
- **Running it:** validate, run, reviewer `--phase3`; results and reviews are committed.
- **Deferral:** a class that cannot be tested in this lab declares `deferred: {needs: second-node|browser|rhel|desktop,
  why}` with derived_from lines showing why; `run` refuses it.
- **Behaviour state:** pass / finding / deferred (plus none, unreviewed, stale, review-failed, invalid), DERIVED by
  `phase3.py state` from the check, result and review files (P2; no separate record file). It is shown in status.py
  beside the Phase 1 state.
  - stale = the check file changed after its review.
  - finding = the reviewer reproduced a failing check. It must have `escalations/<class>.behaviour.md` (flagged if
    missing) and never blocks the Phase 1 record.
- **Batch report:** a Behaviour section with the state table, authoring minutes, author/reviewer run times
  (`duration_s` in results, new) and review time (`review_s` in verdicts, new).
- **Backfill of the 45 done classes:** between batches, node_base closure first, then nginx/ssl.
- **Retention (HQ):** node v2 and master v3 stay through batch 4, then Salatiel deletes both. After the batch 4
  report, the advisor deletes its own lab-network backups (`~/.ssh/config.pre-p8net-*`,
  `~/.ssh/known_hosts.pre-p8net-step1a`, the master's `/etc/hosts.pre-p8net*`). 8 new tests.

## 2026-11-16 — batch 4: one lab run at a time; a revert proves internet
Two engine gaps surfaced by gnome_lock_screen's first Phase 3 review (FAIL, environment, 8f78d87).
1. **Lab lock.** I ran classify_path's compile-only for the next class while the reviewer's harness was applying, and
   it rewrote the master's node file mid-run.
   - `lab_lock.sh take|release|holder` holds a pid line in a lock file, read and written under a short flock on a
     mutex, so no descriptor is left open for a lingering ssh ControlMaster or VBoxSVC to inherit. A dead holder is
     replaced.
   - test_class.sh (every mode but --render-only), revert_node.sh and phase3.py run take it and refuse at once while
     another live run holds it. P8_LAB_LOCKED=1 passes it to their children: the nested revert, and the harness
     inside a phase3 run.
   - Advisor rule: while any run holds the lab, run nothing that writes the master's node file or touches the node,
     and write new check sets outside the worktree (the reviewer's `git` check requires a clean worktree).
2. **A revert proves internet.** The node once got no DHCPv4 lease on the bridged Wi-Fi (IPv6 only, no default route).
   apt-get update exited 0 on its fetch failures, so the revert reported SUCCESS and the reviewer's apply then could
   not install dconf-cli. revert_node.sh now waits up to 60 s for an IPv4 default route and fails without one, and
   fails on apt fetch or resolve errors. The intermittent lease loss is itself a home-LAN dependency (NAT plan, open
   for review).

9 + 3 tests; a real revert passes and leaves no lock behind.

## 2026-11-16 — batch 4: engine decisions; stopped on the bridged-Wi-Fi DHCPv4 loss
1. **Packages as path providers.** pregate's prerequisite probe counts a package the required_base closure installs as
   a provider (`provided_paths.txt` `package:<name>`, de8ef3a). A class that installs a package and runs its binary is
   no longer a context gap.
2. **Template facts only inside ERB tags** (bda7bbf): plain text is never a fact lookup.
3. **A define needs its params file** (641eced): classify_path reports a missing one as context-gap (hazards.md 10).
   The harness never renders a define from defaults, whatever compile-only does.
4. **Merged /usr** (72abaf0): the probe looks up `/bin/...`, `/sbin/...`, `/lib*/...` under `/usr` when the clean-node
   inventory shows the top directory as a symlink.
5. **One lab run at a time; a revert proves internet** (1a24f54; see its own entry). A `REVERT_FAILED` from the
   internet check stops the run like any other.
6. **Phase 3 deferrals are not reviewer-checked yet** (their state comes from the validated file). Proposed to HQ:
   `--phase3` on a deferred set.

Batch 4 stopped at 5/7 on the second DHCPv4 loss of the day: `escalations/lab-dhcp-bridged-wifi.md`, with the NAT plan
as the recommended fix. openvpn_server is prepared and waits.

## 2026-11-16 — HQ item 2: node selection from a tracked inventory
`.codex_state/lab/nodes.yml` (advisor-only) is the single source for the lab nodes. `nodes.py` is its only reader.
- **Per kind:** status, vm, alias, certname, hostname, hostonly_ip, baseline_snapshot, os_family, os, capabilities.
- **The kinds:** `ubuntu` is the current node, active and the default. `rhel9`, `kubuntu`, `gnome` and `ubuntu2` are
  planned p8lab-* VMs on host-only .21-.24, refused by the engine until brought up.
- **Selection:** `--node KIND`, else the plan row's new `node` column, else `P8_NODE`, else the default.
- **Who follows it:**
  - revert_node.sh: VM, snapshot, alias, address and hostname. Only ubuntu24-puppet8-Node or p8lab-* VMs, never the
    master. RedHat nodes assert a valid subscription and refresh dnf.
  - records.py: one latest-revert record per node; the stamps carry the node.
  - node_inventory.py: a cache per node.
  - pregate: the class's node.
  - test_class.sh in every mode: the alias; the master's node file `nodes/<certname>.pp`; the catalog, facts and
    compile certname; revert, fresh-check and stamp; per-node params `params/<kind>/<class>.json` before the shared
    fixture; compile-only on a RedHat node uses its own facts (`native`) and refuses `--facts debian`.
  - review_class.py: the node identities and the params of the class's node.
  - codex_migrate_class: reverts the class's node.
  - phase3.py: probes and reverts the class's node; a probe may name no lab node.
- **Steps:** n1 2417aca, n2 4714217, n3 b3ed59f, n4 69ca59b, n5 (this commit). 26 new tests.

## 2026-11-16 — HQ item 3: lab_vm.sh, the guarded script for new lab VMs
`lab_vm.sh` acts only on VMs named `p8lab-*`, like snapshot_master.sh does for the master. Every refusal changes
nothing, and every refusal path is tested (22 tests).
- **clone** a source VM into a new p8lab-* VM:
  - the source must be powered off, or cloned from one of its named snapshots;
  - its configuration and snapshot list are fingerprinted before and after, and a difference is an error;
  - the master is never a source.
- **modify:** powered-off only; a `--name` must stay p8lab-*.
- **start:** refused if MemAvailable minus the VM's memory would leave under 4096 MB.
- **stop:** ACPI with a timeout, or `--hard`.
- **snapshot take|restore:** offline only.
- **No delete verb:** deleting a VM or a baseline snapshot stays Salatiel's.
- **Settings:** allow the script; deny raw clonevm, createvm, startvm, controlvm, storageattach, and snapshot
  take/restore/delete/edit on any VM, beside the existing modifyvm and unregistervm denies. The master and
  ubuntu24-puppet8-Node keep their rules.

## 2026-11-16 — HQ item 7: deferrals reviewed and lifted by a named node kind; `uncovered` notes
- **Deferrals:** every deferral names `lifted_by: <node kind>`. The kind must exist in nodes.yml and have the needed
  capability: desktop/browser → desktop, rhel → rhel-subscription, second-node → second-node.
- **Reviewing a deferral:** the reviewer judges it with `phase3.py spot` (the reason and the cited lines read fresh)
  and `verdict` (a deferral record: deferral_valid + derived_from). Its state is `deferred` only after a PASS on the
  current file; otherwise `unreviewed` or `review-failed`.
- **`uncovered` notes:** any check set may list `uncovered: [{what, why, lifted_by}]`.
- **Applied to the two existing sets:**
  - user_kde_lock_screen is lifted by `kubuntu`;
  - user_base notes its ecryptfs branch with the ruled guard as uncovered, lifted by `kubuntu` (an ecryptfs fixture
    user once a desktop node exists, item 7a). Its check file changed, so its state is `stale` until its Phase 3 set
    is re-run when the Ubuntu node has internet again.
- **Phase 5 backlog item 4:** postfix compatibility_level (item 7c).

## 2026-11-16 — HQ NAT review I: tool and settings commits run the full suite
The pre-commit hook runs the full suite, not the fast subset, when the commit stages anything under
`.codex_state/tools/` (the tools and their tests) or `.claude/settings*.json`. A staged batch report still runs it
too; other commits keep the fast subset. Cause: the lab_vm.sh commit (516b455) landed while the full suite was red
(a stale rules digest), because only the fast subset gated it.

## 2026-11-16 — Lab NIC1 → VirtualBox NAT (lab-network-nat.md, HQ step review A–J)
- **What changed:** NIC1 of the master and the node is VirtualBox NAT with `natdnshostresolver1 on`, so the VMs'
  internet and DNS go through the laptop's current uplink and never the home LAN. Each VM's enp0s3 is 10.0.2.15
  (gateway 10.0.2.2); the master's DNS is the NAT proxy 10.0.2.3; the node keeps its static public resolvers
  (1.1.1.1, 8.8.8.8; HQ). Lab control is unchanged (host-only vboxnet0).
- **Node baseline P8NODE_BASELINE_GREEN_v4** (798dd0e5…): v3 + NIC1 NAT + package lists refreshed through NAT, one
  clean boot, no agent run (state token unchanged). The node went to NAT from a manual restore of v3, never through a
  bridged revert (HQ A); the snapshot take was Salatiel's (HQ H). revert_node.sh asserts after every restore: the
  default route is via 10.0.2.2 on the interface holding 10.0.2.15/24, and no address is on 192.168.77.0/24.
- **Facts (HQ B):** networking.hostname, fqdn and domain did not move with the uplink. Node: puppet8node /
  puppet8node.lan / lan (from a static `domain lan` line in the snapshot's /etc/resolv.conf). Master: puppet8master /
  puppet8master.example.com / example.com (its own-name /etc/hosts line). `networking.ip` is 10.0.2.15 on both, as
  expected.
- **Classes reading the VM's own address or server facts (step 0, HQ C):** none. `network_static`'s `$ipaddress` is a
  class parameter, not the fact; nothing uses `server_facts` or `serverip`.
- **firewall_addon_hosting's ruled fix (HQ C):** the master rule's destination is `$server_facts['servername']`,
  resolved on the agent by puppetlabs-firewall 8.3.0, instead of `serverip` (the master's primary address, 10.0.2.15
  on NAT, not the 192.168.56.10 the node uses). Proof and limit in upstream_defects.md.
- **New lab VMs (HQ G):** every `p8lab-*` VM gets NIC1 NAT with the host resolver, and NIC2 host-only vboxnet0.
- **Non-A DNS (HQ D):** MX and TXT queries resolve through the NAT proxy on the master.

## 2026-11-16 — HQ NAT review F: bytes received on the node's NIC1, per revert and per class
- **revert_node.sh** adds `nic1_rx_bytes` to REVERT_METRICS: the default-route interface's `rx_bytes` at the end of the
  revert, so the boot and the package refresh after a restore.
- **test_class.sh** adds `nic1_rx_bytes` to the harness event: the counter's change from just before agent run 1 to
  the end of the harness, so what the agent runs downloaded. A counter that went down (a reboot) gives null.
- **metrics.py close** folds both lists into the record, `nic1_rx_bytes: {reverts, harness}`. The batch report has a
  column "NIC1 rx MB reverts / harness"; records from before this change show –.
- **Purpose:** the data for HQ's package-cache decision before the 23rd. These are metrics only: an unreadable counter
  is null and never fails a revert or a run.

## 2026-11-16 — HQ NAT review G: a p8lab VM starts only on the lab network
- **The guard:** `lab_vm.sh start` refuses, and changes nothing, unless the VM has:
  - NIC1 VirtualBox NAT with the host resolver (`natdnshostresolver1 on`);
  - NIC2 host-only on vboxnet0.
- **The fix it names:** the refusal prints the `lab_vm.sh modify` command that sets the lab network.
- **Where the host-resolver flag is read:** `showvminfo` does not print it, so it comes from the VM's `.vbox` file:
  the current machine's adapter 0, never a snapshot's.
- **Real VMs:** all three VMs (p8lab-rhel9, set through lab_vm.sh modify; the master and the node, set by hand in the
  NAT plan) satisfy the check.

## 2026-11-16 — Node bring-up: p8lab-rhel9 (HQ 2026-11-16 items 4–5)
- **VM:** p8lab-rhel9 (cloned by Salatiel from RHEL9's clean snapshot, registered).
- **Lab network, via lab_vm.sh:** NIC1 NAT with the host resolver; NIC2 vboxnet0 static 192.168.56.21/24 (NetworkManager
  `p8-hostonly`, never-default); /etc/hosts master → 192.168.56.10; hostname p8lab-rhel9.
- **Key and sudo:** Salatiel's one command, over a temporary NAT port forward bound to 127.0.0.1:2221 that was removed
  before the snapshot; he accepted the host key by fingerprint.
- **Domain pinned (as for HQ NAT review B):** NAT's DHCP passes the laptop's current domain, so NIC1 ignores DHCP DNS,
  with DNS 10.0.2.3 set explicitly (still the NAT proxy, so it follows the uplink live) and search `lan`. Domain `lan`,
  fqdn p8lab-rhel9.lan, matching the Ubuntu node's domain.
- **Agent:** openvox-agent 8.24.2-1.el9 (the lab's version) from openvox8-release, service disabled. Puppet.conf as on
  puppet8node: server puppet8master.example.com, certname p8lab-rhel9, node_name cert.
- **Cert:** CSR public key compared on both ends before signing, signed on the master, bootstrap verified.
- **Master:** node file `nodes/p8lab-rhel9.pp` (include passwd_common plus the CODEX markers, as puppet8node's). No
  per-node Hiera is needed (the hierarchy has no node level).
- **Baseline P8LAB_RHEL9_BASELINE_v1** (472b026a…): offline via lab_vm.sh; no agent run before it.
- **Repositories (item 5):** an enabled repository DOES survive a snapshot revert. It is a content override kept on the
  subscription server: CodeReady Builder was enabled again right after restoring a baseline taken before it was
  enabled. revert_node.sh therefore clears the overrides after every RedHat restore and fails unless none remain
  (e5da727); the registration is asserted after every restore too.
- **Verified:** two real reverts SUCCESS (33.8 s each); `--revert-first --fixture guarded_exec` GREEN (NODE_FRESH yes);
  native RedHat compile OK; clean-node inventory taken (49,499 paths).
- **Activated:** nodes.yml rhel9 → active.

## 2026-11-16 — Batch 5 engine decisions (first batch on NIC1 NAT)
- **puppetserver vs the CLI compiler for module Ruby (openvpn_server, category 1):** compile-only and classify_path use
  `puppet catalog compile`, which puts module lib dirs on Ruby's load path. puppetserver's JRuby does not. A
  relationship on a `network_config` resource makes puppetserver load the type's Ruby, and its
  `require 'puppetx/filemapper'` fails. So a compile-only OK does not prove a module's Ruby loads on the server; the
  harness run does. Ruling requested (escalations/openvpn_server.md).
- **Dependency defaults that moved (mysql_server, category 1):** the Puppet 8 line of puppetlabs-mysql (14+) defaults
  Ubuntu ≥ 20.04 to MariaDB. A class relying on the module default for its service now manages the wrong service.
  Ruling requested (escalations/mysql_server.md); the upstream_defects entry is pending HQ.
- **Ruling-7 node fixtures beyond services:** hashman_base and hashman_web run on the Puppet master (the user
  database lives in its code tree). Fixtures `puppetserver_code_tree` and `hashman_master_standin` (adding the lab
  Hiera's example logo files) supply what an agent node lacks; their GREENs are mock-apply. Applying them to the lab
  master is ruled out: it would write the database into the master's live site manifests.
- **pregate hazard 4:** the plan's node_fixture counts as a path provider, and paths are compared as Puppet manages
  them (repeated slashes from Hiera interpolation collapsed). Cases: adb74d6, provided_paths `/etc/mysql`
  (mysql::server's package).
- **Master Hiera fixture for an included class:** `puppet_infrastructure::rsyslog_base::ssldir_override` binds the
  OpenVox ssldir where a class does a bare `include` of rsyslog_base (rsyslog_server). It is a stock path, the one
  named exception to "obviously fake" in master_fixtures.sh.
- **review_class.py reads class files as bytes:** binary files (hashman_web's PNGs) are compared exactly, and a
  binary change counts as a code change (ad12459). The crash produced no verdict. The re-verify ran without `--fresh`
  because the fix commit followed the migrate commit (the reviewer refused `--fresh` as designed).
- **firewall_addon_hosting re-migrated** with the amended ruled fix (destination `$server_facts['servername']`): a
  class_rulings line carries the exact change to the executor; upstream_defects entry applied (bd0529a).
- **Phase 3 authoring lessons** (all corrected with dated notes; failed runs kept):
  - output ordering (`systemctl show` and `dpkg-query` sort their output);
  - line counts;
  - stderr merged into a parsed probe;
  - `mutates` must declare every effect, including stock routing (the rsyslog_server Phase 3 review FAIL);
  - the validator forbids lab host names, `puppet` invocations and `>` in probes, so probes read the certname from
    the node and avoid literal redirects.

## 2026-11-16 — HQ batch-5 rulings (start rule, tail list, snapshot exercise, mysql, rhel9)
- **Start rule (ruling 3):** the next batch may start without HQ unless the batch had any of:
  - a Phase 1 reviewer FAIL;
  - a Phase 3 behaviour finding;
  - three or more Phase 3 authoring FAILs.

  A Phase 3 authoring FAIL that was corrected and re-reviewed PASS doesn't stop it alone, but the report lists every
  one. Skill BATCHES updated.
- **Tail list (ruling 6):** hashman_base and hashman_web are listed as lifted by a master-role node (not blocked; PASS
  mock-apply).
- **mysql_server (ruling 2):** a module-compatibility change (like the firewall-8 renames), not an upstream defect.
  Before dispatch, every puppetlabs-mysql default that differs between the MySQL and MariaDB flavours on Ubuntu 24.04
  is listed and the class sets each one it needs; this goes in class_rulings.txt and the header. Its Phase 3 must show
  a MySQL (not MariaDB) server running from the managed config.
- **extra_packages_el (ruling 5):** unblocked and routed to rhel9 (plan `node` column), the first class on the new
  node; its run is reported in detail.
- **openvpn_server (ruling 1):** stays blocked until Salatiel's production check; network_vpn waits with it.
- **Master snapshot (ruling 4):** taken with the node set, no later than 2026-11-17 evening. Before that,
  snapshot_master.sh's full path (take → restart → health check → record) is exercised against a disposable p8lab
  VM.
- **Batch reports (ruling 7):** add the projected download for re-verifying all done classes, from the per-class byte
  counts.

## 2026-11-17 — HQ batch-5 ruling 4: snapshot_master.sh `--lab-test`
`snapshot_master.sh <P8LABTEST_name> --lab-test <p8lab-vm> <ssh-alias>` runs the script's full path against a
disposable `p8lab-*` VM: busy check, description, ACPI shutdown, offline take, restart, health check, UUID from the
snapshot list, record.
- **Target:** never the master or ubuntu24-puppet8-Node; names `P8LABTEST_*` only.
- **Record:** `.codex_state/logs/lab_snapshot_tests.jsonl` (untracked).
- **Stand-in:** the VM runs a puppetserver stand-in, a systemd unit `puppetserver` serving
  `https://localhost:8140/status/v1/simple` = running. The health check's real command and parsing are exercised
  without a 2 GB puppetserver.
- **Why:** both real runs failed after the take (v4 at the health check, v5 at the UUID lookup).

## 2026-11-17 — linux_policies_user: first File/File_line expected run-2 events (batch 7; for HQ acceptance)
- Evidence run of the unmodified baseline define (fresh node, log .codex_state/logs/linux_policies_user.*.log, run-2
  report read on the node): run 2 changes `Exec[Execute linux policies for: p8testuser]` (no guard; ruled at checkpoint
  2) AND `File[<localdir>/linux-policies/TMP/p8testuser.sh.tmp]` plus both `File_line[...sh.tmp_0/_1]`, at debug log
  level. `tidy` skips a file the catalog manages, so the TMP file persists; each run File resets it to the header and
  file_line re-appends the policy lines. Baseline comment linux_policies_user.pp:35-37 states the intent ("the agent
  will report every time that this file changed because this file is generated dinamically").
- So the ruled session guard alone cannot make the define GREEN. Applied the 2026-11-10 mechanism (plan
  expected_run2_events + header justification, reviewer verifies): `File[*/linux-policies/TMP/*.sh.tmp];
  File_line[*/linux-policies/TMP/*.sh.tmp_*]`, the same basis as Exec[apt_update] and Notify (upstream design that
  reports a change every run). New resource kinds for the mechanism: listed in the batch-7 report for HQ acceptance.
- class_rulings.txt gains the exact form of checkpoint-2 ruling 2's guard (absolute paths; no path parameter needed).

## 2026-11-17 — mariadb_server prerequisites (batch 7)
- Lab Hiera fixture keys `db::organization`, `db::cname`, `db::email` (fake p8test values; master_fixtures.sh hiera):
  the class looks them up for its self-signed certificates' subject and the lab Hiera lacked them.
- class_rulings.txt carries the exact form of the ruled guard (upstream_defects.md mariadb_server): an absolute
  `/usr/bin/test`, since the exec has no `path` (the user_lock lesson: a bare command fails before it guards).
- Plan expected_run2_events `Notify[Produced configs: *]`: the baseline's debug notify at mariadb_server.pp:64 (874f854)
  reports on every run, the case HQ accepted on 2026-11-10 (batch-3 acceptance 2/4); phase5_backlog item 2 already
  lists it ("will need the same plan entry").

## 2026-11-17 — HQ batch-7 acceptance: batch 7 accepted (80 verified); rulings 1-8
1. **linux_policies_user:** the File/File_line expected run-2 events are accepted on the apt_update basis (baseline
   behaviour, stated in upstream's own comment). Conditions:
   - the plan names each resource exactly. For the p8testuser fixture these are
     `File[/opt/puppet-infrastructure/linux-policies/TMP/p8testuser.sh.tmp]` and `File_line[...sh.tmp_0]`,
     `File_line[...sh.tmp_1]`; header updated with `record_green.sh --fix`; the reviewer re-verifies;
   - phase5_backlog item 5: make the temporary script idempotent;
   - the check set's `uncovered` note (policy applied under a login session, lifted_by kubuntu) was already there.
2. **Stand-ins accepted as mock-apply:** letsencrypt_cert_standin and puppet_agent_standin.
   - puppet_agent_standin may replace only the unit's start command; the reviewer confirms it touches nothing else.
     reviewer.md now has the reviewer read the fixture of any mock-apply GREEN and check it against its header's scope,
     and node_base_domain_desktop is re-reviewed under that rule.
   - Tail list: an ACME test endpoint lifts the first, a harness mode that tolerates a running agent lifts the second.
3. **Reporting:** "verified" splits into verified and verified with stand-in (a verified class whose plan row has a
   node_fixture). status.py prints the split and a Stand-ins table (class, fixture, lifted by).
   - **Single source for "lifted by":** each node fixture's one `# Lifted by:` header line.
   - The pre-commit hook rejects a staged batch report whose `## Stand-ins` section misses a stand-in class.
4. **mariadb_server:** approved as a module-compatibility change, not a defect.
   - puppetlabs-mysql 17.3.0 has no parameter for the directory's mode: installdb.pp:16 hard-codes `$log_dir`, and
     :34-38 sets no mode.
   - So the change is a collector override on the exact title, setting the two attributes the module's resource lacks
     (mode 0755, require Package['mysql-server']). The compiled catalog must show the baseline's attributes.
   - Recorded in class_rulings.txt; the class is unblocked. The ruled certificate-exec guard still applies.
5. **openvpn_server:** resolved at step (b) with no master change (escalations/openvpn_server.md, "HQ ruling 5").
   - Production's closure is network_dhcp on the primary interface, never class network (plan corrected, 30c1ea7).
   - The filemapper load came from a relationship target missing from the lab catalog (`Catalog#resource` builds a
     `Puppet::Resource`, and so loads the type, only when its direct lookup misses).
   - Two class-level puppet-openvpn/systemd defects remain for HQ: `Service['openvpn']` at :208, and option A's notify
     on `openvpn::server`, which is a dependency cycle.
   - This corrects the 2026-10-27 escalation's item 3, a compile-only artefact (no `service_provider` fact).
6. **openvpn_domain:** nodes.yml gains the planned kind `dc` (p8lab-dc, Samba AD DC, 192.168.56.25, capability
   `ad-dc`), brought up after kubuntu, gnome and ubuntu2. nginx_proxy_smtp_auth_ppa stays blocked until Salatiel
   decides.
7. **No package cache:** 1.3 GB per full re-verification is acceptable. The projection stays in every batch report.
8. **Order:**
   - bring up kubuntu, gnome and ubuntu2 with Salatiel present;
   - then the master snapshot;
   - then batch 8 with every reachable class.
   The mysql_db and hashman stand-in rulings follow once HQ has read the batch-6 report.

## 2026-11-17 — Engine decisions while applying the HQ batch-7 rulings
- **Fixture scope is a verdict field, not an instruction:** node_base_domain_desktop's first re-review passed with no
  word on puppet_agent_standin. review_class.py now lists a mock-apply fixture's resources, and `verdict` refuses
  without `--fixture-scope`, which is persisted (2dc81c3). The confirmed re-review: 20261117T071317Z.
- **record_green.sh keeps ruled-defect markers:** a `--fix` without `--defect` had rewritten linux_policies_user's
  marker away (f1d4625; restored by the next record). tracker-set now refuses unless `--defect` repeats it (b5df9e0).
- **Header claims skip path segments:** `/opt/puppet-infrastructure/` in exact expected run-2 titles read as an
  unversioned `puppet-infrastructure` dependency claim (aff6ba3).
- **Lab runs block sleep:** KDE's idle suspend paused the VMs during a harness run 2, which hung 557 s and failed.
  test_class.sh and `phase3.py run` hold a logind sleep/idle inhibitor (c36039a); a lid close still suspends.

## 2026-11-17 — HQ rulings after the bring-up (rulings 1-7, second set)
1. **openvpn_server:** option A extended; the module owns the unit.
   - Drop the class's service, drop the define's own notify (:186, a cycle), and retarget :208 to the module's unit.
   - upstream_defects.md is rewritten; class_rulings.txt gains a superseding line; blocked.txt entry removed.
   - Required evidence: a server-config change restarts the unit exactly once, an up-script change restarts it, and
     run 2 is clean. Phase 3 uses ubuntu2 as the client: connect, pool address, server side reachable, wrong password
     rejected. network_vpn follows.
2. **Hazard 14:** a per-class "standalone by production evidence" entry (class, module, evidence reference), nothing
   broader. Built in pregate (rules/hazard14_standalone.txt).
3. **Documentation list:** a production cutover section. VPN gateways: read `service_provider` and the running
   OpenVPN unit first.
4. **mysql_db:** the real compile confirms the baseline ties mysql_db to mysql_server (`require =>
   Class['puppet_infrastructure::mysql_server']`, mysql_db.pp:26). With mariadb_server alone: "Could not find resource
   'Class[Puppet_infrastructure::Mysql_server]'"; with the plan expansion: `Duplicate declaration: Class[Mysql::Server]`.
   - The mariadb pairing is dropped from ruling 1, and mysql_db is MySQL-only by baseline design (class_rulings.txt).
   - mysql_server owns the client: `class { '::mysql::client': package_name => 'mysql-client' }`, a re-migration.
     mariadb_server is unchanged (it already declares mysql::client with its MariaDB library).
   - Standing composite: mysql_server + mysql_db only.
5. **Master-role placeholder** (nodes.yml `puppetserver`) accepted; not built. HQ decides after batch 8 and the DC,
   before the 23rd.
6. **user_desktop_sudoer** may run on gnome now; KDE-specific classes and checks wait for kubuntu.
7. **Order:**
   - kubuntu, once Salatiel has its account;
   - then the master snapshot;
   - then batch 8;
   - then p8lab-dc;
   - then the RedHat branches on rhel9.
   If kubuntu is not up when the rest is ready, the snapshot and batch 8 go ahead without it.
- **Observed (lab):** the laptop's idle suspend between runs paused every VM; 09:20-11:57, while Salatiel was away.
  - The master's clock came back 2 h 26 min behind, with timesyncd still "synchronized". A restart of
    systemd-timesyncd stepped it.
  - Lab runs already block sleep (c36039a). A whole batch now also holds one inhibitor, released at batch end. The
    master's clock offset is checked before the snapshot and before each batch.

## 2026-11-17 — Batch 8 engine decisions (report: escalations/batch-2026-11-17-8.md)
- **Re-migration of a done class:** orientation reads hazard-8 drift from before the first `P8: migrate` commit, and
  states that the earlier migration's differences are expected (d93c02d; mysql_server's ruled client change).
- **Real NICs are device-backed:** the reviewer's fixture check ignores veths, bridges and taps, whatever state the node
  is in (4a4dd82; openvpn_server's false-positive FAIL).
- **Stand-in primary interface `p8test_dhcp_primary`** (mock-apply; HQ acceptance requested): a veth whose peer, in a
  network namespace, runs dnsmasq serving 203.0.113.50 with no router and no DNS. Classes that take over the primary
  interface (openvpn_server, network_vpn) manage it as production manages the real one.
- **Phase 3 peer node:** `peer: {kind, why, files}` and `host: peer` (f184406, 9533f8e).
  - The peer is reverted with the node, receives node files under /run/p8test-from-node, and is powered off after the
    run.
  - Its probes may name only the class node's host-only address.
  - `on:` is not used because YAML 1.1 reads a bare `on` key as true; boolean keys are refused.
- **Per-target base fixtures:** params/for/<target>/<base>.json is preferred when the harness applies that base for that
  target (c8b4965, b1159ae). The reviewer's fixture check uses the same precedence.
- **pregate:**
  - strings and comments are scanned in one pass (d588d7d);
  - declared classes and defines are walked (05552e4);
  - hazard-14 "standalone" entries per class (2d731bc).
- **Lab Hiera:** openvpn_server's local/local_interface for network_vpn (the stand-in interface). The batch-7 `db::`
  keys were removed: common.yaml defines them first, so they never took effect. This corrects the 2026-11-17
  "mariadb_server prerequisites" entry.
- **network_vpn's params fixture** uses RFC 5737 198.51.100.0/24 for the VPN network, so peer probes name no 192.168
  address (the probe host rule is unchanged).
- **Batch-long sleep inhibitor:** the harness and phase3 runs already held one. Batch 8 also held one for its whole
  length, after the 09:20–11:57 suspend left the master's clock 2 h 26 min behind.

## 2026-11-17 — HQ batch-8 ruling 4: lab clocks
- **Why the master did not correct itself:**
  - It has no VirtualBox guest time service. The kernel's vboxguest module is loaded, but VBoxService is not installed.
  - systemd-timesyncd was its only clock discipline. Its poll interval had backed off to the 34 min 8 s maximum.
  - A laptop suspend pauses the VM, and the guest's clock and its timers pause with it. After the 09:20–11:57 suspend the
    master's next poll was still up to 34 min of guest time away. I restarted timesyncd 7 min after the resume.
- **Reproduced on p8lab-ubuntu2.** I paused it for 300 s with a new `lab_vm.sh pause <p8lab-vm> <seconds>`, the same
  thing a suspend does to a VM. Its clock came back exactly 300.0 s behind the laptop's, which is the master's failure
  mode in small.
- **Fix:** master_fixtures.sh has a `clock` section, a timesyncd drop-in `PollIntervalMinSec=32` / `PollIntervalMaxSec=64`
  (idempotent; it restarts timesyncd only on change).
  - On p8lab-ubuntu2 with the same drop-in: after the 300 s pause the clock stepped back to +0.2 s within 65 s.
  - Applied to the master: CHANGED, then OK on the second run. Offset +0.08 s. NTP traffic stays negligible, one query a
    minute.
  - The p8lab nodes and puppet8node boot from offline snapshots for every run, so they start with the host's time.
    Their check is below.
- **The lab refuses skewed clocks:** clock_check.py reads `date -u +%s.%N` over ssh and compares it with the laptop
  clock's midpoint around the call. Half the round trip counts in the host's favour. The limit is 5 s
  (P8_CLOCK_MAX_SKEW).
  - `lab_lock.sh take` refuses while the master is off, so no harness, revert or phase3 run starts.
  - revert_node.sh fails when the restored node is off.
  - test_class.sh refuses to run the agent on an off node; this covers a run without --revert-first.
  - A clock that cannot be read is refused too.
- **Tests:** 13 (clock_check, lock, revert, harness, the master fixture, lab_vm pause). The fake lab answers the clock
  probe with the current time and leaves it out of the call log by default.

## 2026-11-17 — HQ batch-8 ruling 9: Incus on the laptop; first contact over the host-only lease
- **Fact:** Incus runs on the laptop (`incusd`, active, managed by the laptop's own Puppet) and holds 127.0.0.1:2222.
  The lab must not assume that any localhost port is free.
- **What happened:** kubuntu's bring-up used a NAT port forward 127.0.0.1:2222 → 22 (`p8tmpssh`). The forward never
  bound, because Incus already had the port, so every attempt reached Incus. As a result:
  - the "Permission denied" was Incus's sshd, not kubuntu's;
  - the fingerprint I quoted for kubuntu (SHA256:lqe0zo6S…) was Incus's.
  gnome's forward (2223) did bind, so its key, pinned at bring-up, is gnome's own (every later connection to its
  host-only address .23 verified against it).
- **Rule:**
  - A new VM is first reached at the host-only address that vboxnet0's DHCP server leased to that VM's own NIC2 MAC.
  - No fingerprint obtained through a forwarded port is ever quoted.
  - No NAT port forward is added to a lab VM.
- **Tools:**
  - `first_contact.py <p8lab-vm> [--alias] [--user] [--pin]`:
    - reads NIC2's MAC from VBoxManage and finds its acked lease in the vboxnet0 lease file;
    - keyscans that address, prints the fingerprints for comparison on the VM's console, and prints Salatiel's two
      commands (key install, sudo) for that address;
    - reports any forward with the command to remove it;
    - `--pin` writes the keys under the alias after a backup.
  - `lab_vm.sh modify` refuses `--natpfN <rule>`; `--natpfN delete` stays allowed.
- **kubuntu:**
  - First contact went over the host-only address (lease 192.168.56.102). Its keyscan matched HQ's console fingerprint
    SHA256:bYpyVI9T….
  - The wrong known_hosts entry was replaced, and the p8tmpssh forward was removed while the VM was powered off.
  - The bring-up then completed as P8LAB_KUBUNTU_BASELINE_v1 (a9f5707).
- **Tests:** 13, for first_contact and the forward refusal.

## 2026-11-17 — HQ batch-8 acceptance: rulings 2 and 3
- **Start rule, amended (ruling 2):**
  - A reviewer FAIL that an engine bug caused in the safe direction (a false FAIL) does not stop the next batch when the
    bug is fixed with a test and the re-review PASSes. The batch report lists it.
  - batch 8's openvpn_server FAIL is such a case (4a4dd82, re-review PASS).
  - Any discovered false PASS stops everything and goes to HQ.
- **Accepted (ruling 3):**
  - **The stand-in primary interface p8test_dhcp_primary.** The label stays stand-in. Its `Lifted by` line and the tail
    list now name a dedicated real NIC the class may take over (openvpn_server, network_vpn).
  - **The second-node mode for behaviour checks**, with both nodes fresh and both recorded in the verdict.
    - `phase3.py run` records `nodes.{node,peer}`: kind, baseline snapshot, the boot ID read right after its revert,
      the boot ID read at the end of the run, and `fresh`. The boot must be unchanged, and the class node also needs
      the harness's NODE_FRESH.
    - `verdict` adds `nodes_fresh` (every node of the reviewer's run fresh; for a set with a peer, both node and peer)
      and copies `nodes` into the verdict file.
    - Verdicts written before this keep their PASS. The next re-run of openvpn_server's and network_vpn's sets records
      both nodes.
  - **Per-target settings for a base class** (params/for/<target>/<base>.json).

## 2026-11-17 — HQ batch-8 ruling 1: nginx_base, a module-compatibility change
- **The ruling:** the module does the single include of /etc/nginx/modules-enabled, and nginx_base's own include is
  dropped. No production read is needed.
- **The change** (class_rulings.txt): in `$default_configs`, `nginx_cfg_prepend => {'include' =>
  '/etc/nginx/modules-enabled/*'}` becomes `include_modules_enabled => true`.
  - It is explicit, so RedHat keeps the include the baseline had. The module's default is true on Debian only.
  - The rhel9 pass checks the RedHat path.
- **Evidence against the baseline** (the 3268e9a check set, phase3 run 1, 20261117T205451Z, before the re-migration):
  four read-only checks pass. With libnginx-mod-stream installed the result is: 2 includes,
  `module "ngx_stream_module" is already loaded`, nginx -t failed, the service failed.
- **The same set must pass after the change.**
- **Then:**
  1. Re-run the harness, the reviewer and the behaviour checks for every done class whose closure includes nginx_base:
     hashman_web, nginx_frontend, nginx_frontend_domain, nginx_static, nginx_static_domain (code), and ssl_nginx and
     ssl_nginx_domain (plan required_base).
  2. Migrate nginx_frontend_mail.

## 2026-11-17 — Phase 3 desktop sessions on kubuntu (HQ batch-8 ruling 5: the KDE checks)
- **Experiment on p8lab-kubuntu** (a clean revert, a throwaway account). An SDDM autologin drop-in plus a restart of
  sddm brings up a real Plasma X11 session on seat0 in about 25 s:
  - startplasma-x11, kwin_x11, ksmserver and plasmashell run;
  - `who` lists the user on `:0`;
  - `/run/user/<uid>/bus` answers `org.freedesktop.ScreenSaver.GetActive`, and `qdbus org.kde.screensaver /ScreenSaver
    configure` returns 0.

  The headless VM needs nothing more. 1.8 GB stays free.
- **Why a runner step:** the KDE behaviours wait for "an agent run while the user is logged in":
  - user_kde_lock_screen's exec, guarded by `who` in configure_lock_screen.sh;
  - linux_policies_user's exec;
  - linux_policies_common's autostart, which runs at a login.

  The harness applies before any login, and probes may not run Puppet. So the login is a runner step, not a probe.
- **Built:** a `session: {user, desktop: plasma, why}` block in phase3.py.
  - The class's node must have the `kde` capability, and the user must be a p8test* fixture account.
  - After the harness apply, the runner logs the user in (SDDM autologin drop-in, sddm restarted). The session is up
    when `who` lists the user and plasmashell runs, within 120 s; otherwise the run is ENVIRONMENT_FAILED.
  - Then the runner makes two agent runs, as the harness does. Run 1 may apply what needs the session. Run 2 must pass
    the harness's run-2 gate (exit 0 and no events, or only the plan's expected_run2_events); otherwise APPLY_FAILED.
  - Both runs are recorded under `session` in the result, and then the APPLIED phase runs.
- **Tests:** 5. The fake lab now also logs what a tool sends on stdin, so the test can check the order: clean phase,
  apply, login, two runs, APPLIED.
- **For HQ acceptance:** like the peer mode, this is a new capability of the behaviour runner.

## 2026-11-17 — First contact with a clone of a lab node (p8lab-dc); the node can be powered off alone
- **The problem:** p8lab-dc is cloned from puppet8node's baseline, as ubuntu2 was. A clone of the node boots with the
  node's static host-only address (.20) and the node's host keys. It takes no DHCP lease, so first_contact.py's lease
  path cannot find it. ubuntu2's bring-up used a NAT port forward instead, which ruling 9 now forbids.
- **`revert_node.sh --power-off`** powers the node off and stops there: no restore and no start. The next revert brings
  the node back. Lab lock and clock check as for a revert. 2 tests.
- **`first_contact.py <vm> --static <address>`** is the forward-free first contact for such a clone. It refuses unless:
  - nodes.yml gives <address> to a node whose VM is powered off, so nothing else can answer there;
  - the VM answers there with that node's already-pinned host key (StrictHostKeyChecking, HostKeyAlias);
  - an interface of the answering host holds the clone's own NIC2 MAC, read over that connection.

  It keyscans nothing and quotes no fingerprint. The re-keying that follows reads the new key over the verified
  session and matches it with a keyscan at the new address, as for kubuntu. 4 tests.

## 2026-11-18 — A reviewer verdict per node (HQ batch-8 ruling 6: the RedHat branches on rhel9)
- **Which classes:** 16 done classes have OS-specific branches (RedHat/os family/os name). They are caching_nameserver,
  filesystem_base, filesystem_sec, hello_world_flask_common, nginx_base, nginx_frontend, nginx_frontend_domain,
  nginx_static_domain, node_base, packages_base, postfix_smtp_node, rsyslog_base, ssh_secure, ssl_base, sysmon_base
  and user_sudoer. Their Phase 1 verdicts ran on the Ubuntu node only.
- **Built:** `review_class.py check|verdict <class> --node <kind>`, and the reviewer's spawn form
  `<class> --node <kind>`. The spawn-message rule gains that form.
  - It refuses a node that is not active, and a class the plan pins to another node.
  - It exports P8_NODE, which nodes.select already honours after the plan column, so the harness (revert-first),
    the per-node params and the node identities all follow it.
  - The draft records the node. A verdict must use a draft made with the same `--node`, and a plain verdict never
    takes a per-node draft.
  - The verdict goes to `reviews/<class>/nodes/<kind>/<UTC>.json` and records the node. gen_migration_order and
    status read `reviews/<class>/*.json` only, so a per-node verdict never stands in for the class's Phase 1
    verdict. It writes no metrics event, because it is not a Phase 1 attempt.
- **What follows from a result:**
  - A RedHat-branch FAIL is reported as a finding on that node (an escalation), not a re-migration, unless the
    reviewer finds the migrated code at fault.
  - A class that needs RedHat-specific params gets params/rhel9/<class>.json.
- **Tests:** 5.

## 2026-11-18 — rhel9 pass, first triage: two harness/fixture fixes
- **The triage:** the 16 done classes with OS-specific branches, each run through the revert-first harness on
  p8lab-rhel9 by the advisor, before any per-node review. 8 GREEN, 8 RED.
- **Harness: a Debian-only required_external is not declared on a RedHat target.**
  - nginx_base's plan `required_external apt` exists for its Ubuntu-only `Exec['apt_update']`. The harness declared
    it on rhel9, where puppetlabs-apt fails the compile ("only works on Debian"). That took down nginx_base and the
    three classes whose required_base is nginx_base.
  - test_class.sh now skips externals listed in DEBIAN_ONLY_EXTERNALS (apt) when the target OS family is RedHat:
    the node's family, or the compile-only facts variant. 2 tests.
- **Lab Hiera:** postfix_smtp_node looks up `<hostname>::postfix_smtp_node::relayuser/relaypass`. master_fixtures.sh
  adds the p8lab-rhel9 pair, obviously fake like puppet8node's. Applied: CHANGED, then OK.
- **Separately, for HQ** (escalations/redhat_branches.md, at the end of the pass):
  - packages_base/node_base `Exec[dnf-makecache]` runs on every agent run by design. It is the RedHat counterpart of
    the expected `Exec[apt_update]` and needs a plan entry.
  - sysmon_base: on a fresh RHEL 9 node, packages_base's nagios-plugins-all creates /usr/lib64/nagios/ as a
    directory, and filesystem_lib64's link to /usr/lib/nagios then fails.
  - hello_world_flask_common: python3-gunicorn and python3-flask come from EPEL, which the class never declares.

## 2026-11-18 — HQ rulings on round 9 (accepted: 89 done, 77 verified, 12 with stand-in)
- **A1 nginx_frontend_mail:** approved, `stream_access_log => 'off'` in nginx_base's default configs, a
  module-compatibility change (class_rulings.txt). Evidence required: for each done class that includes nginx_base, the
  rendered nginx.conf is byte-identical before and after; re-review only nginx_base and any class whose rendering changed.
  Built for it: `test_class.sh --compile-only --file-digest <path>` (38c8d75). Result (escalations/nginx_base.md, "Ruling
  A1 evidence"): identical for all eight, on Debian and RedHat facts; only nginx_frontend_mail's changes (stream block).
- **A2 RedHat:** no class changes. Production composes these classes under node_base. The plan's required_base becomes
  node-kind-aware: sysmon_base without filesystem_lib64 on RedHat; hello_world_flask_common with extra_packages_el on
  RedHat. If a class's own code forced the dependency regardless of OS, stop and show HQ the line. Checked: neither does
  (sysmon_base's /usr/lib64/nagios/plugins files require only Class[packages_base]; hello_world_flask_common declares
  its two packages and nothing that names EPEL).
- **A3 accepted:** the desktop-session checks, per-node reviewer verdicts (spawn form `<class> --node <kind>`),
  forward-free first contact, and the three stand-ins (p8test_vpn_ca, p8test_desktop_home, p8test_domain_dns).
- **B. New standing policy (Salatiel).** Improving templates, files and scripts so a class achieves its purpose on the
  target OS releases is allowed and expected. Each such change:
  - is driven by a behaviour check that fails before and passes after;
  - is minimal;
  - is recorded in the local-changes list (`rules/local_changes.md`, new) with its evidence;
  - is reviewer-verified.

  No per-item ruling is needed. Escalate when a fix changes a class interface, removes functionality, or has more than
  one reasonable design. Syntax-only stays the default where no check demands a change. This re-derives the Phase 1
  "any behaviour change escalates" bar (CLAUDE.md "Phase scoping") for purpose fixes only. Re-triage the Phase 5
  backlog and every known finding into "stops the class achieving its purpose" (now) or "normalisation" (Phase 5).
- **C. Phase 1 exit: behaviour approved for every active class.**
  1. Every class has a check set that tests its purpose, passing and reviewer-reproduced. The reviewer also judges
     purpose coverage; the existing sets are re-judged.
  2. Stand-ins and `uncovered` notes are lifted where the lab can lift them. The master-role node is built now (no
     longer deferred to December), and Hashman is verified end to end:
     - the page loads through nginx;
     - a fixture user changes a password in a headless browser run from a lab node;
     - the user record is written;
     - another node accepts the new password after its agent run.
  3. A behaviour approval report, one row per class: purpose, what the checks prove, what they do not, node kinds,
     stand-ins. Phase 1 is finished when Salatiel approves it.
- **D. Order:**
  1. nginx_frontend_mail and the RedHat fixes;
  2. the master-role node and Hashman;
  3. the backfill and purpose fixes, in batches of 10 under the start rule;
  4. the approval report;
  5. the test-suite design note (F);
  6. the rename (E).

  Phase 1's target release is Ubuntu 24.04. A 26.04 pass (server and desktop kinds) comes near the end, on HQ's word;
  only the read-only OpenVox support check is done now.
- **E. Phase 2 rename:** target `infra_populi`, option A (at the cutover).
  - Scope (Salatiel, non-negotiable): every live reference in every variant (underscore, hyphen, capitalised, prose)
    becomes the matching infra_populi variant. That covers the namespace, paths including /opt/puppet-infrastructure,
    file and directory names, unit and instance names, rendered text, the engine and the docs. This supersedes the
    draft's out-of-scope note on /opt/puppet-infrastructure.
  - Left as written: references to the old repository as a source (baseline refs), and append-only history.
  - Production moves to a new master, with nodes recreated or re-pointed. The plan adds an inventory of node-visible
    names and, for each, what a re-pointed node is left with; that becomes a cutover runbook section.
  - Consumer conversion scripts (puppet-nodes, meaningful_puppet, Hashman's database, Hiera keys) are prepared and tested
    on synthetic fixtures, applied at cutover, with a check that fails on any leftover old name.
  - Tag `phase1-complete` first. The script and rename_check cover the whole tree and every variant. Full
    re-verification on every node kind with every check set. The baseline's version number is kept; the first
    infra_populi version is Salatiel's call.
  - Production reads are Salatiel's, before the cutover.
- **F. Behaviour test suite** (a design note, then stop for HQ review). Requirements:
  - a conventional top-level test location in the module, not under .codex_state;
  - per-class checks, fixtures and the runner, with a short "test one class" guide;
  - the runner works without the advisor or Codex, against any disposable test node;
  - checks state the purpose they test;
  - no lab-specific names or secrets;
  - JUnit output;
  - the engine consumes the same suite.

## 2026-11-18 — The master-role node p8lab-puppetserver is up (HQ ruling C2)
- **The VM:**
  - cloned from ubuntu24-puppet8-Node at P8NODE_BASELINE_GREEN_v4 (`lab_vm.sh clone`), with 4096 MB for the JVM;
  - first contact forward-free with `first_contact.py --static 192.168.56.20`, puppet8node powered off: the node's
    pinned key and the clone's own NIC2 MAC both checked;
  - re-identified in that one verified session: new SSH host keys (printed over it, pinned under the alias, then
    matched by a keyscan at the new address), hostname, machine-id, certname, enp0s8 192.168.56.26, agent ssl state
    removed;
  - backups ~/.ssh/known_hosts.pre-p8lab-puppetserver and ~/.ssh/config.pre-p8lab-puppetserver.
- **Two roles:**
  - **An agent of puppet8master,** so the harness applies to it. Cert p8lab-puppetserver: the request's public-key
    hash was compared on both machines before signing. The agent service is disabled, as on every lab node.
  - **Its own Puppet server:** openvox-server 8.11.0, the lab master's version. Its `[server]` section has its own
    ssldir (`/etc/puppetlabs/puppet/ssl-server`) and its own CA (`/etc/puppetlabs/puppetserver/ca`, "Puppet CA:
    p8lab-puppetserver"). So the agent identity in the default ssldir, CA puppet8master, is untouched; both verified.
    Heap 768m; enabled, and back up by itself after a revert (status running).
- **Its production environment** holds only puppetlabs-stdlib 9.7.0, copied from puppet8master's: the user define's
  only module dependency (fqdn_rand_string). The module under test arrives per run (next entry).
  `autosign.conf` names one client, p8test-hashman-client, the identity a peer uses to fetch the users the master-role
  server defines.
- **Baseline:** P8LAB_PUPPETSERVER_BASELINE_v1 (8962f4ba). nodes.yml marks the kind active.
  `revert_node.sh --node puppetserver` restores it.
- **Tests:** no real kind is planned any more, so the tests of the planned-node rules use a synthetic planned kind
  (conftest `with_planned_kind`/`planned_inventory`) instead of the real inventory.

## 2026-11-18 — Hashman end to end: the harness deploys to a master-role node; the runner's peer agent run (HQ ruling C2)
- **Harness (test_class.sh `deploy_repo_to_node_server`):** when the target node has the `puppet-server` capability,
  the harness also installs the module under test in that node's own code tree, after the revert and right after the
  master's copy: the same tree, staged and moved into place as root, as for the master. A production master serves
  the module the same way. The node's environment otherwise holds only stdlib (its baseline). 2 tests (a puppet-server
  node gets the copy; an ordinary node never does).
- **Runner (phase3.py `peer_agent`):** a set whose class node is a Puppet server may declare
  `peer_agent: {after, certname, why}`.
  - Right after the named mutating check (action, then effect), the runner makes one agent run on the peer against the
    class's node, as `certname`.
  - `certname` must be a p8test* identity, and the master-role baseline's autosign.conf names exactly one,
    p8test-hashman-client.
  - The run uses its own confdir /etc/p8test-agent/<certname> (own ssldir, vardir, rundir, logdir), so the peer's
    identity toward the lab master is untouched.
  - The peer resolves the server through one hosts line naming the class node's host-only address, the only other
    host a peer may name.
  - The exit code, the changed resources and the output tail go to the result under `peer_agent`; the checks after
    it judge the result.
  - It is a runner step like the session's agent runs. Probes keep the Puppet ban.
  - Validation refuses: a node without puppet-server, a set without a peer, a non-p8test identity, and an anchor that
    is not a mutating check.
  - 3 tests.
- **For HQ acceptance:** a new capability of the behaviour runner, like the peer and session modes. It lets C2's last
  step ("another node accepts the new password after its agent run") be a check.

## 2026-11-18 — Hashman on the master-role node: a local MTA, ubuntu2 v2 with a browser, fresh handover files (C2)
- **The plan:** hashman_base and hashman_web are tested on node puppetserver.
  - hashman_web is GREEN there: revert-first, 98 events, run 2 only the expected Notify.
  - The master gained the node file manifests/nodes/p8lab-puppetserver.pp (the lab nodes' skeleton).
- **hashman_base needs a local MTA. Its code requires it; hashman_base declares none.**
  - libhashman/mailutils.py sends every notification through `smtplib.SMTP('127.0.0.1')`, including the team
    notice after useradd, even with SILENT.
  - Without an MTA, useradd wrote the user and then died with ConnectionRefusedError, leaving its lock directory
    /tmp/pp_auth.lock behind. Every later command refused ("could not acquire a lock"), and so would the web page.
  - The required_base of hashman_base gains postfix_smtp_node, the module's class for sending mail from a node (4
    direct production declarations). With it, useradd, unlock and printinfo all succeed. The master_fixtures hiera
    section adds the obviously fake relay keys for p8lab-puppetserver (13 values).
  - **For Salatiel:** whether production's master is one of postfix_smtp_node's direct declarations is a production
    read.
  - The stale lock after a mail failure is a robustness defect of the baseline. It does not stop the purpose while an
    MTA runs, so it goes to the Phase 5 triage.
- **ubuntu2 baseline v2 (P8LAB_UBUNTU2_BASELINE_v2):** v1 plus test tooling only, installed once instead of
  downloaded on every run. nodes.yml points at v2; v1 stays.
  - pamtester and python3-venv;
  - /opt/p8test-browser, a venv with playwright 1.64.1 (2026-10-22) and Chromium headless shell 156.0.8078.4 with its
    system dependencies.
- **Runner:** peer.files are read again before each mutating peer check, so a file a node action wrote just before
  reaches the peer. Hashman's admin step on the node produces the initial password the peer's browser needs. 1 test.
- **For the 26.04 pass:** hashman imports Python's `crypt` (DeprecationWarning on 24.04's 3.12; the module is gone in
  3.13). On 26.04 it stops the class's purpose.

## 2026-11-18 — Purpose coverage: check sets state the class's purpose; the reviewer judges it (HQ ruling C1)
- **The set:**
  - A top-level `purpose:` is required: one or two sentences on what the class is FOR, from its own header and code.
  - It is ≥ 40 characters and validated.
  - With each check's `what`, it is how "checks state the purpose they test" (also requirement F).
- **The verdict:** `phase3.py verdict ... --purpose covered|gap --purpose-evidence TEXT` is required.
  - `gap` fails the review (checks.purpose = fail), and the evidence is persisted.
  - The reviewer's instructions (.claude/agents/reviewer.md, `--phase3` step 2b) define it:
    - `covered` when every part of the purpose the lab can exercise is tested, and every part it cannot is listed
      under `uncovered` with the node kind that would lift it;
    - `gap` when a part the lab CAN exercise is untested, or the stated purpose misreads the class.
  - The same applies to deferrals.
- **The state:** a new value `unjudged`, for a set without a stated purpose, or one whose review predates the purpose
  judgement. Its earlier PASS stays as history but is not behaviour approval (C3).
- **Where things stand:** status shows 41 none, 3 stale (the pilot sets, which gained their purpose here), 46
  unjudged, of 90 done. The backfill re-judges them all in batches of 10 under the start rule (D3).
- **Tests:** 3 new; the pinned verdict shape gains `purpose`.

## 2026-11-18 — Runner: `node_agent`, an agent run on the class's node after a drift-making check (backfill)
- **Why:** many classes exist to correct drift: purge firewall rules they do not manage, restore a file's content or
  mode. A behaviour check can show that only if the class runs again after the drift. Probes keep the Puppet ban.
- **What:** `node_agent: {after: <mutating check id>, why}`. Right after the named mutating check (its action makes the
  drift), the runner makes one agent run on the class's node, as the harness and the session do. The exit code and
  changed resources go under `node_agent`; the checks after it judge the correction. 2 tests.
- **For HQ acceptance** with the other runner capabilities of this round (peer_agent, refreshed peer files).

## 2026-11-18 — HQ rulings on batch 10 (accepted: 90 done; Hashman verified end to end; 16/16 RedHat branches)
1. **Start rule for the backfill** (replaces the limit of three):
   - A check-set FAIL that is corrected and re-reviewed PASS does not stop the run.
   - A behaviour finding or a Phase 1 FAIL does stop it.
   - A set that cannot reach PASS after two correction rounds is escalated, and the run continues.
   - Each batch report gives the first-draft FAIL count. Batch 10's: 5 of 10 sets failed their first review
     (firewall_secure, rsyslog_base, dns_client, filesystem_apt and filesystem_yum).
2. **Writing check sets:** first list the class's purpose as observable outcomes, taken from the baseline's code and
   comments. Every outcome maps to at least one probe, in a table inside the set; an outcome with no probe is
   declared `uncovered` with its reason. The reviewer judges against that table.
   - Built: phase3.py `outcomes:`, where each row is `{outcome, from, checks: [ids]}` or `{..., uncovered: {why,
     lifted_by}}`.
   - The validator refuses a missing or ill-formed table. A set without one is `unjudged` ("no outcomes table yet").
   - Each run records every outcome with its checks and whether they all passed, for the approval report.
   - reviewer.md step 2b judges against the table. 3 tests.
   - The ten batch-10 sets and the three pilots predate the table; they gain it, and a re-review, in the backfill.
3. **Numbers:** any time or number in a set, a record or a report is measured or absent, never estimated. Authoring
   minutes come from `date` at the start and at validation (or from file times, said so), never from memory.
4. **Policy B also covers purpose fixes in manifests,** under the same conditions.
   - Built: tracker marker `; local change: <short>`, set by `record_green.sh --local-change` and refused without the
     class's row in rules/local_changes.md.
   - The reviewer's check output prints the row (LOCAL CHANGE, POLICY B), and DIFF A may contain exactly that change.
   - Tests: tracker grammar, the row reader, the marker writer.
5. **rsyslog_base (#14) approved:** the service subscribes to the three TLS files, and the check shows that a changed
   file restarts rsyslog once. The same applies to rsyslog_client and rsyslog_server if they share the pattern.
6. **hashman_web (#8):** the backend binds to 127.0.0.1, with no firewall change. If the baseline's nginx proxies to
   anything other than the local machine, stop and report instead. Checks: port 8080 refused from the peer, the page
   works through nginx, and the end-to-end run still passes. Recorded as a local change.
7. **Accepted:** all the capabilities listed in the batch 10 report.
8. **Postfix on the master:** answered from the fleet data, as a count of node statements that declare both
   hashman_web and postfix_smtp_node. If zero, the documentation list says that Hashman needs a mail service
   nothing declares.
9. **Logo files:** a placeholder logo is a test asset, not a stand-in, and company logos stay out of the repo. The
   documentation list notes that a site supplies its own.
   - Built: rules/test_asset_fixtures.txt. A node fixture listed there needs no mock-apply marker (records.py), and
     the reviewer judges it as a test asset.
10. **Lift** the mount_shares_desktop and user_lock stand-ins as queued. The remaining stand-ins go into the approval
    report for Salatiel's explicit acceptance.
11. **Ubuntu 26.04:** the cutover targets the newest OpenVox 8 that supports it. The lab upgrades only right before
    the 26.04 pass, as one recorded toolchain change with a canary. Hashman's `crypt` fix belongs to that pass.
    Nothing now.
12. **Order unchanged:** backfill in batches of 10 by production use, then the approval report, then the test-suite
    design note, then the rename.

## 2026-11-18 — HQ batch-10 ruling 8 answered: postfix_smtp_node on the Hashman master
- **Count:** 1 production node statement declares hashman_web, and the same statement declares postfix_smtp_node
  (both: 1).
- **Method:** fleet_class_usage.md's: one node statement per file, every group except deleted/ and tests/, and a class
  counts if declared directly, through a meaningful_puppet class or through a puppet_infrastructure composite; passwd/
  is never read. Names and counts only.
- **Cross-check:** the per-class counts (hashman_web 1, postfix_smtp_node 3) match the committed fleet table. The
  script counted 38 production statements, against the 37 implied by that table's method note (47 parsed, minus 9
  deleted and 1 test). The two class counts do not depend on that difference.
- **Result:** production's Hashman master composes the MTA that Hashman's mail needs, which is the lab composition
  (hashman_base's required_base postfix_smtp_node). No documentation-list entry is needed.

## 2026-11-18 — Backfill order: a conditional declaration counts only the statements that turn it on
- **Error:** I ordered backfill batch 2 by fleet_class_usage.md's `prod` column. Its closure is unconditional, and its
  own `conditional` column marks the rows that overstate. firewall_secure_extra (row 58) and puppet_boot_run (row 58)
  are declared by node_base only inside `if ($firewall_secure_extra)` and `if ($run_puppet_on_boot)`, both false by
  default.
- **Measured** (one node statement per file, every group except deleted/, tests/ and passwd/; names and counts only):
  - 0 of 38 statements set `firewall_secure_extra => true`;
  - 1 of 38 sets `run_puppet_on_boot => true`;
  - no fleet file outside passwd/ names firewall_secure_extra or its parameters.
- **Rule from now on:** for a class whose row has a `conditional` note, the backfill's production-use count is the
  number of statements that turn the condition on, read from the fleet by names and counts only. Classes with 0 go to
  the end of the backfill order.
- Evidence: escalations/firewall_secure_extra.behaviour.md; batch report escalations/batch-2026-11-18-11.md.

## 2026-11-18 — HQ rulings on batch 11 (firewall_secure_extra)
1. **Blacklist: fix it, option A.** A blacklist that lets a listed address in does not achieve the class's purpose.
   - Number the drop ahead of every accept, including the established rule.
   - The baseline describes a blacklist of addresses (line 25: "list of strings containing source IPs to be dropped
     unconditionally"), so the drop covers all protocols, not the module's TCP default.
   - Recorded as a local change, with before and after evidence: a blacklisted peer is refused, and a non-listed peer
     is unaffected.
   - Implementation: puppetlabs-firewall 8.3.0 orders a chain's managed rules by a plain string sort of their titles
     (provider `insert_order`, `rules.sort`). A title beginning `00 ` sorts before every `000 …` title and every
     other numbered title, so the rule becomes `00 grounding naughty boys: <ip>` with `proto => 'all'`.
2. **RST limit: no fix.** The protective effect holds through other rules (501). It is listed in the approval report
   as an unreachable rule, and added to the Phase 5 backlog (rules/phase5_backlog.md #7).
3. **Check set:** a third round runs together with fix 1, and it is the last. If it fails review again, escalate with
   the reviewer's reasons verbatim and move on.
4. **Authoring rule for firewall classes:** take each rule's effective attributes from the compiled catalog, including
   module defaults such as the protocol, before writing an expectation (CLAUDE.md "Phase 3 checks"; skill step 5b).
5. **Restart batch 2 in the re-derived order.** firewall_secure_extra goes at the end of this batch, not the end of
   the backfill. The batch is the 10 classes without a check set, by production use under the corrected count:
   firewall_ipv6_drop (done), node_base, sysmon_base, ssl_base, ssl_nginx_domain, nginx_default_removal,
   nginx_frontend_domain, nginx_frontend, docker_container, firewall_secure_extra. puppet_boot_run (1 statement) moves
   to a later batch.

## 2026-11-18 — HQ rulings on batch 12
1. **Rule 518 (firewall_secure_extra, TCP fragments):** the same handling as the RST limit (Phase 5 backlog #8,
   approval report). **Standing rule:** a rule proven unreachable, whose protection is shown to hold elsewhere or is
   not needed, is recorded (approval report, Phase 5 backlog) without a ruling. If the protection does not hold, it
   is a finding.
2. **firewall_secure_extra's set: one more round, the last for this class.**
   - First find which rule took the eighth held connection, from the rule counters before and after.
   - If the cause is the test, fix the test.
   - Only if the counters show a legitimate interaction may the expectation become "7 or 8 held, the 9th and 10th
     dropped".
   - Whatever the result, the class then goes to the approval report as it stands.
3. **sysmon_base's set:** run round 3, since the failed-run CRITICAL path is the core of the class's purpose.
   Correction rounds are capped at **three for classes used in production** and **two for the rest**.
4. **Markers:** the tracker marker lists local-change numbers generated from rules/local_changes.md. record_green
   regenerates it when the list grows, and a marker never shrinks without an explicit flag (`--shrink-local-changes`).
   Tested.
5. **Run rule, amended so the backfill does not wait on HQ:**
   - an escalated check set does not hold the run;
   - nor does a finding with one clear fix under policy B;
   - a finding with more than one reasonable design is escalated for that class, and the run continues with the next
     class;
   - only a Phase 1 FAIL or a discovered false PASS stops everything.
6. **Probe helpers:** half of the first drafts failed on probe mechanics. A small tested helper library (count, port,
   HTTP, service state, file digest, connection hold) is used wherever a helper fits. It will become part of the
   public test suite: `.codex_state/tools/probe_helpers.sh`, prepended by phase3.py to every node and peer script, with
   mutating helpers refused outside a check's action.
7. **Continue with batch 3 and onward,** by production use under the corrected count, mixing classes with no set and
   classes whose set is unjudged.

## 2026-11-19 — Backfill batch 4: the peer's address for node scripts, the lab's IPv6 and named, holds on the uplink
1. **Node scripts get `P8_PEER_ADDR`** (phase3.py, commit e85d826, tested).
   - postfix_smtp_node's relay check had to pin the relayhost's name to the peer from a node action, and the validator
     forbids lab addresses written into node probes.
   - When a set declares a peer, the runner now prepends `P8_PEER_ADDR=<the peer's host-only address>` to node
     scripts, so a node action names the peer by reference. Without a peer the variable is absent, and the validator's
     rule is unchanged.
2. **The lab NAT's IPv6, and named.**
   - VirtualBox NAT hands the VMs an IPv6 default route by router advertisement that reaches no internet.
   - Removing that route (the fixture since caching_nameserver's set) is not enough for BIND 9.18.39. Each IPv6
     attempt then fails at once ("network unreachable") but still counts against max-recursion-queries (50), and a
     name with a long delegation chain gets SERVFAIL. Measured on network_vpn's applied node: 49 of the 50 queries
     were IPv6.
   - Disabling IPv6 on the host did not stop the attempts; named with `-4` resolved every name.
   - **The lab fixture for a set that needs recursion:** remove the route and run named with `-4`, set in
     /etc/default/named (no class manages that file), with the flag shown in named's command line.
   - caching_nameserver's passing set still carries the route-only fixture. It is to be updated, since it can fail
     falsely, though never pass falsely.
   - Whether an IPv4-only production host meets the same limit is a question for HQ, not a lab fact.
3. **Lab holds on the uplink.**
   - The revert's apt-update limit (180 s) stays as it is.
   - A revert that fails on the mirrors puts lab runs on hold, with escalations/lab-uplink-2026-11-19.md. This
     happened twice on 2026-11-19: a slow uplink, then Canonical's archive refusing TCP while other hosts worked.
   - Switching the lab to another mirror changes the test environment, so it waits for Salatiel's go.
   - The lab lock's clock-skew guard caught a stopped master clock (5270 s behind). Its own remedy, restarting
     systemd-timesyncd, fixed it without restarting the master.
4. **A composite checks a component's finding on a value the composite itself passes.** network_vpn passes its own
   default cipher to openvpn_server, so network_vpn's set carries the cipher check too and its state shows the
   finding. What the composite only inherits (compression) stays with the component's set.

## 2026-11-19 — HQ rulings on batch 14
1. **openvpn_server and network_vpn, cipher: option A approved.** The class's cipher is added to the server's accepted
   list (data-ciphers), so existing clients keep connecting, and clients that negotiate a stronger cipher keep doing so.
   It is a local change, with the before-and-after check: a client offering only that cipher connects.
2. **Compression: option F approved, no change.** The one-way behaviour goes into the approval report and the
   documentation list: clients should drop compression at the cutover.
3. **ssh_secure:** restore the idle disconnect with sshd's own idle-timeout settings on OpenSSH versions that have
   them (9.2 and later, so Ubuntu 24.04), set from the class's existing timeout value.
   - Where the OpenSSH version lacks them (RHEL 9), it is recorded as not enforced there, with no shell workaround.
   - If the analysis finds a reason this does not work, hold the class and show HQ instead.
4. **network_dhcp and network_static:** they stay escalated until Salatiel answers how the production VPN servers'
   network is configured. No change yet.
5. **caching_nameserver on hosts without IPv6:** keep the IPv4-only fixture for the lab and make no class change now.
   It is recorded as a condition in the approval report, and becomes a finding only if Salatiel confirms a production
   host lacks IPv6.
6. **Lab IPv6:** no baseline change. It is handled per class with fixtures.
7. **Mirror fallback:** allowed only when the primary archive fails, for that run only, recorded in the run record,
   and never written into a baseline.
8. **Go:** batch 5 starts with user_base.

## 2026-11-19 — Backfill batch 5 and the batch-14 rulings carried out
1. **Local changes #7 and #8 are done** (Phase 1 and Phase 3 PASS each).
   - **#7:** openvpn_server adds the class's cipher to data-ciphers, after OpenVPN 2.6's default list.
   - **#8:** ssh_secure sets sshd's own idle timeouts from client_alive_interval, guarded by saz-ssh's
     ssh_server_version_release fact (9.2 and later).
   - **#8's first value was wrong.** `ChannelTimeout session=` matches no channel type on OpenSSH 9.6; the types are
     session:command, session:shell and session:subsystem:..., per the node's sshd_config(5). The correct value is
     `session:*=`. Phase 3 caught it, not Phase 1: the first Phase 1 review judged the diff against the row, and the row
     carried the same wrong value.
   - **ssh_secure's lab fixture moved from 10 to 30 s.** A working 10 s idle timeout also closed the lab's own silent
     SSH sessions to the node.
2. **The mirror fallback is built as ruled** (revert_node.sh):
   - a tmpfs copy of the sources, bind-mounted over the file, for that run only;
   - nothing is written to disk or to a baseline;
   - `apt_mirror` is recorded in REVERT_METRICS and in the phase3 run records.
   Every run since shows `primary`.
3. **rules/approval_conditions.md** is the single source for what HQ rules "record in the approval report". Its items:
   compression (openvpn_server), BIND on IPv4-only hosts, and RHEL 9's unenforced idle disconnect (ssh_secure).
4. **Fixtures moved closer to the class's defaults and purpose.** They are params and never committed:
   - **user_base:** ignorekey false, with a test RSA public key (no private half kept anywhere);
   - **user_base and user:** the SHA-512 hash of the test password `p8test-user-not-a-secret`, so a password login
     can be shown;
   - **sync:** two host names, both pinned to the peer.
5. **Proposal for HQ, not built: a validator rule against unverified uncovered reasons.**
   - **The record:** three reasons I gave for leaving an outcome uncovered were untrue:
     - sync's "one remote host" was a fixture choice;
     - user's "checked in user_base's set" was untrue for the variants;
     - backup_rsnapshot_pre's "needs a terminal" was wrong: `read` takes stdin.
   - **The rule:** the validator would require such rows to name a parameter variant or a lab limit, whenever
     `lifted_by` is the set's own node kind.

## 2026-11-19 — HQ rulings on batch 15
1. **Batch 15 is accepted** (39 approved). **Not a false PASS.** The definition, for the record: a false PASS is an error
   that got past every gate that applied to it and was recorded as approved. An error stopped by a later gate in the
   same cycle is the gates working. The ssh_secure value was caught by its behaviour check before approval.
2. **A class carrying a new local change gets its Phase 1 PASS only once the change's after-check has passed,** and the
   reviewer confirms that result exists.
3. **Validator rule approved, applied capability-based** (Salatiel's answer, 2026-11-19):
   - every `uncovered` row carries evidence for its reason: a command result, or a capability missing from the node
     inventory;
   - `lifted_by` names either a node kind that is not active, or a missing capability;
   - a row whose lifting node kind is already active is rejected, and becomes a work item to test on that node.

   **Scope:**
   - the rule is enforced now for new and changed sets;
   - the 36 approved sets with such rows (70 rows: 28 parameter variants, 16 RedHat branches on rhel9, 26 others) are
     swept in a scheduled pass, not invalidated at once.
4. **Continue with batch 6 and onward** under the run rule.
5. **network_dhcp and network_static.**
   - **Production** (read by Salatiel): a VPN server runs Ubuntu 22.04 with netplan from the cloud image and ifupdown
     installed, with a populated interfaces file. So production's design is ifupdown alongside netplan.
   - **Keep that design:** the classes declare ifupdown explicitly, if it is installable on Ubuntu 24.04; if it is not,
     stop and report.
   - **To find out:** why production has ifupdown and the lab does not. Record the answer.
   - **Checks:**
     - the fixture interface comes up through ifupdown;
     - it survives a restart of the networking service;
     - the node's primary interface keeps working.
   - **Later:** native netplan support goes on the Phase 5 backlog, and ifupdown's availability is checked in the 26.04
     pass.
6. **caching_nameserver.** The same production server has no global IPv6 address, so the IPv4-only condition is now a
   finding.
   - **Fix:** named runs IPv4-only when the host has no global IPv6 address, and is unchanged otherwise.
   - **Checks:** on the IPv4-only node, the names that failed now resolve. The IPv6 side cannot be tested in the lab:
     record that as uncovered, with the evidence.
   - **Afterwards:** remove the approval condition once this passes.

## 2026-11-19 — The lab VM crash on a laptop resume, and what it changed
1. **The crash** (escalations/lab-vm-crash-2026-11-19.md):
   - the laptop suspended at 20:35:48Z;
   - on resume, at 20:38:08Z, both lab VMs went to Guru Meditation with VERR_VMX_INVALID_VMXON_PTR;
   - kvm_intel is loaded beside VirtualBox on the laptop;
   - no lab run was active: the runs' own inhibitors (test_class.sh, phase3.py) covered only the runs;
   - Salatiel powered both VMs off; Salatiel is checking the KVM side.
2. **A sleep guard** (HQ batch-15 follow-up 1): lab_sleep_guard.sh blocks sleep (logind, `--what=sleep --mode=block`)
   for as long as any lab VM runs, and releases it when the last one stops.
   - revert_node.sh and `lab_vm.sh start` call `ensure` (idempotent).
   - The guard sleeps with the system's `sleep`, so a stub on PATH cannot make it spin. This happened once in the test
     suite before the fix: leaked test guards ran with a stub `sleep`, and the load average reached 37.
   - The stub lab opts out of guards by default.
3. **Two defects of the lab lock** that the recovery exposed, both fixed and tested:
   - **The clock check:** the lock refused the very revert that starts a powered-off master, because it checked the
     master's clock first. Now `take` skips a master that is not running, and revert_node.sh checks the clock of a
     master it started (−1.07 s measured on the resume).
   - **The mutex:** the master-state read added for that ran under the lock's mutex and started a VBoxSVC that inherited
     the mutex. The revert's release then waited 9 minutes, until I removed the stale mutex file. Every command under
     the mutex now closes its descriptor (`8>&-`). The test checks the descriptor itself and fails without the fix.
4. **The master after the restart:**
   - puppetserver active, 8140 listening, `/status/v1/simple` HTTP 200;
   - clock NTP-synchronized;
   - the CA lists 8 certificates, including puppet8node and p8lab-ubuntu2;
   - `puppet module list`: 28 modules, none invalid, and only the two expected Windows-only warnings (powershell,
     reboot via docker; entry of line 528).
5. **Facter and IPv6** (for caching_nameserver, HQ batch-15 ruling 6): on the lab node, Facter reports the VirtualBox
   NAT's unique-local address fd17:625c:f037:2:a00:27ff:fe76:5ec6 with `scope6: global`, and `networking.ip6` is that
   address. The kernel calls it scope global too.
   - So "no global IPv6" is decided from the address (2000::/3), never from Facter's scope.
   - The node has no 2000::/3 address, as Salatiel found on the production VPN server.
6. **Uncovered rows, follow-up to ruling 3:**
   - status.py and the approval report show the count of open uncovered rows per class.
   - **Sweep order, after the backfill:**
     1. the RedHat rows, on rhel9;
     2. the parameter variants that production sets (names and counts from the fleet data);
     3. the remaining variants, listed for Salatiel's acceptance, not tested one by one.

## 2026-11-20 — Local change #9 done; the review form for a class with a new local change
1. **Local change #9** (caching_nameserver, HQ batch-15 ruling 6) is done.
   - On a host without a 2000::/3 address, a stdlib file_line makes named IPv4-only.
   - On the IPv4-only lab node, www.debian.org and www.kernel.org now resolve at the first cold attempt.
   - Phase 1 PASS 20261120T000035Z, with the after-check confirmed by the reviewer. Phase 3 PASS 20261120T000624Z.
   - Approval condition #2 is removed; its number is not reused.
   - The plan row gained required_external stdlib (file_line, as linux_policies_user).
2. **The review form.** Ruling 2's order (record_green, the Phase 3 after-run, the row's after evidence, then the
   reviewer) puts commits after the migrate commit, and the reviewer's `--fresh` refuses that ("only for the review right
   after a migration"). For a class with a new local change, the Phase 1 review uses the plain form `<class>`, which
   re-verifies the recorded class. Recorded in CLAUDE.md.

## 2026-11-20 — ifupdown alongside netplan (HQ batch-15 ruling 5): measured facts and the plan
1. **ifupdown is installable on Ubuntu 24.04:** 0.8.41ubuntu1 from noble/universe (apt-cache policy on the 24.04
   master), depending only on libc6, adduser and iproute2. So the ruled design stands; no stop.
2. **Why production has ifupdown and the lab does not** (the answer HQ asked to record).
   - network_dhcp's own header: it "was originally created because the OpenVPN server class needs to manage interface
     lo".
   - In production, the same 3 node statements declare network_dhcp and network_vpn (fleet_class_usage.md: direct=3
     each), and network_vpn brings in openvpn_server.
   - openvpn_server installs ifupdown itself (`package { ['ifupdown', 'bridge-utils']: }`, baseline :35) and enables
     the networking service (:38-41). That is the ifupdown and the populated interfaces file Salatiel found.
   - The lab ran network_dhcp alone, so nothing installed ifupdown.
   - network_static has 0 production statements.
3. **On the 24.04 node** (prototype, 2026-11-20):
   - installing ifupdown enables networking.service by itself, so network_dhcp needs only the package;
   - `ifup` of a DHCP stanza uses dhcpcd (dhcpcd-base; isc-dhcp-client is absent), and p8test0 got 10.251.0.146/24
     from the fixture's server;
   - dhcpcd added the fixture's default route at metric 1005, behind the NAT route's 100, and the node kept its
     internet.
4. **Recording.**
   - **network_dhcp:** declares ifupdown (local change #10) through stdlib ensure_packages.
   - **openvpn_server:** its plain package declaration becomes the same ensure_packages (class_rulings.txt), so the two
     classes compile together in either order.
   - **network_static:** gets the same declaration and a set of its own.
5. **Reported, not part of ruling 5.** network_static's default route is hard-coded to `interface => 'eth0'` (baseline
   :13), whatever $iface is. Ubuntu 24.04 names interfaces predictably, with no eth0.
6. **Plan:** native netplan support goes on the Phase 5 backlog, and ifupdown's availability is checked in the 26.04
   pass (HQ ruling 5).

## 2026-11-20 — HQ after batch 15: network_static fixed, no hand-entered authoring time, lab power commands
1. **network_static (HQ item 1, keep and fix).** The baseline's parameters show the gateway belongs to the interface the
   class configures: one `$iface` with its address and gateway, no other interface; upstream f807e7b split it from the
   first OpenVPN file, whose WAN interface defaulted to `eth0`. Local change #12: `interface => $iface`. Before:
   route check `0` (20261120T011857Z); after: `1` (20261120T084255Z). Phase 1 PASS 20261120T084744Z, Phase 3 PASS
   20261120T085040Z. The route takes the node's default route on the lab node, so the node is reverted after every run.
2. **Authoring time (HQ item 2).** Computed by the tool or not recorded: phase3.py refuses an `authoring` block, and
   the block is removed from all 79 sets. Results and reviews now carry a content sha (the set without that block), and
   older records are matched through the git version their full-file sha names, so removing the block left every
   reviewed set reviewed (state unchanged). Found on the way: an approved set's new-form uncovered rows (evidence,
   `capability:`) were judged by the earlier rule and read as invalid; they are now judged by the new rule.
3. **Lab power (HQ item 3).** `lab_power.sh down|up`, the second sanctioned master shutdown beside snapshot_master.sh
   (CLAUDE.md updated). Down: TERM to the lab lock's holder and a wait (refuses, touching nothing, if it does not stop),
   the lock, every other running lab VM powered off (nodes are reverted before use), the master through ACPI with a
   timeout and never forced, the sleep guard released. Up: the lock, the master started, SSH + puppetserver + 8140 +
   clock checked, the node reverted. 9 tests on the stub lab.

## 2026-11-20 — HQ accepts travel readiness, with three additions
1. **Lab power at run boundaries.** When a run stops to wait for Salatiel or HQ, `lab_power.sh down`; `lab_power.sh up`
   when work resumes. The lab is never left running unattended (CLAUDE.md, migrate-next END OF RUN and PREFLIGHT).
2. **Battery guard.** The sleep guard, which runs exactly while lab VMs run, reads /sys/class/power_supply each poll
   (30 s): a battery whose kernel status is `Discharging` below 25% starts `lab_power.sh down` once, detached. Down
   aborts the run holding the lab (TERM), powers the nodes off and the master through ACPI, and releases the guard.
   `Not charging` and `Full` are on mains (the laptop reports `Not charging` at 99% on its adapter). Tests: down at 20%
   discharging; no down at 25% discharging, 60% discharging, or 10% not charging / full. The live guard was restarted
   on the new code.
3. **Nothing is deleted.** The six VMs the lab does not use stay (three are clone sources); old snapshots and backup
   files stay until Salatiel decides.
Then batch 6. Order after the backfill is unchanged: stand-in lifts, the sweep of open uncovered rows, the approval
report, the test-suite design note, the rename.

## 2026-11-20 — backfill batch 6: lessons that change how sets are written
1. **Declared writes are measured, not recalled.** After an author run, the paths the node changed during each
   exercise are listed with `find -newermt` and compared with `mutates` before the review (letsencrypt_base needed two
   rounds for undeclared writes of `certbot plugins`).
2. **Literal data is matched as a fixed string.** A count fed with substituted data (keys, hashes, tokens) uses
   `grep -F`; a regex over base64 matched nothing and let a key-absence check pass on a 0 it could not avoid
   (hashman_base, caught before any review; no other set had the pattern).
3. **A behaviour baseline is measured before a check relies on it.** user_kde_lock_screen's first draft assumed
   Plasma's default locks an idle session after five minutes; measured, a fresh session was still unlocked 450 s after
   login.
4. **Local change #13** (puppet_boot_run, policy B): `lsof` given several files exits 0 only when all are open.
5. **Plan node follows production's declaring node** where the behaviour needs it (letsencrypt_base to puppetserver).

## 2026-11-20 — HQ after batch 16, item 3: lab access through a wrapper
A command run by hand on a lab machine goes through `lab_exec.sh <host> '<command>'`: it takes the lab lock for as long
as the command runs (so it refuses while another run holds the lab, and no run starts under it), runs only on lab hosts,
passes stdin through, and inside an engine run (P8_LAB_LOCKED=1) runs without taking the lock. Cause: batch 16, a
command run on the node during a reviewer's run was cut by that run's revert. Enforcement: a project PreToolUse hook
(`hooks/lab_ssh_guard.py`) refuses a Bash command that reaches a lab host with ssh/scp/sftp/rsync outside the wrapper;
the engine's tools, which take the lock themselves, are unaffected. 21 tests; the live hook refused a direct ssh.

## 2026-11-20 — HQ after batch 16, items 1 and 2: the backup directory and loud failures
1. **Local change #14:** the backup define receives the target, so it declares the directory once for every caller
   (`ensure_resource`, owned by the cron user, 0755); filesystem_base keeps the parent. The fixture of the define's own
   set moved under the parent, as every real caller's target is. Standing composite `backup_wrappers` (filesystem_base,
   puppet_backup, sysmon_backup) compiles.
2. **Local change #15:** after tar, a non-zero status writes an ERROR line to stderr and syslog and exits with tar's
   status before retention, so old archives are kept. The checking method matters: a read-only directory cannot show
   that retention was skipped (rm could not delete either way; puppet_backup's review caught it, and backup's earlier
   PASS on the same check was corrected in the same cycle). The check now fills a one-page tmpfs over the directory,
   holding an archive old enough for retention to delete, so tar fails with the directory writable.
3. **sysmon_backup's set** no longer creates the backup directory (it masked the defect).
4. **Cutover item 7 (item 2):** check on the production master (and the monitoring server) whether archives were ever
   written.
5. **A commit deadlock** (Salatiel chose the fix): a FAIL review of a re-migrated checkpoint class blocked every commit
   (test_repo_sweep_result_is_8_verified) while the reviewer refused the uncommitted fix. The test now accepts a class
   out of the verified set only while its latest review is a recorded FAIL of its current migration; moving the FAIL
   review aside was refused as undermining oversight and was not done.

## 2026-11-21 — backfill batch 8: an uncovered row's "capability" is tried first
1. **Try before claiming.** Reviewers rejected three of my uncovered rows in batch 8 because the lab could do what the
   row said it could not: a VPN connection without a desktop session (`nmcli ... passwd-file`), read errors under a
   monitored tree (a loop-mounted image under a device-mapper error target), and onward mail relay (a peer sink with an
   address-literal recipient). From now on, before writing `lifted_by: "capability: ..."`, the advisor tries the
   capability on the node (or the peer) and writes the attempt's result as the row's evidence.
2. **Restore-and-restart behaviour** (ssl_base and similar): each notifying resource gets its own drift and its own
   agent run (`node_agent.after` as a list), so a restart is attributed to one resource.
3. **Peers powered off after a run** (HQ 2026-11-17 ruling 5) leave a domain-member node waiting on its DC: a by-hand
   command on such a node after a run needs the peer started first (measured in the batch 18 report).

## 2026-11-21 — HQ after batch 18 (batch 8 accepted)
1. **The three escalated check sets** (openvpn_domain, postfix_smtp_base, linux_policies_user) get one more round
   each, because the missing outcomes are central and lab-testable: bare-name login against the DC; relay to another
   domain through the second node; the agent run's own policy lines. After that round the set stands as it is, and
   any remaining gap is listed as an open row.
2. **openvpn_domain's Kerberos realm is a finding with one clear fix** (policy B, a local change): the realm is
   upper-cased when built; the check shows kinit working with the lowercase-tld fixture.
3. **A domain-joined node hanging on SSH while its DC is down:** no fix now; a known limitation in the approval report
   and Phase 5 backlog #11. Batch 18's two unreachable rules are recorded alongside it (#12, #13) under the batch-12
   standing rule.
4. **Continue with batch 9**, then straight on in the agreed order: stand-in lifts → sweep of open uncovered rows →
   approval report → test-suite design note. Stop for HQ review at the approval report.

## 2026-11-21 — batch 19: a Phase 1 review that fails on a missing peer; masked chain failures
1. **A Phase 1 review of a class whose harness needs a peer** (openvpn_domain needs the dc) runs only with the peer up.
   Phase 3 runs power the peer off at their end (HQ 2026-11-17 ruling 5), and the Phase 1 harness does not start it. On
   20261121T105110Z the join could not find the DC, and the review failed with faithfulness ok. The FAIL is recorded as
   it stands; the peer is reverted and started, and the review runs again. This is not a Phase 1 FAIL that stops the
   run when no migrated code failed and the reviewer's own evidence names the missing precondition. To be built: the
   Phase 1 harness starts a class's peer itself.
2. **Command chains that filter a commit's output run with `set -o pipefail`.** A trailing `grep -vE` hid a failed
   edit, and a run executed an unchanged set against a changed fixture (sysmon_integrity_node 20261121T122111Z,
   committed as an operator error).

## 2026-11-22 — HQ after batch 20 (after the laptop's power-off; the lab travels)
0. State check first: every lab VM was in a clean poweroff (the battery guard took the lab down on 2026-11-21 at 19:43
   UTC, because the advisor had left the master, node and kubuntu up after a run); HEAD = origin/main = a1cc094; no
   uncommitted change in this clone (an old stash of 2026-11-18 only). The run rule "lab down when stopping" applies
   at every stop, without exception.
1. The backfill is accepted: 90 classes with a reviewed set.
2. sysmon_mysqldump_health: fix now: restore into a scratch database with its own unique name, drop only that one,
   UNKNOWN when that cannot be done; a live database of the dump's name keeps every row. The advisor's escalation had
   recommended a different option (A: drop only what the check created, restoring under the dump's name), so per
   item 2-4's condition the class stops and HQ is shown the difference (dumps made with --databases carry their own
   CREATE DATABASE/USE lines, which a scratch name must rewrite or filter).
3. sysmon_puppet_cert_status: the certregen call replaced by a direct read of the certificates' expiry dates, the
   thresholds and output kept; checked with fixture certificates (local change #19; the escalation's option C, which
   HQ's wording matches; the advisor had recommended B, listing through puppetserver ca, a difference of how the
   certificates are found, not of substance).
4. openvpn_set_vpn_passwd_file: the password through NetworkManager's own interface so it works wherever profiles are
   stored; set twice, the VPN connecting after each (the escalation's option A: the script already set the password
   with nmcli; its profile-file existence test is what is replaced).
5. The approval report, generated from the recorded state (approval_report.py), first version now and regenerated as
   the work changes it.
6. Stand-in lifts with small lab additions: user_lock, the desktop login, a lab ACME endpoint, an extra network card on
   a gateway node, a harness mode that tolerates a running agent. The Zentyal and monitoring-server stand-ins stay and
   go to Salatiel for explicit acceptance in the report.
7. Then the sweep of open uncovered rows, the final approval report (stop for Salatiel), the test-suite design note,
   and the rename.
8. Stop at a clean point and run `lab down` when Salatiel says he is closing the laptop.
9. **Run stopped 2026-11-22 ~22:05 UTC** on a standing Phase 1 FAIL: sysmon_puppet_cert_status's review failed twice
   on the mechanical comments_preserved check after local change #19 (escalations/sysmon_puppet_cert_status.phase1.md).

## 2026-11-22 — HQ rulings after the run stopped
1. **sysmon_mysqldump_health:** the scratch-name design is withdrawn; the advisor's design, with conditions. Before any
   restore, list the databases the dump would create or use. If any of them already exists, do not restore: validate
   the file only, and say in the output that the restore test was skipped because the database exists. When it does
   restore, it drops only databases it created in that run. Checks: a live database with the dump's name keeps every
   row; a dump whose database is absent gets the full restore test and leaves nothing behind.
2. **sysmon_puppet_cert_status: option B.** A comment describing replaced behaviour is not kept verbatim. The mechanical
   comments_preserved check accepts a changed or removed upstream comment line only when the class's local-change row
   lists that exact line and its replacement; anything not listed still fails. The reviewer confirms each listed line is
   justified by the change. A tool change with tests, then one more review of this class.
3. **Lab down at pauses is enforced mechanically,** not by memory: a hook that runs when the advisor's turn ends brings
   the lab down unless a run holds the lock. Tested.
4. **Then continue:** item 4 (openvpn_set_vpn_passwd_file), the stand-in lifts, the sweep, the final approval report
   (stop for Salatiel), the test-suite design note, the rename.

## 2026-11-23 — HQ rulings after the stop: carried out
1. **Ruling 3, lab down at pauses (lab_idle_down.sh, 5066ec7).** A Stop hook (`.claude/settings.json`) runs
   `lab_idle_down.sh arm` when the advisor's turn ends; a UserPromptSubmit hook runs `disarm`. Armed, a detached watcher
   runs `lab_power.sh down` once the lab has been idle for 600 s: no lab lock holder and no lab tool process
   (phase3.py run, test_class.sh, revert_node.sh, record_green.sh, review_class.py, codex_migrate_class, lab_exec.sh,
   lab_power.sh, snapshot_master.sh, lab_vm.sh). A lock holder or lab process resets the idle clock; with no lab VM
   running it does nothing. The watcher does not act at the instant a turn ends, because turns end while background
   reviewer or harness runs still use the lab between two lock-holding steps. Tests on the fake lab (8). The hook fired
   in this session (~/.cache/infra_populi/idle_down.log). Consequence for the advisor: a turn that ends while waiting on
   a long laptop-only step (a full-suite commit) may let the lab go down; a GREEN stamp then needs a new harness run.
2. **The fake lab writes its world atomically** (conftest.py, both writers): a stub read a half-written world file
   under load, the sleep-guard flake noted in batch 20. Two test races in the new idle-down tests were mine and are
   fixed (135d01c, and the 'armed' assertion with a 1 s idle time).
3. **Ruling 2 done:** review_class.py `comments_preserved` accepts a listed comment change (559979d, 3 tests; reviewer.md
   exception). Row #19 lists `# This runs the command and collects the output` -> (removed) and the dictionaries
   comment -> its replacement; the moved copy of the first line was removed from the file, as it described the certregen
   call. Re-recorded (c8c6ed4), after-run ALL_PASS (ad49928), Phase 1 PASS (30e8bc4), Phase 3 PASS (fb5ce96);
   escalations/sysmon_puppet_cert_status.phase1.md closed.
4. **Ruling 1 done as local change #20** (287a517): the dump's databases (header, CREATE DATABASE, USE) are listed before
   any restore; an existing one means file validation only (a complete mysqldump ends with "-- Dump completed") and an
   OK line saying the restore test was skipped; a restore drops only the databases this run created (CREATED, reset
   after each drop). Before: the live database was dropped by the old error path (20261122T233809Z). After: ALL_PASS
   (20261122T234851Z). Phase 1 PASS (01e4f81). The set's Phase 3 review FAILed on purpose (the create-failure path after
   #20 has no row); the set had used its two correction rounds, so it is escalated with a one-check fix
   (escalations/sysmon_mysqldump_health.behaviour.md) and the run continued.
5. **Item 4 (openvpn_set_vpn_passwd_file), local change #21:** VPN1 connects to a real OpenVPN server on the ubuntu2 peer
   that accepts one password at a time, switched between the two runs. Before (20261123T000353Z): run 1 connects; run 2
   leaves the old password and the connection fails (up rc 4). After (20261123T002025Z): run 2 sets the new password and
   VPN1 connects with it. Phase 1 PASS (the first review failed on records only: a '|' inside row #21's change cell
   shifted the row parser's cells; the row was reworded) and Phase 3 PASS; the behaviour escalation is fixed.
6. **Commits with a path argument** (`git commit -- <path>`) run the pre-commit hook with GIT_INDEX_FILE set to a
   temporary index, which the tests' own git calls inherit; such commits are not used. Noted for the test-suite design
   note, with a row-shape check for local_changes.md.

## 2026-11-23 — item 6 started; the run stops on user_lock's Phase 1 FAIL
1. **user_lock's stand-in lifted** (7175bca): on the master-role node, hashman itself creates the user (node fixture
   hashman_user_via_hashman, listed as a test asset); the set matches hashman's own entries and authenticates with
   hashman's initial password; ALL_PASS (14522e1).
2. **Operator error, recorded:** to drop the tracker's mock-apply marker I re-ran record_green without a content change,
   which made a `P8: migrate` commit touching only the tracker (3731d97). The reviewer's provenance check fails on it
   (review 20261123T011346Z). Marker-only changes belong to `record_green.sh --fix`; record_green does not refuse the
   other path today.
3. **Run stopped ~01:15 UTC** on that standing Phase 1 FAIL (escalations/user_lock.phase1.md, options A/B). Not started:
   the other stand-in lifts (a draft node fixture for mount_shares_desktop's real first GNOME login is in the advisor's
   scratch, not committed), the sweep, the final report.

## 2026-11-23 — HQ rulings on the user_lock stop
1. **user_lock: option A, kept narrow.** record_green refuses a migrate commit that changes no class file and points to
   `--fix`. The provenance check ignores such an empty migrate commit only when an earlier migrate commit for the class
   did change its files, and the verdict lists the ignored commit. Tests for both, then one more review.
2. **sysmon_mysqldump_health's set:** a third correction round is approved for the one missing check (the
   create-failure path).
3. **Scratch is not storage:** /tmp does not survive a reboot, and the laptop is shut down for travel. The test-suite
   notes and the desktop-login draft are committed as drafts (`.codex_state/drafts/`); anything worth keeping lives in
   the repo from now on.
4. **Continue:** the remaining stand-in lifts, the sweep, the final approval report (stop for Salatiel), the test-suite
   design note, the rename. When Salatiel says he is closing the laptop: stop at a clean point, commit, push, lab down.

## 2026-11-23 — HQ rulings on the user_lock stop carried out; item 6 stand-in lifts; the run stops before the sweep
1. **Ruling 1** (a3df1b6): record_green refuses a migrate commit that changes no class file and points to --fix;
   provenance ignores such a commit only after an earlier migrate commit that changed the class's files, and lists it
   (`ignored_migrate_commits`). user_lock Phase 1 PASS (20261123T014847Z; the review before it failed on fixtures=error
   only, the master-role node being powered off: `lab_power.sh up` starts the master and the default node only).
2. **Ruling 2:** sysmon_mysqldump_health's third round (the create-failure check), Phase 3 PASS; escalation closed.
3. **Ruling 3:** drafts live in `.codex_state/drafts/` (the test-suite notes; the desktop-login fixture, since used).
4. **Item 6 stand-in lifts:**
   - user_lock: on the master-role node hashman itself creates the user (test-asset fixture hashman_user_via_hashman).
     Phase 1 PASS; its set's Phase 3 review failed on purpose (hashman expires a new user, so the Samba hash carries
     '!' before the lock): escalated past the correction cap with the one-line fixture fix (escalations/user_lock.checkset.md);
   - mount_shares_desktop: a real first GNOME login (test-asset fixture p8test_desktop_login) creates ~/Desktop; both
     reviews PASS;
   - node_base_desktop, node_base_domain_desktop: the harness tolerates a running agent daemon (6e007df: runs wait
     for the agent lock; a between-runs gate fails a daemon run that logged a resource event or an error, read from
     puppet.service's journal, since the master names stored reports by the minute and the harness's own runs log
     from the ssh session's scope); the agent-daemon outcome is now a check; both reviews PASS for both classes;
   - letsencrypt_certificate (a lab ACME endpoint) and openvpn_server/network_vpn (an extra NIC on a gateway node):
     escalated, each needing a design choice, the second a new VM (escalations/*.standin.md).
   - Marker-only re-records now go through `record_green.sh --fix`.
5. **The run stops before the sweep** (~04:45 UTC): its approach is a design choice affecting 34 sets
   (escalations/sweep.md: record the real gaps, or build two runner capabilities first). The lab is down.

## 2026-11-23 — HQ rulings on the sweep and the escalated lifts
1. **Sweep: option B, done once** (the 34 sets re-run and re-reviewed a single time).
   a. Build both runner capabilities first, with tests: more than one params fixture per set, and running a set's
      checks on a second node kind.
   b. RedHat rows become checks on rhel9.
   c. Parameter variants: read the fleet data for which variants production uses, recording only the variant and a
      count, never a value. Variants production uses become checks. The others become rows marked as an accepted gap,
      which the validator allows only for a variant no production node uses, and which the approval report lists for
      Salatiel's acceptance.
   d. One-off rows: a check where the lab can test it; otherwise a row naming what is missing, with evidence.
2. **user_lock's check set:** a third round is approved for the fixture fix (unexpire after unlock).
3. **letsencrypt_certificate:** no mock DNS API; it stays a stand-in for Salatiel's acceptance. A real lift needs a
   sandbox DNS zone and API token against Let's Encrypt staging. Documentation list, cutover row 8: prove issuance on
   staging before the new master takes over renewals.
4. **openvpn_server and network_vpn:** no new gateway VM now; they stay stand-ins for Salatiel's acceptance.
   Documentation list, cutover row 9: the first VPN gateway is migrated as a recreated test gateway before any live one.
5. **Then** the final approval report (stop for Salatiel), the test-suite design note, and the rename.

## 2026-11-24 — HQ rulings for the resume
Verbatim (received as a paste on 2026-11-24):
0. Before anything else: run lab up and measure the node's and the master's clock rate against the laptop again. If
   the drift is gone, release node_base's review. If it is still there, stop and report the measurements; do not run
   time-based checks on a drifting clock. Either way, list the sweep runs made on the drifting boot whose expectations
   depend on a duration, and re-run those.
1. rsyslog_client: remove the rejected setting, as you recommend. Checks: rsyslog starts with no config error on
   Ubuntu 24.04 and RHEL 9.5, and auth.log lines are still forwarded. Local change; add "restore the setting when the
   oldest supported rsyslog accepts it" to the Phase 5 backlog and the 26.04 pass.
2. rsyslog TLS files (cutover row 10): fix the default now; do not leave it to the cutover. Without an override, the
   class uses the agent's real SSL directory on current agents; the override parameter stays. Check on a node with no
   override that the TLS files are copied and a log line reaches the peer over TLS. Keep the cutover row as a reminder
   for Salatiel to read whether production sets the override.
3. Backlog #14: accepted as recorded.
4. Correction rounds: confirmed. The sweep counts its rounds from 1, with the same caps as before (three for classes
   production uses, two for the rest).
5. Then as you listed: sysmon_base's re-review, the 18 remaining reviews, the DESIGN_DECISIONS entry, the filesystem_apt
   local change, and the final approval report, where you stop for Salatiel.

Ruling 0 carried out the same day: the drift remains (node 1.0245, master 1.0249 over 300 s), and the laptop had not
been cold-booted (up since 2026-11-22 21:17:07, the boot of the 2026-11-23 measurements). The run stopped there, the lab
down; measurements and the list of duration-dependent sweep runs in escalations/lab-clock.md. Rulings 1-5 wait.


## 2026-11-24 — After the cold boot: the clocks still drift (0.465% slow); HQ rulings 1 and 2 carried out
HQ after the laptop's cold boot (verbatim): "If all keep time: proceed with rulings 1–5, and re-run the
duration-dependent checks on your list, by author and reviewer. If the drift is still there: proceed only with rulings
1 and 2 and the reviews that involve no durations, hold everything on your list, and report the measurements so HQ can
look at the VirtualBox side."
- **Clock, corrected:** the uptime method (±0.6%) first showed every VM keeping time (d9480ba). node_base's
  ntp-keeps-the-time then failed again. An SNTP measurement of CLOCK_MONOTONIC_RAW over 900 s found that the node,
  master, rhel9 and ubuntu2 run 4645-4659 ppm slow (bounds about ±220 ppm), beyond the 500 ppm that ntpd and timesyncd
  correct; gnome runs at 0 ppm. Of the VM settings compared, only gnome's differ: paravirt provider hyperv and EFI.
  The second branch therefore applies: the duration-dependent reviews are held, and escalations/lab-clock.md is
  reopened for HQ. Rule kept from this: a clock "keeps time" only at the resolution of its measurement, and a check
  that needs ntpd's 500 ppm needs a method that resolves it.
- **Re-runs made before the correction** (author, committed): gnome_lock_screen, firewall_secure, docker_container and
  sync ALL_PASS; firewall_secure_extra only its ruled RST finding. They ran on the drifting clock; HQ decides whether
  they stand. The rhel variants of node_base, ssh_secure and sysmon_base were ENVIRONMENT_FAILED.
- **Tool:** revert_node's dnf metadata timeout is 600 s (09afd07; was 300). A restore discards dnf's cache, and the
  current uplink needed 4 min 02 s, and 342 s in a revert, for BaseOS's 173 MB.
- **Ruling 2 (local change #23):** rsyslog_base's default ssldir is the AIO agent's /etc/puppetlabs/puppet/ssl when
  the aio_agent_version fact is present, and /var/lib/puppet/ssl otherwise. The override still wins. The lab Hiera
  binding is removed (48b06e9; master_fixtures reported CHANGED hiera, so per the script a new master snapshot is
  HQ's). Checks: base run with no override, rhel and override variants ALL_PASS. Reviews PASS (Phase 1 after a records
  round: review_class reads a row's check ids before the first colon, split at "and" and commas, so a parenthesis
  with a comma breaks it). Cutover row 10 stays.
- **Ruling 1 (local change #22):** deleteStateOnFileMove removed. Ubuntu 24.04 starts rsyslog with no configuration
  error, and an auth.log line reaches the TLS peer through imfile (the same run is ruling 2's end-to-end check with no
  override). Phase 5 backlog #15. Correction to the escalation's premise: on rhel9 the class installs
  rsyslog-gnutls, which upgrades rsyslog to 8.2604.0-4.el9_9.1, and that version accepts the parameter; only Ubuntu
  24.04's 8.2312 rejects it. Reviews PASS.
- **Reviews with no durations:** ssl_base PASS. ssl_nginx_domain's review was stopped by the sleep guard: the laptop
  was on battery at 24%, and the guard ran `lab_power.sh down` and aborted the run, leaving no verdict. The run
  resumes on mains power with ssl_nginx_domain, then nginx_base, backup_rsnapshot, user_base, user, openvpn_server,
  network_vpn, postfix_smtp_node, hashman_web, nginx_frontend and nginx_frontend_domain.

## 2026-11-24 — HQ rulings (resume on mains power), and the hyperv result
Verbatim:
1. First, fix the test isolation (tests never read the laptop's real battery or act on the real lab) and commit the
   DESIGN_DECISIONS entry.
2. Clock drift: follow your lead with an experiment on ubuntu2, which lab_vm.sh may modify. With it powered off, set its
   paravirtualization provider to hyperv, as gnome has; boot and measure its rate against NTP over 900 s. If the drift
   remains, try provider none and measure again. Also compare the `virtual` and `is_virtual` facts between gnome and
   the node, since no class may see a different platform after the change. Report the numbers.
   - If a provider fixes it: apply it to rhel9 and ubuntu2 yourself and take new baselines. Write out the exact
     commands for the master and the node for Salatiel, plus the new node baseline and master snapshot that follow,
     and stop for him.
   - If neither fixes it: stop and report.
3. Runs made on a drifting clock do not count as evidence, whatever their result, except gnome_lock_screen's, which ran
   on the one VM that keeps time. Re-run the rest of your duration list after the fix.
4. The reviews with no durations may continue (ssl_nginx_domain onward) whenever the experiment is not using the lab.
5. rhel9 on this uplink: before a block of rhel9 runs, refresh its baseline once so the reverts inside that block
   download almost nothing, and do the block within the metadata's 24 hours.
6. Master snapshot: take it with snapshot_master.sh after the clock change is settled, so one snapshot covers both
   changes.
7. Noted: only Ubuntu 24.04 rejects the rsyslog setting. The removal stands.

Carried out the same day:
- **Ruling 1:** feb9cd0 (the autouse isolation stubs the power supply and moves the battery log, guard pid and idle
  state into each test's tmp; full suite 750 passed) and c1a777c.
- **Ruling 2:** hyperv fixes the drift. ubuntu2 -11 ppm and rhel9 +7 ppm, against 4645 and 4656 ppm slow under kvm;
  gnome -3 ppm and the kvm node -4654 ppm in the same window. Facts unchanged (`virtual` virtualbox, `is_virtual`
  true). New baselines P8LAB_UBUNTU2_BASELINE_v3 and P8LAB_RHEL9_BASELINE_v3 (2ec8724), verified by real reverts.
  Salatiel's steps for the master and the node, with node baseline v5 and master snapshot v10 to follow, are in
  escalations/lab-clock.md (3c4f3e3). The run stops for him there; the lab is down (his step 1).
- **Ruling 3:** the runs made on the drifting clock no longer count as evidence: the 2026-11-24 author re-runs of
  firewall_secure, firewall_secure_extra, docker_container and sync, and every earlier sweep run of the duration list.
  gnome_lock_screen's 2026-11-24 run (on gnome) counts.
- **Ruling 4:** not used in this stretch, since the experiment held the lab the whole time. ssl_nginx_domain is next.
- **Not ruled, noted:** p8lab-kubuntu, p8lab-dc and p8lab-puppetserver still use kvm and were not measured.

## 2026-11-25 — The lab's paravirt provider is hyperv, enforced (HQ 2026-11-24 "experiment accepted")
Verbatim:
"HQ: experiment accepted; hyperv is the lab's paravirtualization provider from now on.
1. Salatiel has run steps 2 and 3 (node restored to v4, set to hyperv, P8NODE_BASELINE_GREEN_v5 taken without booting;
   master set to hyperv while powered off). Proceed with your steps 4 and 5.
2. Switch p8lab-kubuntu, p8lab-dc and p8lab-puppetserver the same way, with new baselines, and measure each once.
3. Make it stick: lab_vm.sh sets the provider on every new clone, the inventory records it, and a revert fails if a VM
   is not on it. Tests. Record the cause and the fix in DESIGN_DECISIONS.
4. Then, in this order: the reviews with no durations; the duration list re-run by author and reviewer; the rhel9 block
   within its baseline's 24 hours; the filesystem_apt local change; the final approval report, where you stop for
   Salatiel."

- **Cause:** under VirtualBox's `default` paravirt provider (effective kvm on this Linux host) every lab guest's clock
  ran at a rate ntpd and timesyncd could not follow: 2.45% fast before the laptop's cold boot, 4645-4659 ppm slow after
  it (SNTP over 900 s: master, node, rhel9, ubuntu2; escalations/lab-clock.md). The provider was the one
  difference: gnome, created with hyperv, kept time in every window (-3 and -0 ppm). node_base's
  `ntp-keeps-the-time` failed on it, and every timed run on those clocks (sweep durations, timeouts) measured a wrong
  rate.
- **Fix:** every lab VM runs on paravirt provider hyperv. Measured over 900 s: ubuntu2 -11 ppm, rhel9 +7 ppm (2ec8724);
  on 2026-11-25 (on AC, 03:53-04:09Z) the master -4, the node -5, kubuntu -8, dc -5 and puppetserver -1 ppm, each
  within its bound of about +-200 to 220 ppm. The facts classes read are unchanged (`virtual` virtualbox,
  `is_virtual` true).
- **Baselines:** the provider is a VM setting a snapshot carries, so a restore of an older snapshot brings kvm back.
  New baselines carry it: P8NODE_BASELINE_GREEN_v5 (Salatiel, 4735218), P8LAB_UBUNTU2_BASELINE_v3,
  P8LAB_RHEL9_BASELINE_v3, P8LAB_KUBUNTU_BASELINE_v2, P8LAB_DC_BASELINE_v2, P8LAB_PUPPETSERVER_BASELINE_v2; the master
  was set while powered off (Salatiel) and P8MASTER_BASELINE_GREEN_v10 follows (ruling 6 of the resume).
- **Enforcement (8d5ca2f):** nodes.yml `paravirt_provider: hyperv` is the single source (nodes.py validates it is a
  real provider other than `default`, prints it with `provider`, exports NODE_PARAVIRT). lab_vm.sh sets it on every
  clone and refuses another on modify. revert_node.sh reads the restored VM's effective provider and fails before boot
  if it differs. lab_power.sh up refuses a master that is not on it (its settings are Salatiel's). Tests for each.
- **Step 5's finer test:** node_base's `ntp-keeps-the-time` passes (results/node_base/20261125T041119Z-author). That
  run's rhel variant did not apply (a subscription-manager guard exceeded Puppet's exec timeout; 10.6 s by hand) and is
  re-run in the rhel9 block.
- **rhel9 metadata, measured:** after a restore dnf treats every repository as expired and checks each one upstream.
  The 2026-11-25 reverts downloaded 138 MB in 155 s, 9 h after the v3 refresh: AppStream had new metadata (published
  2026-11-24 21:08 WET), while BaseOS and openvox8 were reused. A refresh therefore saves the download only until Red
  Hat publishes AppStream again; the rhel9 block refreshes its baseline just before it starts (HQ ruling 5).
- **Measurement note:** two five-VM runs lost their results because they were written to /dev/shm. The VMs run
  systemd-logind's default RemoveIPC=yes, which deletes a user's /dev/shm files when the user's last process exits:
  here the measurement itself, at the moment it wrote them (/dev/shm's mtime changed at 03:39:07-23Z on all five, the
  runs' end; no VM rebooted). The 2026-11-24 20:33Z run was also cut by the sleep guard (lab down at 01:42Z, battery
  24%). Results now go to /var/tmp.

## 2026-11-26 — HQ 2026-11-24 item 4 carried out; the final approval report; stopped for Salatiel
- **4a, reviews with no durations:** the 11 sets pass: ssl_nginx_domain, nginx_base, backup_rsnapshot, user_base,
  user, openvpn_server (its ruled compression finding reproduced), network_vpn, postfix_smtp_node, hashman_web,
  nginx_frontend, nginx_frontend_domain. Eight needed corrections of the swept set, none past round 2. Every correction
  was a purpose gap the reviewer found: an outcome claimed but tested as rule text, a row left uncovered for a reason
  the lab disproves, or a parameter production sets with no check. The lab Hiera fixture gives p8lab-rhel9 non-default
  postfix_smtp_node per-node values (3a02162).
- **4b, the duration list on hyperv clocks:** node_base, ssh_secure, firewall_secure, firewall_secure_extra (its ruled
  RST finding reproduced), docker_container (correction 3, the last), sync and sysmon_base re-run by author and
  reviewer, all PASS; gnome_lock_screen's 2026-11-24 run counted and its review PASS. Variant runs have no peer, so
  the firewall sets' strict and anti-DDoS variants are tested from a network namespace on the node behind a veth pair
  (RFC 5737 addresses).
- **4c, the rhel9 block:** no block was left. It held the three rhel variants that failed on the environment (node_base,
  ssh_secure, sysmon_base), and all three re-ran in 4b: node_base and ssh_secure inside v3's 24 h window,
  sysmon_base's author and reviewer runs after it (from about 21:05Z, past 19:27Z; its revert downloaded 327668172
  bytes in 334.857 s). A refresh just before them would have been the ruling's order; no baseline was refreshed.
- **4d, filesystem_apt:** local change #24 (a custom apt_surface_list joined with spaces), Phase 1 and Phase 3 PASS.
  The first Phase 1 review failed on records only: review_class.py read a local change's after-check from the base
  run, so a check that runs in a variant could not be found; fixed with tests (66e621d). A new item, escalated (OPEN,
  environment): the dist-upgrade check's action cannot finish within phase3's 600 s cap on this uplink (986 MB
  pending on the node baseline); options in escalations/filesystem_apt.behaviour.md.
- **Measured on the way:** dnf after a rhel9 restore treats every repository as expired and re-downloads what Red Hat
  has published since the refresh (138 MB at 9 h, 327 MB at 26 h).
- **Reviewers' minor notes, not gaps (for the report's reader):** backup_rsnapshot's daily-backup-executes mutates text
  omits that rsnapshot creates its snapshot_root; user_base's locked variant does not assert group p8testuser still
  exists when the primary group is users; nginx_frontend's server_monitoring_create default (no monitoring server) is
  untested, production keeps it; firewall_secure's ssh_port is untested at a non-default value, no production
  statement sets it.
- **Housekeeping:** escalations/sweep.md marked closed (ruled 2026-11-23, carried out).
- **4e:** approval_report.md regenerated: 90 done (89 reviewer-verified, 1 owner-validated), behaviour 86 pass,
  3 findings (filesystem_apt's timeout, open for HQ; firewall_secure_extra's RST limit and openvpn_server's compression,
  both ruled), 1 deferred (letsencrypt_certificate, a stand-in); 84 open rows in 61 classes; 24 local changes in 19
  classes; 7 stand-ins. The run stops here for Salatiel; the lab is down.

## 2026-11-26 — Test-suite design note written (ruling F); stopped for HQ review
Salatiel, at the approval-report stop: write the test-suite design note now, Phase 1 not yet approved; the rename
stays untouched. The note is `.codex_state/test_suite_design.md` (a proposal, nothing built): the suite moves to
`spec/behaviour/` with its own runner (any disposable node over ssh, a provider hook for fresh nodes, agent or local
apply, the gate moved in), probes read runner variables instead of lab names (which also shrinks the rename), JUnit
kept, and the engine keeps its lab provider, records and baseline checks around the public runner after a sameness
proof. Five open questions for HQ (location, committing fake-only fixtures, local apply, names, derived_from in
public). The drafted observations moved into its appendix. The run stops for HQ review; the lab is down.

## 2026-11-26 — HQ review of design note F: approved, with rulings
Verbatim:
"HQ review of design note F: approved, with these rulings.
1. Location: spec/behaviour/. spec/acceptance/ is where the Puppet community's standard acceptance tools look, and this
   suite is not one of them.
2. Fixtures: fake-only params fixtures may be committed inside the suite. This is the one exception to "never commit
   params", enforced by the fake-values check in the pre-commit hook. Real or lab-specific values stay outside git.
3. puppet apply: allowed as the public default only for sets shown to give the same result as the agent path. Measure
   every set. A set that needs a Puppet server (file mounts, server facts, anything apply cannot do) declares it and is
   skipped in apply mode with a clear message. The server path stays the engine's gate of record.
4. Names: runner variables get neutral names with no P8_ prefix. The suite is built under the current module name and
   renamed with everything else by the rename script.
5. derived_from: becomes optional provenance that the public validator ignores. The engine keeps validating it against
   the pinned baseline while the migration lasts. The public validator requires the purpose and outcomes table.
6. Moving the sets must be provably neutral: for every set whose probes change (addresses, hostnames and paths becoming
   variables), the probes rendered with the lab's values must be byte-identical to the old ones. Build that check; sets
   that pass it are not stale.
7. The engine's switch to the public runner needs a sample that covers every probe helper, every node kind, a
   second-node set, a mutating probe, the desktop session and the browser flow.
8. The guide is written for an outside contributor: nothing in spec/behaviour/ refers to .codex_state, the advisor or
   Codex.
9. filesystem_apt timeout: option C now. Option A (a fresh node baseline) is done just before the rename's full
   re-verification, so that pass runs on an up-to-date machine.
10. Order: build the suite now (items 1–8), then stop for HQ with the neutrality and sample results. The rename follows,
    and its full re-verification runs on the public runner. Phase 1 approval is separate and stays with Salatiel."

## 2026-11-26 — Behaviour suite, steps 1-4: the sets moved to spec/behaviour/checks, neutrally (HQ review of design note F)
- **Built so far:** spec/behaviour/lib (placeholders {{NAME}}, {{NAME|re}}, {{NAME+N}}, {{NAME:arg}}; probe rules and
  verdicts; the public validator: purpose and outcomes required, derived_from ignored as provenance, ruling 5),
  spec/behaviour/kinds.yml (each node kind by OS, capabilities and the tooling it provides), suite_check.py in the
  pre-commit hook (no lab value, no engine reference, fake-only params fixtures; rulings 2 and 8), and the engine's
  converter behaviour_move.py (57e3f2e, 60b6ab6, 8c48593).
- **The move (ruling 6):** all 90 sets now live in spec/behaviour/checks as templates. Their machines and site paths are
  placeholders by role in what runs (NODE_NAME, NODE_ADDR, PEER_ADDR, SERVER_NAME, CONTROLLER_ADDR, LOCALDIR, ...)
  and by kind in prose ({{NODE:rhel9}}); the runner variable P8_PEER_ADDR is PEER_ADDR (ruling 4). Each set gained an
  `apply:` block: the catalog the harness builds for it from the plan, per OS family, with its node kind, node fixture
  and expected run-2 events, so a runner without the plan can build it. The neutrality check renders each template with
  the lab's values (each run's own node and peer) and names PEER_ADDR back: all 90 equal their old files, every string
  byte for byte, with no lab value left. `behaviour_move.py verify` re-proves it against the old files as git holds
  them, and a test runs it. moved.json ties each new file to its old identity, so phase3.reviewed_as_is keeps every
  review valid: behaviour state unchanged (86 pass, 3 finding, 1 deferred), approval_report.md regenerates identical.
- **The engine reads the public sets:** phase3.load_set renders the template with the lab's values (behaviour_move.
  lab_view) and leaves the `apply` block to the harness; it runs exactly the old probes. Results and reviews stay in
  .codex_state/checks/{results,reviews}; each set's comments (its authoring history) moved to
  .codex_state/checks/notes/<class>.md. CLAUDE.md, the migrate-next skill and the reviewer agent name the new path.
- **Ruling 8, as read:** the sets no longer name .codex_state, the advisor, Codex, or an engine file. The prose cites the
  engine's records and tools (phase3.py 56 times, the fleet usage count, nodes.yml, escalation files, ...) as
  {{SITE:<record>}} placeholders, which render back exactly for the engine and which a runner never needs. The generic
  word "plan" and references to HQ rulings stay in the prose. Reported to HQ at the stop.
- **Caught on the way:** a lab name or address written escaped (`\Apuppet8node`, `192\.168\.56\.20` inside a probe's
  grep pattern) first escaped the converter; the leftover check and suite_check.py found both, and the converter now
  handles escaped forms in every executed string.

## 2026-11-27 — Behaviour suite, steps 5-8: fixtures, the public runner, the engine's switch sample, local apply measured (HQ review of design note F)
- **Fixtures (rulings 2, 6):** the lab's params directory stays the harness's source of record; the suite's copies in
  spec/behaviour/fixtures are derived from it (fixtures_move.py) and proven neutral like the sets: each template,
  rendered with the lab's values of every run that uses it, equals the local file. A lab value becomes a role
  placeholder only where the role names the same machine in every such run. Files that are not plainly fake stay
  operator-supplied (`--params`). Node fixtures move with their Puppet code neutral; their comments (the engine's
  history) stay with the engine's copy.
- **The public runner (rulings 3, 7, 8):** spec/behaviour/run. Fresh nodes from a provider command, or given once and
  marked; agent, local (`puppet apply`) or command apply modes; JSON and JUnit. Its gate is gate v2's plus two rules:
  a run that logged an `Error:` line fails (Puppet exits 0 when an exec's check times out: escalation
  harness-gate-run2-errors.md), and changed resources are read from Puppet's last-run report, so a change no log line
  shows still counts (seen: run 2 exiting 2 with no change line under local apply).
- **The manifest is the harness's:** manifest_compare.py builds both, offline, for every run; 146 of 146 equal. It found
  three converter faults first (a base define's title, the plan's per-OS-family bases, params lookup precedence), and the
  measurement found a fourth (the expected run-2 events of the whole catalog, as the harness allows them).
- **The engine's switch (ruling 7):** behaviour_lab.py gives the public runner the lab: a fresh node is a reverted one
  under the lab lock; the apply hook runs the gate-v2 harness only after checking it renders exactly the runner's
  manifest, so the engine's gate of record is unchanged. Sample: 7 sets, 9 runs, identical to the engine check for check.
- **Local apply (ruling 3):** measured on every set (behaviour_sample.py measure). A set local apply cannot run declares
  `apply.requires: [server]` with `requires_why` (the validator requires the reason). Its engine view is unchanged, and a
  moved set's identity is also its engine view (phase3.view_sha, recorded in moved.json), so such a declaration keeps the
  set's reviews. Result: 89 sets measured, 65 identical to the engine check for check; 23 declare a server, each one
  differing under local apply for the reason it gives (16 take files from puppet:///extra_files, 7 depend on the agent:
  its cached catalog, its state files, its daemon, $server_facts, or another machine using the node as its server);
  filesystem_yum is unmeasured (its full dnf update exceeds the check's 600 s on the slow uplink). A set is declared
  only on a measured difference with its cause read from the run, never on a guess.
- **Lab uplink:** from about 09:30 the laptop's uplink fell to 9.5 kB/s (later 100-180 kB/s). Reverts refresh apt and
  dnf, so at the low point every run failed in its revert; at 100-180 kB/s they work. A degraded uplink is an
  environment failure: the run is repeated, never judged.
- **Master outage (2026-11-26/27):** the sleep guard powered the master off cleanly at 19:47 (battery at the power
  cut); a later boot was cut when the laptop's battery died, which left an ext4 error the initramfs fsck would not
  repair. Salatiel ran the manual fsck; no restore. The damaged directory was /tmp/snap-private-tmp; five orphans in
  /lost+found; packages, CA and modules verified. The laptop's /tmp went with the reboot: anything a run needs after a
  reboot belongs in the repo or the state directory, not in /tmp.

## 2026-11-27 — Correction to the entry above (behaviour suite, steps 5-8)
- The split of the 23 sets that declare a server was miscounted: 15 take files from puppet:///extra_files (not 16) and
  8 depend on the agent or the server otherwise (not 7: dns_client, firewall_addon_hosting, hashman_base,
  node_base_desktop, node_base_domain_desktop, packages_base, rsyslog_base, sysmon_base). Counted from the sets'
  requires_why; the totals (89 measured, 65 identical, 23 declared, 1 unmeasured) stand.

## 2026-11-27 — HQ review of the behaviour suite: accepted, with rulings (the rename may start)
Verbatim:
"HQ review of the behaviour suite: accepted. Both proofs hold (90 of 90 sets neutral; the sample identical on the new
runner). The rename may start. Rulings:
1. Logged errors (your escalation): option A. A run that logs an error line fails, in gate v2 as in the public runner.
   Gate v2 also counts changes from Puppet's last-run report. The two gates must never differ; after the switch below
   they are one code path.
2. Engine switch: the engine now runs behaviour checks through the public runner, with the lab as its provider.
3. Wording (your item 2): accepted for now. Add to the documentation list: before the module is promoted, one pass over
   spec/behaviour replaces internal terms such as "HQ ruling" with neutral ones.
4. Lab power: the lab runs on mains only. `lab up` refuses on battery, and when mains is lost the guard brings the lab
   down after a two-minute grace, whatever the charge. Tests. (Salatiel may veto this line.)
5. Scratch: the turn-end hook lists scratch files newer than the last commit; commit them to drafts or discard them
   before you stop.
6. Slow uplink: build a small package cache as its own never-reverted lab VM (not on the master, whose disk is too
   small), and point the Ubuntu nodes' apt at it with a direct fallback. Verify on three package-heavy classes that
   results are unchanged. If any class behaves differently because of the proxy, drop it and report.
7. Fresh node baseline (option A), taken once, including the cache setting if item 6 holds. Hand Salatiel any command
   your settings do not allow.
8. Rename, per the approved plan and its amendments: tag `pre-rename` first (Phase 1 approval is still Salatiel's, so
   not phase1-complete); every variant, including paths and unit and instance names; rename_check over the whole tree;
   the inventory of node-visible names for the cutover; consumer conversion scripts tested on synthetic fixtures only.
9. Re-verification after the rename, on the public runner, every class on its node kinds: Phase 1 harness and the
   behaviour set. The reviewer confirms for every class that its diff is rename-only and its runs are green, and
   independently re-runs every class whose node-visible names changed plus a random 15% of the rest.
10. Failures are escalated per class and the pass continues. Stop for HQ when the pass is complete."
- Item 3's documentation-list entry: before the module is promoted, one pass over spec/behaviour replaces internal
  terms ("HQ ruling", "the plan", batch references) with neutral ones.
- Salatiel passed the rulings on without vetoing item 4.

## 2026-11-27 — HQ review of the behaviour suite, items 1-5 done; the rename's tooling built and tested before it is applied
- **One gate (ruling 1):** spec/behaviour/lib/behaviour/gate.py is the only apply gate; the public runner imports it and
  test_class.sh calls it (`python3 -m behaviour.gate`). An `Error:` line in either run fails; run 2's changes are read
  from the last-run report on every run (the harness fails closed when it cannot read it); an event is any change line
  either gate counted before (their union: nothing loosens); only the plan's expected_run2_events may remain. 6ceb826.
- **The engine through the public runner (ruling 2):** phase3.py run keeps what is the engine's (derived_from against
  the pinned baseline, the plan, the lab lock, the result envelope) and hands the run to spec/behaviour/run in command
  mode with the lab as its provider (behaviour_lab.py). The engine's own run code is gone. Validation refuses a set
  whose apply.node is not the plan's kind (all 90 agree). 2bd0899.
- **Mains only (ruling 4):** lab_power.sh up refuses on battery; the guard brings the lab down after 120 s on battery
  in a row, whatever the charge. e99ca26. **Scratch (ruling 5):** a Stop hook blocks a turn's end once while scratch
  files newer than the last commit exist. dcd1366. **Documentation list (ruling 3):** a pre-promotion section. 529cba7.
- **The module's name has one source (rename piece A):** metadata.json, through module_name.py, for every engine tool
  and the public suite. History keeps the old name, so searches of commit subjects accept either. Comparisons with the
  pinned baseline read it under the current name (baseline.git_show_current: drift, DIFF A, pregate's verbatim and
  identical checks); derived_from keeps the raw baseline, which it quotes. The lab's local directory is
  `/opt/<the name, hyphenated>`, so it follows the name. 305685e.
- **The rename's tooling (pieces B, C, E):** rename_module.py applies rules/rename_scope.txt (history, sources and the
  sets' derived_from kept as written; one declared extra change, metadata.json's stale version to the baseline's
  0.9.10, as the approved plan says); rename_check.py proves the result on its own (each changed line is its old line
  renamed; the sets' YAML renamed outside derived_from, identical inside; excluded files byte-identical; no old form
  left). A trial on a clone: 198 files, 851 lines, PASS, and FAIL for each tampering tried. convert_consumers.py
  converts and checks a consumer tree at the cutover (synthetic fixtures only). f83ff7a.
- **The node-visible inventory (piece D):** documentation_list.md, "The rename at the cutover": class names in
  catalogs and reports; the OpenVPN server instance named after the module (the old one keeps running on the port);
  nginx's conf.d file and MySQL's zz- file (the old file stays and is still read); the local directory and its data;
  Hashman's generated declarations; the Hiera keys (a missed key silently falls back to the default); the node
  definitions.
- **The reviewer's rename mode (ruling 9):** a fifth reviewer form, `<class> --rename`, which ruling 9 calls for.
  rename_review.py: rename_only, reverified (green and identical check for check to the last reviewed run), and a
  re-run by the reviewer for every class whose node-visible names change plus 15% of the rest, drawn with the rename
  commit as the seed (a trial: 24 + 10 classes).
- **Item 6 (the package cache):** p8lab-cache cloned and apt-cacher-ng installed; its host keys were regenerated before
  the new key was read over the verified session (sshd reads them per connection), so the key it now presents waits
  for Salatiel's console comparison (first_contact's documented fallback) before anything trusts it. Lesson: generate
  new host keys beside the old ones, read them, then move them into place, in one session.

## 2026-11-27 — The rename applied; the package cache holds; the fresh node baseline waits for its snapshot
- **The rename (ruling 8):** tag `pre-rename` = 8c351e9 (pushed; not phase1-complete). Running the suite on the
  renamed tree first found what the scope had missed (the move proofs' tests, the consumer conversion) and two tools
  that had to read their records under either name (the fixtures' proof, the record tests' clone); fixed in two
  tooling-only commits after the tag (f21b9b6), no class file or set changed. The tag was not moved: the rename commit
  is proved against its parent instead. `P2: rename module to infra_populi` (a2c25ee): 176 files, rename_check PASS
  over 696, full suite passed before and in the hook; order regenerated (aa1c187), the generator counting the rename
  like a record commit (it is proved by rename_check and judged per class by the reviewer's rename mode).
- **The lab under the new name:** the master's Hiera local directory /opt/infra-populi (backup of common.yaml kept on
  the master), the fixture keys rewritten by master_fixtures.sh (it reported CHANGED: HQ's rule asks for a new master
  snapshot), the module directory infra_populi only; the operator's params converted (backup params.pre-rename).
  filesystem_lib64 GREEN under the new name.
- **The package cache (ruling 6) holds:** p8lab-cache2, nodes.yml `services`. packages_base (4 variants), node_base (3)
  and mariadb_server through it: identical to their reviewed runs check for check. A revert with a warm cache took
  24.6 s instead of 45-53 s.
- **A defect found by that check:** the harness handed the runs' outputs to the shared gate in environment variables;
  node_base's run 1 exceeds the 128 KiB a variable may hold, so the gate got no input and the harness failed closed.
  Outputs now go through files (6b93b55, test with a 200 kB run). No recorded GREEN was affected (the gate was new).
- **The fresh node baseline (ruling 7, option A):** the node reverted to v5, every package upgraded through the cache
  (openvox-agent held at 8.24.2, the master's agent version; kernel 6.8.0-151), the cache setting in place, timers and
  agent still disabled, GRUB_RECORDFAIL_TIMEOUT=2 kept, rebooted once on the new kernel, cleaned, powered off. Taking
  the snapshot P8NODE_BASELINE_GREEN_v6 is a command these settings deny: handed to Salatiel. Until it is taken
  nothing may revert the node. Then nodes.yml names v6, the clean-node inventory is refreshed, and the re-verification
  (ruling 9) starts.
- **First contact, a lesson:** generate a clone's new host keys beside the old ones, read them over the verified
  session, and move them into place only in the next one (sshd reads its keys per connection). p8lab-cache, whose
  keys changed before they were read, is powered off for Salatiel to delete.

## 2026-11-27 — HQ: rename accepted; changes before the re-verification; after it (Salatiel reviewed the approval report)
Verbatim:
"HQ: rename accepted (a2c25ee; rename_check and the full suite pass). Salatiel has taken P8NODE_BASELINE_GREEN_v6. Take
the master snapshot now with snapshot_master.sh, since the rename changed the master's fixtures.
Salatiel reviewed the approval report with HQ. Before the re-verification starts, make these changes, so every class
is verified once:
1. Stale open rows: about 27 rows give as their reason a capability the runner now has (more than one params fixture
   per set, a second node kind, a desktop session). For each: a RedHat branch becomes a check on rhel9; a variant
   production uses becomes a check; any other variant becomes an accepted gap. The validator rejects a row that names a
   capability the runner has; keep the list of capabilities in one place.
2. docker_container: registry login is used by 5 production node statements. Serve a private registry with
   credentials from the peer, and check a login and a pull of a private image.
3. openvpn_server: test the variant with compression off; production is heading there.
4. user_base, ecryptfs branch: company laptops use encrypted homes. Build a fixture user with an ecryptfs home on a
   desktop node and test the wrapped-passphrase branch with its ruled guard. Use the same fixture for hashman_base's
   ecryptfs row if it fits.
5. Key login: a clearly labelled throwaway test keypair may live in the suite's fixtures. Use it to prove that the
   pushed key logs in, for user and user_base.
6. Report accuracy: production counts follow the corrected rule (a conditional include counts only where it is turned
   on; RedHat-only classes say so). Name the class behind "89 verified of 90" and why.
7. Record Salatiel's decisions in the report (2026-11-27): the three findings accepted as known; all listed accepted
   gaps accepted, except compression off (item 3); stand-ins accepted for openvpn_server, network_vpn, openvpn_domain,
   openvpn_nm_connection, user_sysmon (to be tested on the monitoring server at cutover) and user_samba (to be tested
   against the client's Zentyal server when that client is migrated). Add both notes to the cutover list.
8. A change that does not pass within its correction rounds is recorded as an open row, and you move on.
Then item 9, the re-verification, as ruled. After it:
9. Reboot capability: a runner step that reboots the class's node and continues. Use it for network_dhcp,
   network_static, openvpn_server, network_vpn, puppet_boot_run and firewall_secure (rules back after boot).
10. letsencrypt_certificate: prepare the class side for a Let's Encrypt staging test (staging server through a
    fixture; the DNS token read from outside git). Salatiel will supply a delegated test zone and a token; wait for
    them.
11. Regenerate the approval report and stop for Salatiel's Phase 1 approval."

## 2026-11-27 — HQ after the rename: items 1-8 before the re-verification
- **Master snapshot:** P8MASTER_BASELINE_GREEN_v11 (201e06a), taken with snapshot_master.sh after the rename changed the
  master's fixtures.
- **Item 1 (stale open rows):** the runner's capabilities have one list, the suite's setfile.RUNNER_CAPABILITIES; both
  validators (the suite's and phase3's) refuse an open row whose `capability:` names one of them (tests in both). The
  rows that did: a RedHat branch is now a variant on rhel9 (caching_nameserver, hello_world_flask(+_common),
  ssl_nginx, ssl_postfix, user_sudoer); a variant production uses is a variant with checks (rsyslog_server custom,
  user_kde_lock_screen timing, letsencrypt_base hetzner, nginx_static_domain prod, backup plain, sftp_only open,
  ssl_postfix letsencrypt); any other variant is an accepted gap with evidence.
- **Runner additions:** a peer `setup` (run before the clean phase, its output in the record; a failure is the
  environment's) and `runs` (which runs get a fresh peer: a variant may use one); `{{FIXTURE_B64:<file>}}` names a file
  of spec/behaviour/fixtures/throwaway (labelled throwaway test material; suite_check refuses private key material
  anywhere else); a variant's own `node_fixture`, rendered after the set's (builder, runner, harness
  P8_NODE_FIXTURE_VARIANT, the lab's hook). Fix found by the engine's tests: the desktop session runs in the base run
  (it was tied to the peer flag, so a peerless session set skipped it).
- **Item 2 (docker registry):** the peer serves a registry with htpasswd credentials on 5000 and a private image built
  on the spot; the checks: the login is stored, the private image is pulled and runs, a pull without the login is
  refused. The lab daemon accepts the HTTP registry through a lab-only Hiera key (master_fixtures.sh:
  docker::extra_parameters --insecure-registry; only docker_container declares the docker class in the lab).
- **Item 3 (openvpn_server compression off):** variant nocomp with its own client connection checks.
- **Item 4 (ecryptfs):** `ecryptfs-setup-private` alone makes ~/Private, not the layout user_base writes to
  (/home/.ecryptfs/<user>/.ecryptfs): that is an encrypted home, as `adduser --encrypt-home` makes it
  (`--bootstrap`). Node fixture p8test_ecryptfs_home encrypts the fixture user's home that way with throwaway
  passphrases and leaves it at rest; the throwaway wrapped passphrase and Private.sig were made with the same
  passphrases (Private.sig is deterministic for a mount passphrase: two setups gave the same). user_base's ecryptfs
  variant on kubuntu: the pushed value and its decoding, the login password unwraps the mount passphrase (a wrong one
  does not: mismatch), the pushed passphrase opens the encrypted home (mounted read-only for the check), and an
  out-of-band change is repaired by the next agent run (the ruled guard). hashman_base: the same material through the
  CLI (setecryptfs) and printinfo's encrypted-home line (user_desktop, ignorekey true); the client must be a desktop
  (user_desktop runs KDE's tools as the user), so hashman_base's peer is now kubuntu, declared a second-node kind
  (nodes.yml, kinds.yml), its setup giving it the encrypted home and pamtester.
- **Item 5 (key login):** throwaway RSA keypair (user_base pushes keys as ssh-rsa); user and user_base push its public
  half; a check logs in with the private half to 127.0.0.1 and another key is refused.
- **Item 6 (report accuracy):** production machines follow the corrected rule (approval_report.production: node_base's
  switches count only where turned on, from fleet_variant_usage.md; the RedHat-only branch says so; the non-RedHat
  branch says "at most"). "89 verified of 90" was user_lock: its later `P8: migrate` commit 3731d97 changed only the
  tracker; the order generator now takes, as the reviewer does by HQ 2026-11-23 ruling 1, the newest migrate commit
  that changed a class file (test). 90 of 90.
- **Item 7:** Salatiel's decisions are in rules/salatiel_decisions.yml (append-only, dated); the report marks findings
  accepted as known, accepted gaps accepted (a gap added since is "for acceptance"), compression off not accepted, and
  the stand-ins accepted. Cutover rows 11 (user_sysmon) and 12 (user_samba) in the documentation list.
- **Item 8:** a change that does not pass within its correction rounds is recorded as an open row, and the pass moves
  on.
- **Lesson:** never edit a shell tool while a run executes it (bash reads scripts as it goes): editing test_class.sh
  during a trial crashed the harness after a green run 2 (ssl_postfix rhel, re-run).
- **Trials of the changed sets (2026-11-27/28, public runner, records in checks/public/harness):** every rhel variant
  passes (caching_nameserver, hello_world_flask, hello_world_flask_common, ssl_nginx, ssl_postfix, user_sudoer), and so
  do rsyslog_server custom, user_kde_lock_screen timing, sftp_only open, ssl_postfix letsencrypt, user (key login) and
  user_base (key login, ecryptfs). Three findings, each from a variant production uses or HQ asked for:
  - openvpn_server `compression => 'none'` (the class's documented way to turn compression off): puppet-openvpn 12.0.0
    writes the value as a line of its own, so the server reads `none` and refuses to start (`Options error:
    Unrecognized option ... infra_populi.conf:9: none (2.6.19)`). One clear fix (policy B, local change #25): 'none'
    leaves the directive out.
  - backup with several directories (the template says it accepts them): `FILETARGETDIRS=/etc/default /etc/skel` is an
    assignment for one command, so tar gets no target and exits 2. One clear fix (policy B, local change #26): quote it.
  - letsencrypt_base with the Hetzner providers: pip refuses to install the plugin into Ubuntu 24.04's externally
    managed Python (PEP 668); no apt package exists. Several designs: escalations/letsencrypt_base.behaviour.md.
  Authoring corrections: docker_container's registry image is tagged (with `latest`, docker::image re-pulls and
  restarts the container on every run, by the module's design, as the base fixture's `alpine` tag avoids);
  nginx_static_domain's prod probe collapses nginx -T's column spacing; hashman_base round 1 (the client's per-node
  Hiera data on the master-role server, the bin directory a desktop's base provides, the new user's creation mail).
- **The package cache's direct fallback:** the cache answered 503 "Network is unreachable" for every mirror in bursts
  of a few minutes (23:18, 23:23, 23:39, 00:03-00:05) while the laptop reached the archive; the node's detector only
  checks that the cache answers, so the revert's fallback mirror also went through it. revert_node.sh now retries
  directly (this run only, the detector says DIRECT) when a refresh through the cache fails, before the fallback
  mirror; REVERT_METRICS apt_proxy records it (tests). The bursts' cause is not established.
- **filesystem_apt's option A** (a fresh node baseline before the re-verification, ruled 2026-11-26) is v6.

## 2026-11-29 — Re-verification after the rename complete (HQ review of the behaviour suite, rulings 9-10; HQ 2026-11-27 item 9)
- **Author runs** (public runner, every set, 2026-11-28): 76 ALL_PASS, 6 FINDINGS, 5 APPLY_FAILED, 2 skipped (an author
  run after the rename already existed), 1 deferred. Follow-ups, each re-run: four RHEL variants (extra_packages_el,
  hello_world_flask, node_base, packages_base) failed when subscription-manager, the guard of extra_packages_el's
  codeready-builder exec, exceeded Puppet's 300 s exec timeout (the same command measured 7.6-8.1 s afterwards; the
  re-runs passed; cause not established); four authoring corrections (puppet_backup and sysmon_backup expect the
  quoted FILETARGETDIRS line of local change #26; sysmon_base's bandwidth line is `in 1 sec` or `in 2 sec` by the
  whole-second clock; filesystem_apt's update-list checks assumed pending updates v6 no longer has, so a mutating
  action now creates one). Still not passing: firewall_secure_extra (the finding accepted as known), filesystem_yum and
  letsencrypt_base (escalated).
- **Phase 3 reviews of the sets changed by items 1-8:** 29 of 30 PASS, the last after its correction rounds
  (hashman_base 3; nginx_frontend_mail 2; nginx_static, nginx_static_domain, node_base_desktop, postfix_smtp_base,
  user_base, user_desktop, user_desktop_sudoer, user_sudoer 1 each). letsencrypt_base's waits for the ruling on its
  finding.
- **Rename reviews, all 90 classes** (reviews/rename/): 87 PASS, 3 FAIL. Re-run by the reviewer: 34, the 24 classes
  whose node-visible names changed plus 10 drawn at random (15%); 56 judged on the diff and the author's run. The three
  FAILs, each escalated per class (ruling 10): filesystem_apt (the only difference is the ruled dist-upgrade item now
  passing on v6; recommendation: accept it), filesystem_yum (the full-update check still times out at 600 s on the rhel9
  baseline; recommendation: C now, then a fresh rhel9 baseline), letsencrypt_base (base run passes; the hetzner variant
  added by item 1 cannot install its plugin under PEP 668; options A-D, recommendation B).
- **Tool changes the re-verification needed (each with tests):** the phase 3 verdict judges node freshness per run
  (base and each variant), the peer only in the runs it serves (901d37b7, after docker_container's review failed with
  every run fresh); a composite no production node declares does not make a parameter production-used (d95d08c0,
  nginx_static_domain's review was INVALID on it); rename_review re-verifies a set changed after the rename on the
  checks both runs hold and its new checks by a phase 3 review PASS of the set as it stands (1ba7e21f).
- **Mistakes, so they are not repeated:** (1) twelve rename reviewers started in parallel; the lab lock refused eleven,
  and their 22 refused records (ENVIRONMENT_FAILED) were removed one by one: reviewers that run on the lab go one at a
  time, and the next starts only once no phase 3 run holds the lab. (2) A puppet_backup reviewer started while a run held
  the lab (stopped). (3) A commit and a run chained after a validation that came back INVALID (nginx_static_domain): the
  run must wait on a VALID validation. (4) A set edited after its author run went to review; a changed set needs a
  new author run first. (5) An estimated time range written into filesystem_yum's escalation, removed (ruling 3).

## 2026-11-29 — HQ 2026-11-27 items 9-10: the reboot step, the six classes rebooted; the staging test prepared
- **Item 9, the runner's reboot step (4a0886fd):** a set with `reboot: {why}` reboots its node after the applied phase
  (`systemctl reboot`, detached; the runner closes its shared ssh connection to the node), waits for a new boot id and a
  finished boot (`systemctl is-system-running --wait`, 600 s in all), then runs the checks marked `after_reboot: true`,
  read-only first, then mutating. On the clean node those checks run like any other (controls). The record's `reboot`
  holds both boot ids and the seconds; the run's own reboot keeps the node fresh (its end boot id must be the one the
  reboot produced); a node that does not come back is the environment's failure. The rule that the block and the marks
  need each other has one source (setfile.reboot_problems), called by the engine's validator too. The capability list
  names the reboot step (4eda435a), so an uncovered row lifted by it is refused.
- **The six classes, each ALL_PASS or its known finding, each reviewer-PASS with its own reboot** (node back after 18-30 s):
  puppet_boot_run (the unit ran during the boot, its agent run applied the catalog), network_static and network_dhcp
  (p8test0 up with its address, the route and the primary interface after boot), firewall_secure (the saved rules are
  loaded at boot, running equals saved; the agent service is disabled on the node, so the boot restored them),
  openvpn_server (bridge and server back, a new client connects; the compression finding unchanged, accepted as known),
  network_vpn (server, bridge, nameserver, forwarding and NAT back; a new client resolves and reaches the WAN masqueraded).
  The three uncovered rows that named the missing reboot are checks now.
- **Fixture rule for state a boot must find:** a test LAN or stand-in interface made for the running boot (a namespace and
  veth pair, a DHCP server) does not survive a reboot; a mutating setup check before the reboot writes a boot-time unit
  (DefaultDependencies=no, Before= and WantedBy=networking.service) that re-creates it, as a real interface is there at
  boot. It stands in only for the hardware; what the class configures is never re-created by it.
- **Item 10, letsencrypt_certificate's staging test, the class side (4f72bbde):** the lab Hiera sets
  `letsencrypt::config: {server: <Let's Encrypt's staging directory>}`, so every lab run that declares the letsencrypt
  class asks the staging CA, never production (verified by a lookup on the master); the token comes from a params
  fixture in the operator's directory at the `for/letsencrypt_certificate/` level (never committed); the request to
  Salatiel and the draft checks are in escalations/letsencrypt_certificate.staging.md (DigitalOcean recommended while
  the Hetzner plugin waits for letsencrypt_base's ruling). The set stays deferred until the material exists. Waiting.
- **Noted for the wording pass:** network_static's outcomes table has two texts ending in an unclosed "(local change"
  (the reviewer's cosmetic note, 20261129T073639Z); the mapping is right.

## 2026-11-30 — HQ rulings on the rename re-verification (2026-11-29): carried out; a false PASS found and fixed
Verbatim:
"HQ rulings on the rename re-verification:
1. filesystem_apt: accept as PASS. A check that failed only for a recorded environment reason and now passes on the new baseline is not a rename difference. Make the rename review treat that case as a pass when the earlier failure has a recorded environment ruling, and say so in the verdict.
2. filesystem_yum: record as environment-limited, then refresh the rhel9 baseline with its updates applied and re-run. Do the refresh in one sitting on mains power.
3. letsencrypt_base: option B. For the providers installed with pip, certbot and its plugin live together in one dedicated Python environment under the module's local tree, with pinned versions, and every certbot call the class makes (certonly, the renew cron, hooks) uses that environment's certbot. The apt path for DigitalOcean is unchanged. Checks on Ubuntu 24.04: certbot lists the plugin; the renew cron calls the right certbot; a second run is clean. Local change.
4. Master snapshot: take one when the lab is next up.
5. network_static's two unclosed outcome texts: fix them now; they appear in the report Salatiel is approving.
6. Then regenerate the approval report and stop. The staging test waits for Salatiel's zone and token."

Carried out:
- **Ruling 1 (478a5b40):** the record is rules/environment_rulings.yml, a single source: class, check, reason, ruling
  and escalation. rename_review.py leaves out a ruled check that failed before and passes after, with its action rc
  and mismatch rows. It also leaves out the run's outcome when that check alone moved it from FINDINGS to ALL_PASS.
  Only that direction is lifted. The evidence and the verdict line say so (`environment_lifted`). filesystem_apt:
  rename PASS with 1 environment-lifted check.
- **Ruling 2:** recorded in environment_rulings.yml. P8LAB_RHEL9_BASELINE_v4 (30644be2): v3 plus 335 packages in
  19 min 7 s, in one sitting on mains, RHEL 9.5 -> 9.9; openvox-agent held at 8.24.2, rebooted once. filesystem_yum's
  full update then finishes. The refresh exposed two purpose gaps, found by the reviewer:
  - the surface check held with every package current; its action now puts ca-certificates one version behind;
  - the script's report of what it updated was in no outcome. On dnf it was empty (the script filters `Updating`,
    dnf prints `Upgrading`). Local change #27 (84519683).
  Phase 1, Phase 3 and rename all PASS.
- **Ruling 3:** local change #28 (e591b95c). One virtual environment at <localdir>/certbot, built from
  files/letsencrypt/certbot-<provider>-requirements.txt: certbot 5.10.0, the plugin at 3.0.0 or 2.0.0, and every
  dependency pinned from a working install. The exec is guarded by `pip freeze --all` equalling the list. The module
  gets manage_install false and package_command set to that certbot. A new variant, hetzner-dns, covers the plugin
  at 2.0.0. Before: APPLY_FAILED; after: ALL_PASS. Phase 1, Phase 3 and rename all PASS. The re-verification after
  the rename is now 90 of 90 PASS.
- **Ruling 4:** P8MASTER_BASELINE_GREEN_v12 (f87184c5).
- **Ruling 5 (77502448), wider than asked:** the cause was YAML. An unquoted value followed by ` #` ends there.
  The same defect had cut 16 values in 9 sets since the sets were first written, and 6 of them appear in the report.
  All 16 were restored from their pre-move source, and both validators now refuse the pattern
  (setfile.comment_problems). Each of the nine sets was re-run and re-reviewed. firewall_secure_extra's reviews then
  raised three purpose gaps, closed in two rounds:
  - the internal_forward row became an accepted gap (no production use);
  - a new listed variant shows the acl bypassing the SSH limits;
  - the plain branch's accept-all ICMP got a check.
- **New for HQ:** ssh_secure (escalations/ssh_secure.behaviour.md). RHEL 9.9 ships OpenSSH 9.9p1, so the class's 9.2+
  idle timeouts (local change #8) now end idle sessions on RHEL too. The rhel variant's check and approval condition 3
  describe the old sshd. Options A-C; recommendation A.
- **A discovered false PASS, fixed:** the phase 3 verdict copied the base run's findings only. ssh_secure's variant-only
  finding was therefore persisted as none and its state read `pass`. The verdict now records variant findings; the
  state also reads them from the judged run; and the reproduction compares variant runs, which it did not before.
  Every class was scanned: ssh_secure is the only one affected.
- **Approval report:** it lists the environment-limited checks and names the rename passes with an environment-lifted
  check. Its class-row count no longer counts section headings (the last report said 91 for 90 classes).
- **Noted:** reviewer subagents poll with `pgrep -f "<pattern>"`, which matches its own shell. Twelve such loops ran
  for up to 23 h before they were found. A note in the reviewer's instructions would prevent it; HQ's call.
  rsyslog_client's set still says "RHEL 9.5", for the wording pass. The RHEL variants of classes not re-run since the
  refresh were verified on RHEL 9.5.

## 2026-12-01 — HQ rulings of 2026-11-30 carried out (standing false-PASS test, ssh_secure option A, the RedHat re-run on RHEL 9.9, the shared wait helper)

- **Ruling 1** (0f68c5b7): no class reads `pass` while its latest author or reviewer run has a failing check, in the base
  run or any variant (so on any node kind). The failing checks are an applied check that did not pass, a mismatch control
  that passed, and a clean-phase control that did not hold. A standing test reads the recorded runs independently of the
  state's code and is in the fast subset. **The same gap, wider (3d29cf29):** a run that ended before its checks could judge
  the class (APPLY_FAILED, ENVIRONMENT_FAILED, INVALID_SET) has no failing check, so three classes (extra_packages_el,
  hello_world_flask, packages_base) read `pass` on their earlier review while their re-run on the new baseline had not
  applied. Such a class now reads `incomplete` until it is run again; a second standing test reads the outcomes from the
  records and failed on exactly those three on the code before the change. Nothing showed those classes misbehaving: the
  runs stopped before any check (below).
- **Ruling 2** (ebfebcc9, 86ba2227): ssh_secure, option A. The rhel variant's check is now
  `on-redhat-an-idle-session-is-ended-after-the-interval`; the older-sshd case is an open uncovered row (`capability: a
  lab node with an sshd older than 9.2`), since no lab node has one. Approval condition 3 reads: enforced wherever sshd is
  9.2 or later (Ubuntu 24.04, OpenSSH 9.6p1; the lab's RHEL 9.9, OpenSSH 9.9p1), not on an older sshd. Evidence: author
  20261130T120553Z, reviewer 20261130T181229Z, review 20261130T182205Z PASS. The 2026-11-29 escalation section is closed.
- **Ruling 3:** every class with a RedHat run (19) ran by author and reviewer on P8LAB_RHEL9_BASELINE_v4; the three
  already on v4 (caching_nameserver, filesystem_yum, rsyslog_base) were not re-run. All 19 reviews PASS
  (last: user_sudoer, 20261201T020804Z); the 22 classes with a RedHat run all read `pass`. Wording that named RHEL 9.5 now names 9.9 (rsyslog_client: rsyslog 8.2604.0). Correction rounds,
  counted from 1 in this pass as for the sweep (HQ rulings for the resume, 2026-11-24, item 4):
  - rsyslog_client, two rounds. Round 1: the failover outcome was uncovered because "a variant run has no peer", false
    since peer.runs (2026-11-28); a `failover` variant now runs with the peer (first target pinned to a loopback address
    where nothing listens, the failover the peer, which receives the line), and the rhel variant forwards to the peer too.
    One authoring error inside it (RHEL's logger tags with its PID). Round 2: ssldir_override, which a production node
    sets, had no row; variant options now sets /etc/puppetlabs/puppet/./ssl and a check reads the catalog's sources and
    compares the copies, and the same variant sets port 10514 (production sets port) and checks every forwarding action
    renders it. Suite fixtures variants/failover (new), variants/rhelauth and variants/options changed, all neutral.
  - ssl_base, one round: the restart check drifted the key and the bundle together, so it held with either notify
    missing; now the key alone and the bundle alone each drift before their own node agent run (node_agent.after lists
    both).
  **Red Hat's services, not the classes, cost six RedHat runs** (all re-run to pass): three author applies whose guard
  `subscription-manager repos --list-enabled` exceeded Puppet's 300 s exec timeout (afterwards 7974-8287 ms, 3 calls on a
  fresh node), two rhel9 reverts whose dnf makecache failed, one reviewer apply whose dnf-makecache exec timed out. The
  rhel9 revert's dnf metadata refresh measured 210 s (morning) and 310 s (329 MB, afternoon).
- **Ruling 4** (6e0e2ba2): `.codex_state/tools/lab_wait.sh` is the reviewers' one shared wait helper. It waits on the
  lab lock's live holder, which every lab run takes, at most 540 s a call, and matches no process pattern. The reviewer
  instructions say why a hand-written `pgrep -f "<pattern>"` loop never ends.

## 2026-12-01 — HQ after reviewing the report's decision section with Salatiel (items 1-6)

- **Item 1:** the accepted gaps of firewall_secure_extra, hashman_base, hello_world_flask, letsencrypt_base,
  linux_policies_user, mariadb_server, mount_shares_desktop, mysql_db, nginx_frontend_mail, nginx_static,
  nginx_static_domain, node_base_desktop, postfix_smtp_base and rsyslog_server are recorded as accepted (Salatiel,
  2026-12-01) in rules/salatiel_decisions.yml, each with the parameter list the report showed.
- **Item 2:** production's users are declared by Hashman, not in node files. Hashman's generator
  (templates/hashman/libhashman/interface.py.erb, mk_info, the only place it writes a declaration) writes:
  user and user_sudoer: myname, myhash, mykey; user_desktop and user_desktop_sudoer: myname, myhash, ignorekey => true,
  myppsigs, myppwrapped.
  - user_desktop and user_desktop_sudoer (3b5d6ef8): a variant `hashman` with exactly those five parameters on an
    encrypted home (node fixture p8test_ecryptfs_home), checked through each define: the account, its name and the
    given hash (compared with `openssl passwd -6` of the test password; mismatch: a wrong one), no SSH key managed, the
    wrapped passphrase written and decoded, unwrapped by the login password (mismatch: a wrong one), opening the home.
    The accepted gap keeps only what Hashman never writes (screenlock_timeout_minutes, screenlock_grace_seconds,
    myhomemode, user_shell), again for acceptance; ignorekey, myppsigs and myppwrapped are recorded not accepted (now
    checked). Both PASS (user_desktop_sudoer after one round, below).
  - The same test on the other user-family rows: user, user_sudoer and user_base claim no accepted gap, and their
    Hashman-written parameters are checked (the name; the hash, with a password login or sudo with the password; the
    pushed key, with a key login in user and user_base); user
    and user_sudoer's fleet counts are undeterminable (the passwd/ layer is never read), and no row says production
    does not use them. The remaining user-family open rows are capability rows (user_kde_lock_screen,
    user_kde_lock_screen_common, user_samba, user_sysmon, and the compile-time empty-hash refusal in user and
    user_base), none resting on node files.
  - **Authoring correction, four sets (bda24d87; review 20261201T110445Z, derived_from):** the encrypted-home check said
    the passphrase goes to "a throwaway session keyring", but ecryptfs-add-passphrase adds both keys to root's user
    keyring, where they stayed after the run, and the /run/p8test-ecr files were not named. The action now unlinks
    both keys after the umount, the effect shows none left, and the mutates names what remains. The same text was in
    user_base, hashman_base and user_desktop, which had passed with it; all four re-run and re-reviewed: PASS.
- **Item 3:** both tested, nothing open.
  - user_base's ecryptfs branch (HQ 2026-11-27 item 4): variant ecryptfs on kubuntu with the encrypted-home fixture:
    the wrapped passphrase pushed 0600 and decoded, unwrapped by the login password (mismatch: a wrong one), opening
    the home, and an out-of-band change repaired by the next agent run (the ruled guard). Latest: author
    20261201T112910Z, reviewer 20261201T120829Z, review 20261201T121642Z PASS. hashman_base delivers the same material
    to its kubuntu client and opens the home there.
  - The key login (item 5): the throwaway RSA keypair; `the-pushed-key-logs-in` and `another-key-is-refused` in user
    (author 20261128T104156Z, reviewer 20261129T002227Z, review 20261129T002635Z) and in user_base (the runs above).
- **Item 4:** `fleet_variants.py variant <class> <param>` names only the class's own Enum values, with counts.
  letsencrypt_base provider: hetzner-cloud 1, hetzner 0, digitalocean 0 (other 0, not a literal 0). The staging plan
  (escalations/letsencrypt_certificate.staging.md) now asks for a test zone at Hetzner: letsencrypt_base provider
  hetzner-cloud (certbot-dns-hetzner 3.0.0, local change #28) and the define's provider hetzner (its Enum has no
  hetzner-cloud; the 3.0.0 plugin provides the dns-hetzner authenticator it asks for). The DigitalOcean recommendation
  of 2026-11-29, made while the Hetzner plugin could not be installed, is superseded.
- **Item 5:** the report's decision section has "Open rows by what would lift them": a table of the open rows by group
  (Salatiel's acceptance; a runner capability; a node kind or network the lab does not have; composing classes in one
  run; a lab service stand-in; a change in the class itself) with rows and classes, and each distinct lift with its
  count. A standing test keeps every open row in a named group.
- **Noted:** one fast-subset rejection (the commit of the two desktop author runs) whose failing test was not kept: my
  filter hid the hook's output, and the same commit passed when retried after the reviewer that had started alongside
  it finished. The reviewer for user_desktop was started while those result files were staged, against the
  clean-worktree rule; it judged committed sets only. Commit 2c99edfd's subject names HQ 2026-11-30 ruling 3 for a
  review done under HQ 2026-12-01 ruling 2 (a hard-coded helper text; not rewritten).

## 2026-12-01 — Salatiel approves Phase 1

- **Item 1, the approval:** Salatiel approved Phase 1 on 2026-12-01.
  - **Where it is recorded:** a `phase1_approved` block in rules/salatiel_decisions.yml. The approval report's summary
    shows it (approval_report.phase1_line).
  - **The one open item:** letsencrypt_certificate's staging test against Let's Encrypt staging. It waits on Salatiel's
    Hetzner test zone and API token (escalations/letsencrypt_certificate.staging.md).
  - **Accepted with the approval:** the four desktop parameters Hashman never writes, on user_desktop and
    user_desktop_sudoer: screenlock_timeout_minutes, screenlock_grace_seconds, myhomemode and user_shell.
  - **Still not accepted:** ignorekey, myppsigs and myppwrapped. Hashman writes them, and they are checked (variant
    hashman).
  - **The report:** accepted gaps 25 accepted, none for acceptance.
- **Item 2, the tags:**
  - `phase1-complete` is on the commit that records this entry.
  - `phase2-complete` is on the same commit. The rename is verified: 90 of 90 rename reviews PASS.
  - The consumers' conversions stay for the cutover.
  - The class code at the tags is the code of b9c089fe, the report Salatiel reviewed. Only records changed since.
- **Item 3, the Ubuntu 26.04 pass:** a plan only, in escalations/ubuntu-2604-plan.md, for HQ review. Nothing in it has
  been started.

## 2026-12-01 — HQ rulings on the Ubuntu 26.04 plan (escalations/ubuntu-2604-plan.md); Salatiel decided 1 and 3
1. **Version:** the newest OpenVox 8 with packages for 24.04, 26.04 and RHEL 9. Server 8.18.0 and agent 8.34.0 are
   approved if they are still the newest at install time; if not, the report says why. Existing nodes keep their
   agents. Cutover list row 13: one full suite run on the cutover's exact versions before go-live.
2. **Mirror:** first re-test Canonical's archive. If it answers, nothing changes. If not, switch to the kernel.org mirror
   in one place, at the lab's apt cache if it can do it, so node baselines and what the classes write stay as they are.
   Record it as an environment change, with how to revert it.
3. **Server kinds (server, puppetserver):** fresh builds from Ubuntu's 26.04 cloud image, not the ISO and not an
   upgrade; production servers come from Hetzner images.
   - Measure the image and what lab_vm.sh needs to create a VM from it. The create step gets the same guards and tests
     as clone.
   - If the cloud image does not work in VirtualBox, come back with measured alternatives.
   - Cutover list row 14: Hetzner's own 26.04 image is confirmed on the new master.
4. **Desktop kinds (kubuntu, gnome):** upgrade clones of the current baselines. Record the measured upgrade download.
5. **Policy B covers 26.04 fixes.** Each fix needs its before and after on 26.04, and the class's 24.04 set (and RHEL 9
   where it applies) must still pass afterwards. The crypt_r fallback is approved on those terms. Escalation
   conditions are unchanged.
6. **Peers stay on 24.04.**
7. **Run, then stop for HQ.** The steps, in order:
   1. the mirror;
   2. the master snapshot;
   3. the toolchain and its canary;
   4. the tool changes;
   5. the four 26.04 nodes, built and baselined;
   6. the 26.04 compile of all classes.

   Check disk space before building. A canary failure stops the run at once. Report the compile results and the
   measured sizes and times. The behaviour pass waits for HQ's go.

## 2026-12-02 — The lab's toolchain is OpenVox 8.18.0 / 8.34.0; its canary stopped the 26.04 run (HQ 2026-12-01, ruling 7)
- **Mirror (ruling 2):** Canonical's archive answered again. It is now served through Cloudflare (104.20.28.246,
  172.66.152.176) with good archive signatures, so nothing was changed.
- **The recorded toolchain change (ruling 1):** the master runs openvox-server 8.18.0 (was 8.11.0) and openvox-agent
  8.34.0 (was 8.24.2), with Java 21. These were the newest OpenVox 8 for 24.04, 26.04 and el9 at install time
  (2026-12-01T22:26Z).
  - Snapshot P8MASTER_BASELINE_GREEN_v13 was taken before it.
  - `/etc/default/puppetserver` keeps the lab's 1g heap.
  - The module list is unchanged and the types were regenerated.
  - The existing nodes keep their agents (8.24.2), and p8lab-puppetserver keeps its own openvox-server 8.11.0.
- **Lab facts superseded:**
  - "openvox-agent 8.24.2 / openvox-server 8.11.0 on the lab master" now reads openvox-agent 8.34.0 /
    openvox-server 8.18.0.
  - The nodes' agents stay at 8.24.2.
- **Tool changes:**
  - `lab_vm.sh create` and `first_contact.py --console` (e246ba0d).
  - The four 26.04 kinds are planned in nodes.yml.
  - test_lab_wait accepts one second over (06c554c3).
- **The canary:**
  - The composites and all 90 compiles, Debian and RedHat, are unchanged.
  - node_base's author and reviewer runs are ALL_PASS.
  - node_base's review FAILed on purpose: an outcome row is missing for node_base.pp:125-126, the RedHat restricted
    group. That gap predates the change.
  - The run stopped, as ruled. The evidence and the options for HQ are in escalations/toolchain-canary-2026-12-02.md.
- **The 26.04 cloud image:**
  - ubuntu-26.04-server-cloudimg-amd64.vmdk, release 20261108: 826,605,568 B, downloaded in 695.2 s.
  - Its sha256 matches SHA256SUMS, whose signature from the UEC Image Automatic Signing Key verified.
  - It is kept outside the repository.
  - No 26.04 VM has been built yet.

## 2026-12-02 — HQ rulings on the canary stop
1. **Option 2.** The toolchain stays (openvox-server 8.18.0 / agent 8.34.0); no rollback.
2. **node_base:** correction round 1 as proposed. The RedHat check probes the effect on the RHEL node (a user outside
   wheel is refused, a wheel member is not), not only the file mode. **Recorded as a false PASS of the coverage
   judgement** under the 2026-11-19 definition: the set was approved as covering the purpose with node_base.pp:125-126
   untested.
3. **Sweep, static, no lab.**
   - **The table:** for every class, each OS-conditional branch (family and release) in its manifests and templates,
     and whether a row of its set exercises it or an open row names it. Catalog differences between the families help.
   - **A standing input:** the branch list goes into the review tool's coverage step, so the reviewer is handed it and
     does not have to notice.
   - **Next:** the table goes to HQ. Corrections beyond node_base wait for HQ.
4. **26.04 behaviour runs, design constraints:**
   - **The reviewer rule is amended.** The reviewer is spawned with `<class> --phase3` and, optionally, `--platform
     <name>`. The name must be a platform defined in the lab's node file. Nothing else is passed, and no free text.
   - **Results are kept per platform.** A 26.04 run never overwrites 24.04 or RHEL 9 evidence. The approval report
     shows 26.04 as its own column.
   - **RHEL variants are not run in the 26.04 pass.** They show as "not run on this platform", never as pass.
   - **The public suite's rules still hold:** no lab values. It is built with tests, as part of this stage.
5. **The defaults report:** no reference is needed; the 90-class comparison is the canary. The 2026-12-01 report (48
   pass, 35 need parameters, 7 refusals) is the reference for the next toolchain change.
6. **The corrupt apt list on the master:** say when it was written, and whether it dates from the 2026-11-26 disk
   repair or from the archive outage. Run a package file verification on the master and report the result.
7. **Then the rest of ruling 7:** the other three canary classes, the four 26.04 nodes and the 26.04 compile. The same
   stop applies.

## 2026-12-02 — Rulings 3 and 4 built: the OS-branch list in the review, and per-platform runs
- **`os_branches.py` (ruling 3):** it lists every OS-family and OS-release branch of a class: `if`, `elsif`, `else`,
  `unless`, `case` and selectors that read an OS fact (`$facts['os'][...]`, the legacy `$::osfamily` and friends, and a
  local variable set from one), in its baseline manifest and its ERB/EPP templates, at the baseline's lines.
  - **Which node kinds take each arm:** evaluated from each kind's OS facts in nodes.yml (os_family, plus the new
    optional os_name, os_release and os_codename). A condition it cannot decide stays undecided, never taken.
  - **Coverage of each arm:**
    - *exercised*: a check runs on a node kind that takes the arm, and either its row's `from` or the check's own
      `derived_from` cites the arm's lines;
    - *named by an open row*: an `uncovered` row cites the arm and names its platform;
    - *deferred set*;
    - *taken on no lab node kind*;
    - otherwise *NOT COVERED*.
    A broad accepted-gap row does not name an arm: that is how node_base's 125-126 got past.
  - **Branches only in the current code** (local changes) are listed as such.
  - **Tests:** a regression test runs it on node_base's set before and after round 1. Before, 125-127 is NOT COVERED;
    after, it is exercised.
- **The standing input:**
  - `phase3.py spot` ends with the class's OS BRANCHES section, and `verdict` records the list with the review
    (`os_branches`).
  - The reviewer's coverage step (agents/reviewer.md, 2b) judges every arm and names each NOT COVERED arm in its
    purpose evidence.
- **Platforms (ruling 4):**
  - **Where they are defined:** nodes.yml `platforms`. ubuntu2404 is the default (the nodes' own kinds). ubuntu2604
    maps ubuntu, puppetserver, kubuntu and gnome to their 26.04 kinds. rhel9 is unmapped, so it is not run there.
    `nodes.py platforms` and `nodes.py platform NAME` read them, and validation refuses a bad map.
  - **The public runner:** `run --platform <name> --map <kind>=<kind>`.
    - A run's node is the mapped kind. The set's own kind still names it in probes, and the record carries `platform`
      and the node's `set_kind`.
    - A run whose kind has no map is NOT_RUN ("not run on this platform"); it adds nothing to the set's outcome.
    - A peer keeps its own kind.
    - It names no lab value (suite_check clean).
  - **The engine:** `phase3.py run|spot|verdict|state --platform <name>`. An undefined name is refused.
    - A platform's results and reviews live in `.codex_state/checks/platforms/<name>/`, so the default platform's are
      never touched.
    - The state reads `not-run` when no run of the set is on the platform, and otherwise names the runs not run there.
    - behaviour_lab passes the platform and its map, and the harness's `--node` for a base run on a stand-in kind.
  - **The reviewer rule:** `<class> --phase3 [--platform <name>]`, with nothing else (reviewer.md, CLAUDE.md, the
    skill).
  - **The approval report:** one column and one line per class for each other platform ("26.04"), and a summary
    count.
- **Not covered by the sweep:**
  - OS detection inside shipped scripts (files/sysmon/check_os_version.sh, files/sysmon/check_package_count.sh,
    files/user_kde_lock_screen/configure_lock_screen.sh, templates/apt/apt-check-updates-v2.sh.erb);
  - conditions on package-version facts (ssh_secure's `ssh_server_version_release`, local change #8).

## 2026-12-02 — The master's corrupt apt list, and its package file verification (HQ 2026-12-02 ruling 6)
- **When it was written:** not recoverable from the file. I removed it on 2026-12-01 at 22:26:33Z (journal, sudo).
  - Before removing it I listed it: `-rw-r--r-- root root 169663 Nov 16 11:17`. apt sets a list file's mtime to the
    server's Last-Modified, so this dates the archive's copy (2026-11-16), not the local write.
- **When it went bad**, from the master's journal and logs:
  - **2026-11-26 09:25-09:26:57Z:** unattended-upgrade installed security updates and then auto-removed the old
    kernels. Each step opens apt's cache after dpkg's status changed, which rebuilds it from every list file, this one
    included. It succeeded.
  - **2026-11-26 ~20:27Z:** the battery died during a boot (that boot's last journal entry is 20:26:54Z). Salatiel's
    manual fsck followed (DESIGN_DECISIONS 2026-11-26: "an ext4 error the initramfs fsck would not repair").
  - **2026-11-27 06:13:20Z:** unattended-upgrade found nothing to upgrade. The lists had not changed, so the cache was
    probably not rebuilt; this run says nothing either way.
  - **2026-11-27 22:27:15Z:** apt-daily (its first `apt-get update` since 2026-11-25 21:37Z) failed: "Encountered a
    section with no Package: header … Problem with MergeList …noble-security_multiverse_i18n_Translation-en". It is
    the first such error in the journal.
  - **No apt update ran between the two.** apt-daily ran at 2026-11-25 21:37Z and next at 2026-11-27 22:27Z.
- **So it dates from the 2026-11-26 disk incident, not from the archive outage.**
  - The file's content changed between the last clean parse (2026-11-26 09:26:57Z) and the first failure
    (2026-11-27 22:27:15Z), with nothing in that window writing it. The window holds the power cut and the fsck.
  - The archive outage began on 2026-12-01, after the first failure.
  - Besides, apt checks every fetched list against the signed InRelease before it replaces the old one. A bad fetch is
    rejected and never written.
  - The conclusion rests on the logs; the file itself is gone.
- **The verification:** `dpkg --verify` on the master: 760 packages, 55.2 s, 6 files differ from their packages.
  - **Four configuration files the lab changed on purpose:** /etc/default/puppetserver (the lab's 1g heap, kept at the
    toolchain change), the production environment's hiera.yaml, puppet.conf, and /etc/sudoers (mtime 2026-01-10, the
    lab's setup).
  - **Two data files damaged:** python-babel-localedata 2.10.3-3build1, locale-data/yue.dat and zu.dat. Compared with
    the same version's .deb, fetched with `apt-get download` into a temporary directory, removed afterwards:
    - yue.dat: 104,651 of 183,287 bytes differ, and 103,917 of those are zero on disk;
    - zu.dat: 61,191 of 180,882 bytes differ, and 44,535 of those are zero on disk.

    Zero-filled blocks are what an unclean shutdown leaves. Their ctime is still the install date (2026-01-10), so
    they cannot be dated. Only python3-babel depends on the package. Nothing of Puppet's is among the 6.
- **Found on the way: the master upgrades itself.** apt-daily-upgrade runs unattended-upgrades on the master (Ubuntu
  origins only: noble, noble-security, ESM); the nodes have it disabled.
  - The corrupt list blocked it from 2026-11-27 to 2026-12-01.
  - It caught up today at 14:09-14:11Z, right after `lab_power.sh up` and before today's runs: 32 packages, among them
    ca-certificates, git, jq, krb5, python3.12, rsync, rsyslog, libexpat1 and zip.
  - No OpenVox package was among them.
  - The canary's 90-class compile comparison and composites (2026-12-01) predate these upgrades.
- **Decisions for HQ:**
  - (a) reinstall python-babel-localedata on the master (`apt-get install --reinstall`), a recorded change;
  - (b) keep or disable unattended upgrades on the master.

## 2026-12-02 — HQ's canary rulings carried out; the canary stopped again on rsyslog_client
- **Ruling 2:** node_base, round 1, review PASS (20261202T161938Z).
  - Recorded as a false PASS of the coverage judgement: the set was approved with node_base.pp:125-126 untested.
  - Authoring lesson: setpriv keeps the caller's capabilities until its exec, so an execute-permission probe needs
    runuser.
- **Rulings 3 and 4:**
  - built (a3ff2bac);
  - the sweep for HQ is escalations/os-branch-sweep-2026-12-02.md;
  - no set beyond node_base was changed.
- **Ruling 5:** the 2026-12-01 `--defaults` report (48 pass, 35 need parameters, 7 refusals) is the reference for the
  next toolchain change.
- **Ruling 6:** the entry above.
- **Ruling 7:**
  - **Canary passes:** ssh_secure and hashman_base PASS.
  - **rsyslog_client's review FAILed on purpose (20261202T175157Z):** check_names and the port are rendered in the
    options variant, which has no peer, so they are not exercised. The set was approved on 2026-11-30 with that gap,
    which makes it a second false PASS of the coverage judgement.
  - The run stopped as ruled: escalations/toolchain-canary-2026-12-02.md, "Second stop".
  - The 26.04 nodes and the 26.04 compile are not started.
- **Facts superseded:**
  - "nodes.yml has no platforms" now reads: ubuntu2404 is the default platform and ubuntu2604 the 26.04 one.
  - The reviewer may be given `--platform <name>`.

## 2026-12-02 — HQ rulings on the second canary stop (HQ 2026-12-02 (2))
1. **The toolchain canary is passed:** identical compiles, and all four classes' author and reviewer runs pass on
   openvox-server 8.18.0 / agent 8.34.0. **Coverage failures are no longer canary stops.** A review FAIL on purpose
   coverage is handled by the run rule as any other (a discovered false PASS is recorded as such).
2. **rsyslog_client:** option 1, correction round 3 (the last of 3): the options variant gets the ubuntu2 peer listening
   on its port, a check that a line arrives under name checking on that port, and a mismatch control with a permitted
   peer the peer's certificate does not name.
3. **Option 2 as well, static, no lab: the parameter sweep.**
   - For every class, each parameter a variant sets, and whether a check shows its effect or only its rendering. The
     parameters production sets are marked.
   - The list becomes a standing input of the review's coverage step, like the branch list.
   - Gaps go into the table; they are not stops. The table goes to HQ before any correction.
4. **The reviews that passed node_base and rsyslog_client, and the ones that failed them:** say what differed (the set,
   the tool, the instructions); if the coverage step changed at a known date, say which verdicts predate it.
5. **The OS-branch sweep's decisions:**
   - nginx_static_domain: the RHEL variant is added now.
   - The five arms tested in effect without a citation (nginx_static_domain, nginx_frontend, nginx_frontend_domain,
     ssl_base, mariadb_server): the citations are added at each set's next run. No lab run for citations alone.
   - sysmon_base's unused `$packagename`: the Phase 5 backlog.
   - filesystem_apt's libopenscap8 arm: fixed in the 26.04 pass under policy B. The fix leaves releases before 24.04
     as they are: re-pointed production nodes may still be on 22.04.
   - The two arms no lab node takes (mariadb_server's 18.04 arm, sysmon_base's neither-family default): open rows that
     name the missing node kind.
   - Anything else among the escalation file's five decisions comes back to HQ.
6. **The master, recorded changes:** reinstall python-babel-localedata; disable unattended-upgrades as on the nodes;
   record the 2026-12-02 32-package upgrade. **From now on the master's packages change only in a recorded step with a
   snapshot.**
7. **The master, a wider check:** dpkg covers package files only. List the files written in the day before the
   2026-11-26 power cut and test them for zero-filled content; verify the r10k modules against their own checksums;
   check that the CA and certificate files parse. Report before any repair.
8. The bootstrap draft moves from the session scratch into `.codex_state/drafts/` (done: bootstrap2604.sh).
9. **Then** the four 26.04 nodes and the 26.04 compile, and stop for HQ with the parameter table.

**Not ruled, so it comes back (ruling 5's last line):** the sweep's decision 4 (Table B), whether a class whose
RedHat behaviour comes only from a dependency (postfix_smtp_base, nginx_frontend_mail, hashman_web, rsyslog_server)
needs its own rhel variant, or whether the dependency's set covers it.

## 2026-12-03 — The master: the wider check reported, then ruling 6's recorded changes (HQ 2026-12-02 (2) rulings 6, 7)
- **Ruling 7 first, read-only, reported before any repair** (escalations/master-integrity-2026-12-03.md, commit
  c4e89047):
  - **Files written in the day before the cut:** 34,548. The 34,222 package files all match dpkg. The 326 others parse
    or carry zeros by their format.
  - **lost+found:** 5 files fsck salvaged (caches, and one unidentified 1 KB file owned by puppet).
  - **Every file on the master** was also read: the two python-babel-localedata files are the only zeroed content.
  - **The modules:** the 27 Forge modules are identical to their published releases (21 spec/ files absent), and the
    deployed infra_populi equals the repository.
  - **The certificates:** the CA, the master's certificate and the system bundle parse and verify.
  - No repair beyond the ruled one was found.
- **Then ruling 6:**
  - **Snapshot:** P8MASTER_BASELINE_GREEN_v14, taken offline by snapshot_master.sh.
  - **Changes:** python-babel-localedata reinstalled at the same version (dpkg --verify clean for it). apt-daily.timer,
    apt-daily-upgrade.timer and unattended-upgrades.service disabled, as on puppet8node.
  - **The record:** the 2026-12-02 32-package upgrade, read from apt's history.log, and this step are in the new
    `.codex_state/lab/master_packages.md`.
- **The standing rule** (ruling 6, in CLAUDE.md): from now on the master's packages change only in a recorded step with a
  snapshot, entered there.

## 2026-12-03 — The parameter list in the review; rsyslog_client past its cap; the 26.04 nodes and compile; stopped for HQ
- **The parameter sweep (HQ 2026-12-02 (2) ruling 3):**
  - **`variant_params.py`** lists every parameter a run's params fixture sets (base and variants; a variant only where
    its value differs from the base run's), with the lines of the class that read it and production's count.
  - **It marks the checks of that run** citing those lines as effect, state or rendering (the probe's commands).
    Whole-file citations are shown apart, and a fixture value equal to the class's literal default is marked as such.
  - **The standing input:** `phase3.py spot` prints it after the OS branches, `verdict` records it (`variant_params`),
    and agents/reviewer.md's coverage step judges every parameter production sets whose effect no check of its run
    shows.
  - **Tests:** test_variant_params (26), including the regression. On rsyslog_client's set as approved on 2026-11-30,
    port and check_names in the options run are "rendering only".
  - **The table and the hand reading:** escalations/param-sweep-2026-12-03.md. 346 pairs: 240 effect shown, 36 state
    read only, 38 rendering only, 3 whole-file citation only, 17 NOT SHOWN, 11 the class default, 1 accepted gap. Of
    the 65 production-set pairs not shown in effect: 11 are citation gaps, 27 gaps the lab could test, 7 ruled stand-ins
    and 20 where the state is the effect. Not stops; corrections wait for HQ.
- **os_branches.py:** an arm no lab node kind takes is "named by an open row" when an open row cites it and is lifted
  by a node kind (HQ 2026-12-02 (2) ruling 5, the two untaken arms). Those rows, like the five arms' citations, are
  added at each set's next run: editing a set makes its review stale, and HQ ruled out lab runs for citations alone.
- **Ruling 4 answered** (in the sweep file):
  - **node_base** passed (2026-11-30) and failed (2026-12-02) on the same set file, tool, instructions and spawn line.
  - **rsyslog_client**'s passing and failing reviews also had the same set. Between them the coverage step gained the
    OS-branch list and the sentence on a run's params (a3ff2bac).
  - **86 of the 90 latest reviews predate that change.**
- **rsyslog_client, round 3 of 3:**
  - The options run now proves name checking and the port end to end. Author run 20261203T005222Z: ALL_PASS. Both
    reviewer runs passed base, options and failover.
  - **The review FAILed (20261203T015904Z)** on two counts:
    - The rhel variant could not be reverted. rhel9's `dnf makecache` failed while my two desktop release upgrades
      saturated the uplink: my concurrent load, an operator error.
    - A new purpose gap: the auth.log ruleset's failover action and failover under check_names are only rendered.
      No production statement sets failover.
  - Past its cap, it is escalated (escalations/rsyslog_client.cap-2026-12-03.md).
  - **Lesson, now a working rule:** no bandwidth-heavy lab work (release upgrades, large downloads) while a phase3 or
    reviewer run may revert rhel9. Pause or finish it first.
- **The 26.04 nodes and compile** (escalations/ubuntu-2604-build-2026-12-03.md):
  - **The server kinds** are built from the cloud image and active: P8LAB_UBUNTU2604_BASELINE_v1 and
    P8LAB_PUPPETSERVER2604_BASELINE_v1.
  - **The desktop kinds** are upgrade clones: P8LAB_KUBUNTU2604_BASELINE_v1 and P8LAB_GNOME2604_BASELINE_v1. 24.04
    updates first (about 1.33 GB each), then do-release-upgrade (3,035 and 2,175 MB).
  - **Cloning broke GRUB's recorded install device on both** (the source disk's id). It was fixed per clone. Kubuntu's
    conffile prompt was stopped and finished with the default.
  - **The compile:** 85 of 90 compile on 26.04 facts. The 5 failures are one missing node-keyed Hiera fixture. The real
    differences are filesystem_apt's libopenscap8 arm (ruled) and puppetlabs-ntp's missing 26.04 data (ntp instead of
    ntpsec; new, for HQ).
- **nginx_static_domain's RHEL variant (ruling 5):** author run 20261203T034133Z ALL_PASS; review 20261203T041338Z PASS.
  - The first attempt was refused by the lab lock: the master's clock had fallen behind after its kernel left the TSC
    under host load. The master was restarted through snapshot_master.sh (v15).
- **Operator errors, recorded:**
  - a node file written with a literal `\x27`, which left the production environment unparseable for about one minute;
  - the concurrent upgrades during a review (above).
- **The stop:** for HQ, with the parameter table (ruling 9). The lab is down.

## 2026-12-03 — The clock override closed (HQ 2026-12-03 ruling 1)
- **Which commands ran with the clock-check list emptied** (`P8_CLOCK_HOSTS=`, read from this session's transcript;
  no other session used it): two `lab_exec.sh puppet8master` commands, at 03:21:51Z and 03:21:59Z on 2026-12-03, while
  the master ran on acpi_pm and its clock was behind:
  1. a read: uptime, timedatectl, the timesyncd and kernel journals, free memory, the clock source;
  2. `systemctl restart systemd-timesyncd` and the same reads, then clock_check.py from the laptop.
- **No evidence came from them.** Neither was an author or reviewer run, and neither changed a set, a node or a
  record. nginx_static_domain's author run 20261203T034133Z and its reviewer run 20261203T040131Z came after the master
  was restarted through snapshot_master.sh (P8MASTER_BASELINE_GREEN_v15, 03:32:49Z), and each took the lab lock with
  the clock check on. Nothing is voided or re-run.
- **The override is gone** (lab_lock.sh):
  - `take` checks the master's clock always, and refuses (exit 2) while P8_CLOCK_HOSTS is set at all. The test suite
    never set it: its stub lab fakes the clocks.
  - **`take-for-down`** is the one take without the clock check, for `lab_power.sh down` (shutting down needs no
    clock). It refuses unless its owner is a running `lab_power.sh down` (the process's own argv) and an ancestor of the
    call.
  - **P8_LAB_LOCKED=1**, which tells a child that its parent holds the lock, was a second way around the check: set
    by hand, lab_exec.sh, revert_node.sh and test_class.sh skipped the lock and its clock check. It now counts only
    where `lab_lock.sh inherited` confirms the live holder is an ancestor; otherwise each refuses.
- Tests: test_lab_lock (the override refused, take-for-down refused to any other caller, inherited, a forged flag
  refused by all three tools), test_lab_power (down with the master's clock off), test_lab_exec (the engine-run case
  now a real descendant; a forged flag refused).
- **Found while running the suite for this:** the full suite did not finish in 3.5 h. Its first test, the approval
  report's collect, took over 20 min: phase3.validate asks nodes.select for each class and variant, which parses the
  plan, which read nodes.yml again for each of its 91 rows (34 ms each, 3 s a parse). gen_migration_order.py now reads
  the inventory once per file version (path, mtime, size): collect takes 49 s. Test: test_gen_migration_order.

## 2026-12-03 — Two standing rules: no heavy lab work alongside a behaviour run; node files validated before install (HQ 2026-12-03 ruling 2)
- **Heavy lab work holds the lab lock for its whole length.** A behaviour run (author or reviewer) holds the lock from
  start to end, so heavy work that holds it can neither start during one nor be under way when one starts:
  - **lab_exec.sh refuses a command that would outlive it** on the lab host (nohup, setsid, systemd-run, disown,
    screen, tmux, at, batch, start-stop-daemon, a trailing `&`), in its arguments or in the script on its stdin. The
    2026-12-03 release upgrades were started through systemd-run, so lab_exec returned at once and the lock was free
    while they downloaded through rsyslog_client's review. A release upgrade now runs in the foreground of lab_exec.sh
    (a background Bash task), holding the lock.
  - **lab_vm.sh create and clone** (node builds: whole disks copied) take the lock.
  - **lab_heavy.sh** runs a laptop-side command for the lab (a cloud image download) under the lock.
  - The detach patterns are a habit's guard, not a boundary; the rule is in CLAUDE.md.
- **Node files on the master go through master_node_file.sh install <certname> <file>.** It checks the file has
  exactly one node statement naming the certname, the CODEX MANAGED markers, and no carriage returns; on the master
  (through lab_exec.sh) it refuses a certname another file already defines, writes a temporary file, runs `puppet parser
  validate` on it, and only then installs it in one rename, keeping the existing file's owner and mode. The harness's
  own CODEX-block rewrite (test_class.sh) now validates its temporary file before its rename too. The PreToolUse hook
  refuses a hand lab_exec command that writes into manifests/nodes/ (reads pass).
- Tests: test_heavy_and_node_files.py.

## 2026-12-03 — Coverage verdicts item by item (HQ 2026-12-03 ruling 5)
- **Why:** node_base's review passed on 2026-11-30 and failed on 2026-12-02 with the same set, tool, instructions and
  spawn line (the 2026-12-03 sweep, ruling 4), and neither verdict said which item the two judged differently: the
  coverage step was judged as a whole, in prose.
- **Now every review records every item** of the two lists the engine hands it: the OS-branch arms
  (`branch <path>:<lines>`, os_branches.py) and the parameters each run sets (`param <run> <name>`, variant_params.py).
  Each item has exactly one entry: the check that shows its effect (with what it observes: for a parameter a check of
  the run that sets it, for an arm a check of a run whose node kind takes it), the open row that names it (its outcome,
  exactly), `production_unset` (count 0), `class_default`, `deferred` (a deferred set's arm), or a `gap` with its reason.
- **`phase3.py verdict` takes `--coverage FILE`** and refuses a missing file, an item left out or unknown, and an entry
  it cannot found (an unknown check, a check of another run, a check on a kind that does not take the arm, a row that
  does not exist, production_unset where production sets it). A gap FAILs the review (`checks.coverage`), is named in
  the output (`coverage FAIL: <items>`) and in the record (`coverage_gaps`), and requires `--purpose gap`.
- **`review_coverage.py template <class>`** prints the file to fill (every item, the tools' status and leads, an empty
  entry); **`review_coverage.py compare <class> [<review> <review>]`** compares two reviews item by item: `DIFFERS`
  where one judged a gap and the other not, `OTHER EVIDENCE` where both covered it differently. A review from before
  this ruling has no items (all 90 latest reviews today).
- **The reviewer** (.claude/agents/reviewer.md, step 2b) writes the file outside the repo and passes it to the verdict.
- Tests: test_review_coverage.py; test_phase3 (a verdict without the file refused, a gap FAILs and names the item; the
  existing verdict tests pass a file).

## 2026-12-03 — HQ 2026-12-03 (2): the default-valued pairs, a static coverage review, a cutover row
- **Ruling 1 (recorded):** rsyslog_client's ssldir_override gets one separate correction cycle under ruling 4. If that
  review fails on anything else, the set escalates; no further cycle without HQ.
- **Ruling 2 (recorded, applied when the lab is up):** dns_client and letsencrypt_base get no variant of their own.
  Their rows cite the Forge module, and the citation holds only if the module's metadata on the master declares RedHat
  9; otherwise the class gets a RHEL variant.
- **Ruling 3, the 11 default-valued pairs** (escalations/production-unset-acceptance-2026-12-03.md):
  - **New count:** `fleet_variants.py on-default <class> <param>`: the production node statements whose catalog
    declares the class (directly, through a meaningful_puppet class or through a composite of this repository) while
    neither the statement nor a declaring composite passes the parameter. Names and counts only. Where a composite
    forwards its own parameter, its own default was read from the repository.
  - **3 join ruling 4's gaps:** filesystem_base customize_syslog_mode (37 statements on the default, only a catalog
    read), rsyslog_client forward_auth_log (35, nothing shows false), sync bwlimit_mbitps (undeterminable, a script read).
    rsyslog_client's goes into its one ruling-4 cycle.
  - **8 stay on the acceptance list:** no statement on the default, or a check that shows the default's effect.
    firewall_secure_extra's ip_filter and anti_ddos checks show it without citing the lines: cited at the set's next
    run.
- **Ruling 4, the static coverage review:** a fifth reviewer form, `<class> --coverage`, with nothing else passed:
  - The reviewer reads the committed set and the baseline, writes the item-by-item coverage file (as in the `--phase3`
    form's step 2b) and records it with `review_coverage.py verdict <class> --coverage FILE`. Nothing is run.
  - **The tool judges HEAD only:** a set file that differs from the committed one is refused. Records go in
    `.codex_state/checks/coverage/<class>/<UTC>.json`.
  - **Each gap is routed:** a parameter production sets (count above 0, or undeterminable) goes to ruling 4's queue,
    one production does not set to the acceptance list, anything else (an arm) to HQ.
  - `review_coverage.py table` gives the latest of each set. It does not replace a `--phase3` review: verdicts after
    corrections still need one.
- **Ruling 5:** cutover row 15 (rules/documentation_list.md): decide whether any node joins the new master while still on
  22.04; if one does, the lab needs a 22.04 node first.
- Tests: test_review_coverage (the static form passes and persists, routes each gap, judges only HEAD, refuses an
  unfounded file), test_fleet_variants (on-default).

## 2026-12-03 — Two lab-tool fixes found on the way
- **lab_exec.sh blocked forever** (a regression of 6f9ec8e9, HQ 2026-12-03 ruling 2): to check a script on stdin for
  detaching commands it read stdin to its end, and the stdin an agent's shell hands its commands is a socket that never
  ends. Only a pipe or a regular file (a heredoc) is read first now; any other stdin passes through unread, as before
  the change. One call hung (a read on p8lab-ubuntu2604; it held the lab lock until stopped). Test: a socket stdin.
- **revert_node.sh could not switch a 26.04 node to direct apt.** Ubuntu 26.04's `install` is uutils coreutils 0.10.0,
  which creates a file from /dev/stdin but fails to replace an existing one ("install: No such file or directory";
  measured on p8lab-ubuntu2604: new file rc 0, overwrite rc 1, from a regular file rc 0). The revert's writes on the
  node go through a temporary file (node_write). The same pattern in check probes is a lead for the 26.04 pass:
  sysmon_integrity_node overwrites a file with `install /dev/stdin` (its tamper step).

## 2026-12-04 — P8LAB_RHEL9_BASELINE_v5: current repository metadata, no package change
- **Why:** filesystem_base's author run 20261204T053058Z could not run its rhel variant: the revert's `dnf makecache`
  (600 s limit) failed. BaseOS metadata had changed upstream, so every revert from v4 downloaded it again, and the
  uplink measured 90-120 kB/s (an Ubuntu Packages.gz, from the laptop and from rhel9). A full makecache took 624 s.
- **The baseline:** after that makecache on a freshly restored v4, rhel9 was stopped through ACPI and snapshotted as
  P8LAB_RHEL9_BASELINE_v5 (lab_vm.sh); nodes.yml points at it. No package changed: v5 holds the metadata every revert
  fetches anyway, so a revert reaches the same state, sooner. A revert from v5 took 45.7 s.
- No other run was in progress (the heavy-download rule, HQ 2026-12-03 ruling 2). v4 stays; deleting it is Salatiel's.

## 2026-12-08 — HQ 2026-12-04 rulings: the Debian-only record, and resource digests for the saz-sudo diff
- **Ruling 4: classes ruled to one OS family.** `.codex_state/rules/platform_scope.yml` is the single source.
  - It holds nginx_frontend_mail, postfix_smtp_base, mysql_server and sysmon_puppet_cert_status: Debian-only, never
    RedHat, each with its measured reason and escalation.
  - It is read by `platform_scope.py`, in five places:
    - `phase3.py validate` refuses a variant on a node kind of the excluded family;
    - os_branches marks an arm taken only there "out of scope (ruled ...)", not NOT COVERED;
    - review_coverage accepts the entry `{"platform_scope": true}` only for such an arm;
    - spot prints the record ahead of the branch list;
    - the approval report lists it.
  - nginx_frontend_mail's rhel run, its check, its outcome row and its RedHat catalog are removed from the set. Its
    last rhel result stays as the ruling's evidence. Its 24.04 run and review are due again on the current set.
  - Phase 5 backlog row 16: a clear refusal on RedHat for the four.
- **Ruling 1, the diff tool:** `test_class.sh --compile-only --resource-digests` prints, per resource, its declaring
  module (from the manifest path the catalog records) and a sha256 of its key-sorted parameters.
  - It never prints a value; a passwd_common resource is withheld.
  - Two compiles on the same facts differ exactly where a resource changed, so a sudoers change shows as a sudo-module
    resource, and anything else as itself.
- Tests: test_platform_scope (record, os_branches status, the coverage entry, the report), test_phase3 (the refusal),
  test_compile (the marker reaches the master; the filter hashes, never prints).

## 2026-12-08 — HQ 2026-12-04 ruling 1 applied: saz-sudo 9.0.2 -> 10.0.1 on the lab master
- **The change:** the master's Puppetfile pin `mod 'saz-sudo', '9.0.2'` became `'10.0.1'` (not 10.0.0, which warns on
  every run).
  - `r10k puppetfile install` deployed it; as always it removed the unmanaged infra_populi, which the next harness run
    redeployed.
  - `puppet module list` before and after: no `invalid`. The same two "Missing dependency" warnings (powershell,
    reboot) appear both times. saz-sudo 10.0.1 has no custom types; `puppet generate types` found nothing to generate.
  - puppetserver was restarted, and the repo export (.codex_state/lab/Puppetfile) updated.
  - The new state is snapshotted as P8MASTER_BASELINE_GREEN_v16 (master_snapshots.jsonl); v15 holds the state before.
- **The compile diff (all 90 classes):**
  - What ran: Debian and RedHat facts, the same live facts both times (no node reverted in between), with the new
    `--resource-digests`. Each compile took the class's plan node: ubuntu, gnome, kubuntu, puppetserver and rhel9 were
    up for both runs.
  - Coverage: 180 compiles, 4,644 resource digests (15 of them the sudo module's).
  - Result: no resource added, removed or changed, and no exit code or compiler message changed.
  - The sudo module's own resources are identical too, including `File[/etc/sudoers]` on both families. So the
    defaults-list fix (#338) does not change our sudoers.
  - Three compiles fail both times, as before: extra_packages_el and filesystem_yum with Debian facts (RedHat-node
    classes), and sysmon_puppet_cert_status with RedHat facts (rules/platform_scope.yml).
- **sudoversion and the new `sudo` fact (#341):** no manifest or template of ours reads `sudoversion`, `$sudo`,
  `$::sudo`, `@sudo` or `facts['sudo']` (git grep, 2026-12-08). So the deprecated fact and the new structured fact touch
  none of our code.
- **Agent versions** (read on each node after a revert, 2026-12-08) all meet the module's `openvox >= 8.19.0`:
  - 8.24.2: ubuntu, ubuntu2, kubuntu, gnome, dc, puppetserver and rhel9.
  - 8.34.0: ubuntu2604, puppetserver2604, kubuntu2604, gnome2604 and the master's agent (openvox-server 8.18.0).
- **Next under the ruling:** author and reviewer runs of sysmon_fs_health and sysmon_puppet_cert_status on 24.04 (the two
  classes that declare `sudo::conf`).

## 2026-12-09 — HQ 2026-12-09 rulings 1 and 5: the 26.04 baselines override apt 3's AC trigger; 37 pairs accepted
- **The override (ruling 1):** each 26.04 kind's baseline is now v2 = v1 + an empty `/etc/udev/rules.d/61-apt.rules`
  (0 bytes, root 0644). It replaces apt 3.2.1's `/usr/lib/udev/rules.d/61-apt.rules`, which starts apt-daily.service
  whenever the AC adapter reports online, i.e. at every boot of a lab VM, with the apt timers already off. 24.04's apt
  2.8.4 has no such rule, which is why the two baselines differed (escalations/ubuntu-2604-dpkg-lock-2026-12-08.md).
  - How: per kind, `revert_node.sh` to v1; the package rule read (all four: apt 3.2.1ubuntu0.1, the rule present, no
    override); the override written; the apt-daily run the boot had started stopped (it held dpkg's locks on all
    four); nothing it downloaded in that boot was left (0 files); `dpkg --audit` clean; `lab_vm.sh stop` (ACPI) and
    `lab_vm.sh snapshot take`. P8LAB_UBUNTU2604_BASELINE_v2, P8LAB_PUPPETSERVER2604_BASELINE_v2,
    P8LAB_KUBUNTU2604_BASELINE_v2, P8LAB_GNOME2604_BASELINE_v2; nodes.yml notes the reason on each kind.
  - The snapshots also carry the lab-cache apt setting that revert_node.sh writes after every restore (the same
    content each time), as the 24.04 node's v6 does.
  - Verified: a revert to each v2, then the locks sampled every 5 s to 150 s after boot: no lock held in any sample,
    apt-daily.service never started (no journal line, no WantedBy).
- **Cutover row 16 extended:** on a 26.04 laptop the rule fires at every plug-in, where the adapter's kernel name is
  `AC`. The advisor laptop (26.04, apt 3.2.0) names it `ADP1`, and the rule does not match there.
- **Accepted gaps (ruling 5):** Salatiel accepts the 37 pairs production does not use (29 values, 8 defaults) of
  escalations/production-unset-acceptance-2026-12-03.md. They are recorded as a dated block in
  rules/salatiel_decisions.yml (34 parameter names in 17 classes; three parameters are accepted for two runs each).
  Each set gets its `accepted_gap` row at its next run.

## 2026-12-09 — Coverage on another platform: "not run on this platform" is neither a pass nor a gap
- **Found:** packages_base's first 26.04 review (20261209T025225Z, `--platform ubuntu2604`) recorded four RHEL arms
  and the rhel-unattended run's parameter as coverage gaps. They are taken only on rhel9, which the 26.04 platform does
  not map. os_branches called them NOT COVERED, and the coverage entries had no kind for an item the platform does not
  run. Under HQ 2026-12-02 ruling 4 a kind a platform does not map is "not run on this platform", never a pass. Counting
  it as a gap instead would FAIL every 26.04 review of a set with a RHEL run.
- **The change:**
  - On a platform, os_branches gives an arm taken only on node kinds the platform does not map the status "not run on
    this platform (taken only on ..., which it does not map ...)". This covers the RHEL arms, and 24.04-only arms such
    as filesystem_apt's 24.04 package on the 26.04 platform.
  - review_coverage gives the same status to a parameter of a run the platform does not map.
  - The coverage entry `{"not_on_platform": true}` is founded only on that status. It is not a gap; the platform whose
    kinds take the item judges it (the default platform for the RHEL runs). The default platform is unchanged.
  - The reviewer's instructions name the entry.
- Tests: test_not_on_platform (the arm, the parameter, the entry founded only on the status); test_os_branches'
  platform test updated (the 24.04-only arm on the 26.04 platform). Full suite: 1064 passed, 5 skipped.

## 2026-12-09 — os_branches reads an outcome row's `from` notes as notes, not as line numbers
- **Found** in rsyslog_base's 26.04 review: the reviewer recorded no verdict. A row's `from` is `manifests/rsyslog_base.pp:32-35
  (the undef arm, as at the baseline; local change #23 keeps it for such agents)`. parse_from split it at the `;`
  inside the note before removing the note, so `#23` became line 23. That made the pre-AIO open row "name" the
  RedHat arm (16-28). On the 26.04 platform the tool then reported the arm "named by an open row" instead of "not run on
  this platform", and refused the reviewer's true entry. The reviewer recorded no verdict rather than enter an untrue one.
- **Fix:** notes are removed before splitting.
- **Effect on earlier verdicts, measured:** every set's arm statuses were dumped before and after the fix, on both
  platforms. One arm changes, rsyslog_base's 16-28. On the default platform it stays "exercised" (by its rhel check);
  only the spurious open-row lead goes. On 26.04 it becomes "not run on this platform". So no earlier verdict rested
  on the misread.
- Test: test_os_branches (a number in a note is not a line).

## 2026-12-09 — HQ 2026-12-09 (2) rulings 1 and 2: packages_base's RedHat finding recorded; unreachable arms
- **Ruling 1:**
  - packages_base on RHEL 9 (dnf-automatic installed, every timer disabled) is a behaviour finding, not an open row.
  - Check on-redhat-unattended-upgrades-are-turned-on-when-asked (rhel-unattended run) shows it; it is expected to fail
    on rhel9.
  - Salatiel accepts it as known (rules/salatiel_decisions.yml). The fix is Phase 5 backlog row 17; the limitation is
    documentation list item 4.
- **Ruling 2:** sysmon_base's empty default arm is recorded unreachable, with no invented OS kind.
  - **The record:** rules/unreachable_arms.yml (unreachable_arms.py). Each entry gives the class, the arm's path and
    lines, the reason, its Phase 5 backlog row (which must exist) and the ruling.
  - **os_branches** gives a recorded arm the status "recorded unreachable (...)", but only when no lab node kind takes
    it, so a record never hides an arm the lab can run.
  - **review_coverage** founds the entry `{"unreachable": true}` on that status alone. spot prints the record
    (UNREACHABLE ARM), and the reviewer's instructions name the entry.
  - **sysmon_base's backlog row:** HQ 2026-12-02 (2) ruling 5 had sent sysmon_base's unused `$packagename` to the Phase 5
    backlog, but the row had not been written, and my report of 2026-12-09 said it was there. It is now row 18, and the
    record cites it.
- Tests: test_unreachable_arms (the status, never over a reachable arm, the backlog row must exist, the repository
  record, the entry founded only on the status).

## 2026-12-10 — os_branches: "not run on this platform" goes before the local-change label
- **Found** in filesystem_apt's 26.04 review (20261210T021615Z, FAIL). The pre-24.04 arm inside local change #29 is
  taken only on rhel9, which the 26.04 platform does not map. The arm kept os_branches' label "local change (current
  code ...)", because that label was set first and every later status only filled an empty one. So the reviewer could
  not found the true entry `not_on_platform`.
- **Fix:** on a platform, an arm taken only on kinds it does not map is "not run on this platform", whether or not it
  belongs to a local change. A local change's arm gets the suffix "; a local change's arm".
- **Effect, measured:** every set's arm statuses dumped before and after. The default platform is unchanged (0 of 51
  arms). On 26.04, 2 change: filesystem_apt :127-130 and caching_nameserver :51, both RedHat or pre-24.04 arms of local
  changes.
- Test: test_not_on_platform (a local change's arm).

## 2026-12-10 — os_branches decides a selector on a boolean expression; the default platform runs only its own kinds
- **Found** in node_base's 26.04 review: reviewer run 20261210T064737Z was ALL_PASS, but the reviewer recorded no verdict.
  - Local change #30's selector, `($facts['os']['name'] == 'Ubuntu' and versioncmp(...) > 0) ? { true => ..., default
    => ... }`, has an expression as its subject. evaluate_value read only a bare fact or an alias, so both arms were
    undecided on every kind, and the tool refused the true entries (a check for the `true` arm, not_on_platform for the
    `default` arm).
- **Fix 1:** a parenthesised subject is decided as an if-condition is (True, False or undecided). The bare labels `true`
  and `false` match a boolean subject.
- **Fix 2:** the default platform runs every kind except those another platform maps a set's kind to. The 26.04 kinds
  stand in for the 24.04 ones on the ubuntu2604 platform and run nothing on the default platform. So an arm taken only
  on them is "not run on this platform" there too, as an arm taken only on 24.04 kinds is on 26.04.
- **Effect, measured** (every set's arm statuses before and after, both platforms): 2 of 53 arms change, both
  node_base's :157 and :158.
  - On 26.04, :157 (`true`) is exercised by ntp-keeps-the-time, and :158 (`default`) is not run on this platform.
  - On the default platform, the reverse.
  - No other set changes.
- Tests: test_not_on_platform (the boolean selector decided; the default platform's kinds).

## 2026-12-12 — the runner reads a desktop session from logind, not `who` (26.04 pass)
- **Found:** user_desktop's 26.04 run (20261212T070825Z) ended ENVIRONMENT_FAILED ("the p8testuser session did not come
  up: SESSION_DOWN") after a GREEN apply. Measured on p8lab-kubuntu2604 with the runner's own steps: plasmashell ran 4 s
  after `systemctl restart sddm`. `who` listed `1001 seat0` and `1001 tty1`, the UID and not the name, because 26.04
  keeps no utmp. `loginctl show-user p8testuser -p Sessions` listed 8 7. The runner's test `who | awk '{print $1}' |
  grep -qx "$u"` could never match there. Every set with a `session:` fails the same way on 26.04: user_desktop,
  user_desktop_sudoer, user_kde_lock_screen and linux_policies_user.
- **Fix:** spec/behaviour/lib/behaviour/runner.py's SESSION_LOGIN waits for `SESSION_IS_UP`: logind names a graphical
  session of the user (`loginctl show-user <u> -p Display --value` is not empty), and the user's plasmashell runs. The
  plasmashell condition is unchanged. On 24.04 logind gives the same answer as `who` did.
- Tests: test_runner's test_the_session_test_reads_logind_not_who (a session and shell: up; a shell without a
  graphical session: down; a session before its shell: not yet; `who` never called).

## 2026-12-12 — first-run convergence: platform-qualified expected run-2 events, and run 3 (HQ 2026-12-12 ruling 1)
- **Ruling:** item 8 (nginx on 26.04) is accepted through expected_run2_events, for platform 26.04 only. The class
  header names the cause and the exact resources that change on run 2. Run 3 must be clean. 24.04 and RHEL 9 still need
  a clean run 2.
- **The form:** an expected_run2_events ref may name a platform of nodes.yml, `<platform>:<Type>[<title>]` (a lowercase
  name, then the ref, which starts with a capital). The plan's parser refuses an unknown platform.
- **The gate** (spec/behaviour/lib/behaviour/gate.py, one code path for the harness and the runner) takes the run's
  platform:
  - A qualified ref allows an event only on its platform. Elsewhere it allows nothing, so run 2 must be clean there.
  - When a run-2 event is allowed only by a qualified ref, the gate is not green on two runs and says `needs_run3`.
  - With a third run it is green only if run 3 shows no event but the unqualified expected refs.
- **The harness** (test_class.sh) tells its node kind's platform from nodes.yml (the platform that maps the kind, else
  the default) and makes run 3 when the gate asks. The runner's own agent and local modes and its desktop-session runs
  do the same.
- **Also in the harness:** a failed agent run now prints its `Error:` lines before stopping. node_base's rhel run failed
  twice (2026-12-10 06:20Z, and the review 20261212T191227Z) with no resource on record, and passed twice.
- **Tests:**
  - test_gate: seven cases (the qualified ref on and off its platform, run 3 asked for, clean, dirty, unqualified refs
    allowed in run 3, four runs refused);
  - test_gen_migration_order: an unknown platform is refused;
  - test_harness_platform: kinds to platforms on the real inventory.

## 2026-12-13 — HQ 2026-12-12 rulings 4, 5 and 7: recorded
- **Ruling 4:** #38's edit of linux_policies_user's ruled exec guard (class_rulings.txt line 9: the `onlyif` now reads
  logind's user state, as the policy script's own login check does) is confirmed.
- **Ruling 5:** nodes.yml gains two planned, not built kinds, ubuntu1804 and ubuntu2204 (inventory entries only; building
  one is Salatiel's). The open rows that name them: mariadb_server's 18.04 client package (:68-71) and filesystem_apt's
  pre-24.04 openscap package (baseline :123-126, local change 29's :127-130). The re-runs no longer wait on the
  production counts. mariadb_server's libmariadb3 arm (:72-75) is cited by its local login check, which authenticates
  ed25519 users through the node's own client. os_branches then shows 0 NOT COVERED for both classes.
  - approval_report.py: an open row lifted by a planned kind has its own lift group ("a node kind the lab plans but has
    not built"); the standing test that every open row has a group found the two rows otherwise. Test:
    test_an_open_row_lifted_by_a_planned_kind_has_its_own_group.
- **Ruling 7:** cutover list row 17: Ubuntu 26.04 keeps no login records, so the monitoring repository's readers of
  who, w or last need #37's change.

## 2026-12-13 — HQ 2026-12-13 rulings: frozen values, boot before reads, the target release, recorded rulings
- **HQ 2026-12-13 ruling 2 (59a8477e):** what behaviour_move.py keeps as the move's frame (the lab's localdir under the
  old module name) is read by live code only through a declared use. `rename_check.py --frozen-uses` finds every name
  a live, non-test Python file takes from an excluded module whose value carries an old-name form, and each must be
  declared in rules/rename_scope.txt (`old-name-api` for a mapper, `frozen-use <consumer> <module>.<name>` saying how
  the consumer maps it). A test runs the sweep on the repository, so a new undeclared flow fails the suite. The rename
  proof's line comparison could not see such a flow: the consumer's text names no old form. fixtures_move.py,
  manifest_compare.py and phase3.load_set render with LOCALDIR as the lab has it now; view_sha keeps the move's frame
  (moved.json's identities hash it).
- **HQ 2026-12-13 ruling 3 (9963d85e):** no check reads a node, and no run applies to it, before its boot has finished:
  revert_node.sh waits for `systemctl is-system-running --wait` (running or degraded, at most 300 s) before any other
  read, and records it. A node's identities for the reviewer's fixtures check are read by the harness right after its
  revert (NODE_IDENTITIES), never by the reviewer tool before the harness.
- **HQ 2026-12-13 (2), the target release (Salatiel's decision):** Ubuntu 26.04. The 22.04 machines are migrated to
  26.04, as many as possible; there is no 22.04 pass and no RHEL 8 node; the planned ubuntu1804 and ubuntu2204 kinds
  stay unbuilt and their open rows stand. RHEL is not a focus: packages_base's RedHat deferral stands on that reason
  (salatiel_decisions.yml, appended), not on "no production node is on RHEL" (the counts show 3 RedHat machines).
  Counts: diagnosis/fleet_os_counts.md (82 machines in 30 days: 36 on 22.04, 41 on 24.04, 1 on 20.04, 1 on 26.04, 3 on
  RedHat). Cutover row 18: a machine re-pointed while on 22.04 or 20.04 gets a no-op agent run first, its report read
  before the first real run.
- **HQ 2026-12-13 (3), recorded now:** filesystem_apt is Debian-only (platform_scope.yml). The 24.04 baseline's sudoers
  edit and static resolv.conf are recorded in nodes.yml as facts of that baseline, with cutover row 19. Cutover rows 20
  (domain-joining hostnames of 15 characters or fewer), 21 (MySQL 8.4 on 26.04, an upgrade of the data) and 22
  (MariaDB's package default data directory moved on 26.04; the class keeps /var/lib/mysql). Phase 5 backlog row 19
  (the Elasticsearch localhost ports). The work these rulings order (openvpn_domain's 26.04 node, mysql_server's
  per-platform params, mariadb_server's data directory, firewall_addon_hosting's rule 149, the baseline comparison) is
  recorded with each step.

## 2026-12-14 — HQ 2026-12-14 ruling 2: only the VMs a step needs, and a measured memory floor
- **What happened:** on 2026-12-14 at 01:35 WET Claude Code stopped hashman_base's run for low memory. Eight lab VMs were
  up, and swap was exhausted with 1823 MB available. Two causes:
  - **VMs left running:** nothing stopped the default node after a run, nor the node of a reviewer's harness run.
  - **pytest's temporary trees:** they were in /tmp, which is a tmpfs on the laptop. A full run's trees took 4.9 GB,
    and pytest keeps the last three runs', so two full runs held 9.8 GB of RAM.
- **The rule:**
  - A run starts the master and the nodes its set names (revert_node.sh, as before), and stops those nodes when it ends.
    The public runner's `release` stops every node a run used: a p8lab-* VM through `lab_vm.sh stop`, the default node
    through `revert_node.sh --power-off`. The reviewer tool powers its harness's node off after its last read of the
    harness output.
  - No lab VM starts when MemAvailable minus the VM's configured memory would fall under the laptop's floor:
    `lab_memory.py check`, called by revert_node.sh (master and node), `lab_vm.sh start` (which replaces its
    unmeasured 4 GB) and `lab_power.sh up`. Only snapshot_master.sh starts a VM without it: it restarts the master it
    has just shut down.
- **The floor:** nodes.yml `laptop.memory_floor_mb`, 3072 MB, with how it was measured. It is the sum of three
  measurements, 2749 MB, rounded up to the next GB:
  - 1823 MB available when the run was stopped;
  - 187 MB, a full test suite's largest drop of MemAvailable with its temporary files on disk;
  - 739 MB, the Claude Code process.
- **The peak:** a phase3 run samples the laptop's memory while it runs and records it in its result (`laptop_memory`:
  the lowest MemAvailable and swap free, with the floor).
- **The tests' temporary root:** the tools' tests put it on disk (`~/.cache/infra_populi/pytest-tmp`, through
  PYTEST_DEBUG_TEMPROOT in conftest.py), and the pre-commit hook keeps only failed tests' directories
  (`-o tmp_path_retention_policy=failed`).

## 2026-12-14 — HQ 2026-12-14 (2): mysql's plugin, mariadb's variant back, the baseline refresh plan, set validation in the hook, the apt cache's IPv6
- **Ruling 1, mysql_server:** on Ubuntu after 24.04 the class's managed config turns mysql_native_password on (local
  change #45, with a REMOVAL MARKER). Phase 5 backlog row 20 moves the accounts to caching_sha2_password before MySQL
  drops the plugin; cutover row 21 names the plugin.
- **Ruling 2, mariadb_server:** the guard's purpose is that an existing database is never touched. The working variant is
  approved only if it initialises only when the system tables are absent and never removes or rewrites an existing file.
  Measured: it rewrites the 8 files the package's own first start wrote (no database in them), so its text went back
  to HQ first (escalation item 6).
- **Ruling 3, the 24.04 baseline:** no re-runs now. At the next refresh the sudoers edit and the static resolv.conf
  are dropped, and the full pass of cutover row 13 re-runs the sets that depend on either. python3-netaddr is
  recorded as unexplained.
- **Ruling 4:** the pre-commit hook validates every staged check set (phase3.py validate) and refuses a set whose
  worktree copy differs from the staged one.
- **Ruling 5, the apt cache:** a fallback writes its cause to logs/apt_cache/.
  - The cause the logs showed: the laptop has no IPv6 route, VirtualBox NAT gives the cache VM IPv6, and
    apt-cacher-ng's IPv6 connects failed as 503 "Network is unreachable".
  - The cache connects over IPv4 only (`ConnectProto: v4`, nodes.yml services).
- **Deferrals** may need an outside service (`needs: outside-service`), lifted by `capability: <what is missing>` as
  open rows are, never by a node kind (letsencrypt_certificate: a delegated sandbox zone and token against Let's
  Encrypt staging).

## 2026-12-14 — HQ 2026-12-14 (3): mariadb_server's guard, os_branches into templates, the end of the 26.04 pass
- **Ruling 1, mariadb_server (local change #46):** the class initialises /var/lib/mysql as the mysql user only when it
  holds no database, meaning no subdirectory at all other than lost+found. In that state it may rewrite the files a
  failed first start left.
  - The failed-start state on 26.04 was measured: no subdirectory, 8 files.
  - Two checks: the directory initialised and served (base run), and an existing database left intact (variant
    existing-db, node fixture p8test_mariadb_existing_db).
  - A variant on the plan's own node may differ by its own node fixture.
- **Ruling 2:** os_branches follows an OS condition into a template: a variable set from an OS expression, an ERB
  @variable, an EPP parameter, and current templates' new branches as local changes. The re-list of all classes
  gained one arm (#45's), lost none.
- **Ruling 3:** the end-of-pass report for 26.04 (escalations/hq-2026-12-14-3-report.md). Every set has a verdict on
  26.04: 85 pass, 2 known findings, 2 not run (RHEL-only), 1 deferral judged. There are 17 local changes for 26.04.

## 2026-12-14 — HQ 2026-12-14 (4): Salatiel confirms Ubuntu 26.04
- **Ruling 1, the approval (recorded in rules/salatiel_decisions.yml, block 2026-12-14, `platform_confirmed`):**
  - Ubuntu 26.04 is a verified release of the module, on a par with 24.04. The evidence is the end-of-pass report
    (escalations/hq-2026-12-14-3-report.md): 85 pass, 2 findings accepted as known, 2 RHEL-only sets not run on this
    platform, 1 deferral.
  - The 17 local changes made for it are approved: #29-#41 and #43-#46 (#42 withdrawn).
  - The cutover list's 26.04 rows (rules/documentation_list.md rows 5, 13-17 and 19-22) are instructions for the move.
  - The one open item is letsencrypt_certificate (`needs: outside-service`), waiting on a sandbox DNS zone and token, one
    per provider (DigitalOcean, Hetzner).
  - approval_report.py renders a recorded `platform_confirmed` as a summary line: the platform's label, the date, the
    local changes, the cutover rows and what stays open (test_approval_report, the confirmed-platform test).
- **Ruling 2:** the approval does not change the default platform. nodes.yml keeps ubuntu2404 as `default`. A switch
  to 26.04 comes as its own plan, if proposed.
- **Ruling 3, the two open rows:**
  - mount_shares_desktop's share-data variants (a share's domain, an empty cifs_version): accepted as a gap, since the
    class is not in production. Recorded as accepted_gaps `mount_shares_desktop: [shares]`.
  - rsyslog_client's failover is the row Salatiel accepted on 2026-12-03 (HQ 2026-12-03 ruling 3; set row a935ba3c,
    `accepted_gap: [failover]`), not a new one.
    - **My records error:** that acceptance was written into the set but never into salatiel_decisions.yml under the
      row's key. The 2026-12-09 block holds `failover_ip` and `target_ip`, not `failover`. So the approval report
      rendered the row "for acceptance", and my end-of-pass report listed it as waiting.
    - **Fixed:** a block dated 2026-12-03 is now appended, recorded 2026-12-14, with `rsyslog_client: [failover]`.
    - **Rule for the next acceptance recorded in a set:** its key goes into salatiel_decisions.yml in the same step.
- **Ruling 4:** the commit that records the approval is tagged `ubuntu2604-confirmed`.
- **Ruling 5:** stop here. The next stage is Salatiel's choice.

## 2026-12-15 — HQ 2026-12-15 (3): the documentation rulings; F2, the MySQL conversion rule
- **The rulings (whole instruction, Salatiel accepted HQ's recommendations):**
  - F1 is confirmed on a production machine (ssldir /var/lib/puppet/ssl, vardir /var/lib/puppet). The node
    installer's /var/lib/puppet convention stays.
  - Lab baselines are built with the node installer from now on, so the lab tests what production gets.
  - The module never assumes an agent directory: it reads the agent's own ssldir and vardir from a fact, and
    `ssldir_override` still wins.
  - Wiki: the page verdicts and the four new pages are accepted; the class table and the Hiera reference are
    generated. MCO and the LXD demo are retired, with the MCollective orphans.
  - Scripts, in order: the node installers (server and desktop), the master installer, the rsyslog check, the CA
    renewal (after a lab test of OpenVox 8's CA).
  - rsyslog_server gains two opt-in parameters, off by default: open its own port, declare its own AppArmor exception.
  - The compile run is a go:
    - Salatiel supplies Hiera and the facts;
    - Hashman's user files are placeholders;
    - results use machine labels, and the map stays with Salatiel.
  - First leg: F2, F3 (policy B), F4 (upstream defect), the compile run's preparation, the node installers and
    node-examples, the foolproofing pass and installer-built baselines, the agent-path sweep. Wiki pages are committed
    in ~/work/infra_populi.wiki locally only. Stop after the sweep.
- **F2 done (ruling 1):**
  - **The rule:** convert_consumers.py turns an old-API `mysql_server` into `mariadb_server`. That covers resource-like
    and include forms, their files' `Class[...]` references, and the Hiera keys.
  - **What counts as old API:** a declaration is the new API only when a parameter only the new class has is visible
    (ssl_chain, ssl_key, ssl_cert, base_dir, version). The first four have no default, so a declaration without them
    cannot compile as the new class.
  - **The check:** `check` fails on any old-API declaration, and on one with parameters of both APIs, which is left for
    a hand decision.
  - **Output:** only parameter names are printed.
  - **Tests:** test_convert_consumers, six new.
  - **Cutover rows:** row 23 added (the conversion), and row 21 corrected. No production node declares today's
    mysql_server, so row 21 applies only to a node that declares the new class.
  - **#45:** the production reason given for it (HQ 2026-12-14 (2) ruling 1: accounts from an 8.0 node keep logging in
    after the move to 26.04) does not apply, because production has no MySQL 8.0 node under this class. #45 stands on
    the module's own need. puppetlabs-mysql 17.3.0 sets root's password as a native hash, and without the plugin the
    apply fails on 26.04 (ERROR 1524, platforms/ubuntu2604/results/mysql_server/20261214T061245Z-author). The code
    comment's sentence about upgraded accounts stays true in general and is unchanged. Phase 5 row 20 is unchanged.

## 2026-12-15 — The compile run's preparation (HQ 2026-12-15 (3) item 4): what Salatiel reads and runs
- **prod_compile_export.sh** (production master, read by Salatiel first, run with sudo): read-only there. It copies
  into one bundle (tar.gz, mode 0600):
  - the facts of the nodes that checked in within N days (default 30), with the key and serial facts removed (ssh*,
    sshfp_*, serialnumber, uuid, dmi, trusted, macaddress*, board/chassis serials and asset tags);
  - labels.tsv (certname → m001..., in random order; a copy stays beside the bundle, since the map is Salatiel's);
  - the production environment's hiera.yaml and data directory as they are (eyaml keys not copied; the count of
    files with ENC[ values is printed);
  - `puppet module list`;
  - summary.txt.

  It prints counts only.
- **fleet_compile_bundle.sh** (the laptop, Salatiel): checks the bundle's members (anything the export does not
  write is refused, unnamed), then sends it to the lab master through lab_exec.sh, under the lab lock. There it lands
  in /root/p8-fleet (0700), and the Hiera keys are converted with `convert_consumers.py --quiet`. It prints counts
  only. `--print-remote` writes the master's script for reading and sends nothing.
- **convert_consumers.py --quiet** (convert and check): only the summary line. Production Hiera's per-node files are
  named by certname, so not even a file name is printed.
- **Not yet built:** the compile runner (the environment, the three fact sets, the redacting filter, the placeholders
  for Hashman's variables, the labelled table, the teardown). It is built when the bundle is on the master.
- **Tests:**
  - test_prod_compile_export (5);
  - test_fleet_compile_bundle (3: the master-side script run against a temporary root);
  - test_convert_consumers (the quiet mode).

## 2026-12-15 — HQ 2026-12-15 (4): the export scrubs secrets before the bundle leaves the production master
- **Item 1, scrubbing:**
  - In the copy of the Hiera data, every key at any depth whose own name matches
    `password|pwd|pass|secret|token|credential|private|key|hash` gets a placeholder of its value's type. "Own name" is
    the part after the last `::`, so a namespace such as `hashman::` never counts: matching the whole path scrubbed
    every hashman key in the trial.
  - The placeholders: "p8-scrubbed", 0, false; nil stays nil; an array or hash keeps its shape.
  - ENC[...] values are left as they are.
  - Only YAML/eyaml/JSON data files are copied. One that does not parse is left out, never copied unscrubbed, and
    counted.
  - **The Ruby:** the agent's (/opt/puppetlabs/puppet/bin/ruby). The loader branches on Psych's version: before 3.1
    it takes positional arguments only, and it would read keywords as a positional hash without an error.
    - Run in tests with the laptop's puppet-agent 5 Ruby (2.4.10, Psych 2.2.2, production's generation). That only
      interprets the script: nothing is installed and puppet is not run. This is flagged for HQ.
    - Run once on the lab master's OpenVox Ruby (3.2.11, Psych 5.0.1): the same result.
  - Without the agent's Ruby nothing is exported.
- **Item 2, the key list:**
  - `--list-keys` prints every key path with "scrubbed" or "kept", no value, and writes nothing.
  - `--scrub-key REGEX` (repeatable) adds names.
  - The summary gains "N value(s) scrubbed, M key(s) kept; left out: unparseable, not data".
- **Item 3, the ssh facts:** only the host keys are dropped (`ssh`, `ssh*key`, `sshfp_*`). In the three repositories
  (infra_populi; meaningful_puppet; puppet-nodes by the existing filter, names only), the one ssh* fact read is
  `ssh_server_version_release` (ssh_secure.pp:60, saz-ssh's fact). The old `ssh*` pattern would have dropped it; it
  now stays. `$sshkey` in user_base.pp is a local variable.
- **Item 4, wording:**
  - labels.tsv travels in the bundle and sits on the lab master, root-only, for the run, which removes it. The copy
    beside the bundle is the one that stays with Salatiel.
  - Both headers now say the install step prints counts only (Hiera file names can be machine names).
- **Found on the way:** lab_exec.sh's detach guard refused the scrubber's comment `(at any depth)`, read as `at`. It
  is reworded, and a test checks the install step's remote script and the scrubber against the guard.
- **Tests:** test_prod_compile_export (11), test_fleet_compile_bundle (4).

## 2026-12-15 — F3 and F4 (HQ 2026-12-15 (3) rulings 2 and 3)
- **F3, local change #47 (mariadb_server):**
  - **The change:** #46's initialisation follows the data directory the merged options give,
    `$mysql::server::_options['mysqld']['datadir']`, the title puppetlabs-mysql's installdb gives its Mysql_datadir. It
    runs after the module's managed_dirs.
  - **Check:** a-moved-data-directory-is-initialised-and-served (variant datadir, /srv/p8test-mariadb).
  - **Before:** the catalog was refused (`Could not autoload puppet/type/mysql_datadir: Attempt to redefine entity`;
    the server's way of failing on the missing relationship target, not the "could not find resource" I predicted).
  - **After on 24.04:** ALL_PASS; the existing-db check still holds.
  - **Reviews:** Phase 1 PASS, after one records FAIL on the row's check-cell form (the review tool splits the cell on
    ", "); Phase 3 24.04 PASS.
  - **26.04, escalated:** AppArmor's enforcing mariadbd profile allows data only under /var/lib/mysql and
    /var/lib/mariadb, so `mariadb-install-db` is refused in a moved directory (measured).
    escalations/mariadb_server.datadir-2604.md (OPEN) holds two designs; I recommend the class writing the local AppArmor
    rule, as mysql_server does. Production moves no data directory.
- **F4, upstream defect (node_base_desktop):** `ssh_port => $ssh_port` passed to firewall_secure, as node_base does
  (upstream_defects.md, applied ca421ed9).
  - **Check:** another-host-reaches-ssh-on-the-configured-port. In variant sshport (ssh_port 2222), a peer
    (ubuntu2, only for that run) reads the SSH banner.
  - **Before:** `2222 none / 22 none` (20261215T074501Z-author). sshd moved to 2222; the firewall admitted only 22.
  - **After:** ALL_PASS on 24.04 (20261215T081842Z) and 26.04 (20261215T083141Z).
  - **Reviews:** Phase 1 PASS, Phase 3 PASS on both.
  - **Harness:** its established session survived the port move through firewall_secure's RELATED,ESTABLISHED accept.
- **Found on the way:**
  - record_green's composite compiles need the default node up. They refused once, after the GNOME harness run, while
    puppet8node was powered off.
  - A reviewer's run results were left uncommitted once, and the next author run refused to start on the unclean
    worktree. They are committed with each review now.

## 2026-12-15 — F5: the node installer on OpenVox 8, node-examples migrated, metadata.json (HQ 2026-12-15 (3) item 5)
- **Starting point:** util/ at the old repository's pin cf477c6 and at its head 3a19891 is the same (last changed
  2026-05-11, c1b80db). Both are newer than this repository's pre-migration import, so the installer starts from it.
- **util/install-puppet-node.sh (OpenVox 8):** one script; the desktop is `--desktop`, in place of the old separate
  desktop script.
  - **Releases:** Ubuntu 24.04 and 26.04 (server or desktop) and RHEL 9 (server); anything else is refused by name.
  - **The agent:** openvox-agent from the openvox8 repository's release package (apt.voxpupuli.org per Ubuntu release,
    yum.voxpupuli.org el-9). It is held (apt-mark hold / dnf versionlock). `--agent-version` pins a version.
  - **The site's convention, kept (the ruling):**
    - vardir /var/lib/puppet, ssldir /var/lib/puppet/ssl, logdir /var/log/puppet, rundir /var/run/puppet;
    - sudo's secure_path gains /opt/puppetlabs/bin (now checked with `visudo -c`);
    - the hostname and the /etc/hosts line;
    - on servers: swap in containers, cloud-init disabled, the dhclient MTU (skipped where netplan has no dhclient.conf).
  - **Dropped:** Puppet 5's repository and its `trusted=yes` work-around for the expired key; `node_name`.
  - **Hidden parts the page no longer explains:**
    - it waits for apt's lock (cutover row 16);
    - it warns about a hostname over 15 characters (row 20);
    - it requests the certificate with `puppet ssl bootstrap`, prints the `puppetserver ca sign` command once, and stops
      with a clear message when the master cannot be reached;
    - every command's output goes to /var/log/install-puppet-node.log, and a failing step shows its last lines.
  - **The first run:** exit 4/6 (failures) now fails the script with the errors shown; the old script reported them as
    success.
  - **The agent service:** a server keeps it stopped and disabled; a desktop runs it after the first run (as before).
- **node-examples/:**
  - The database examples are upstream 874f854's (db/mariadb/*, db/mysql/mysql-server01.pp, renamed). The four
    old-API copies are removed (F2), and the MySQL example no longer passes `version` (#44).
  - `action =>` → `jump =>` everywhere.
  - MCollective removed from puppet.pp.
  - A documentation address for 'y.y.y.y'.
  - The desktop example gains the mandatory `log_target` and loses an undefined top-scope variable.
  - backups01's `${mynode01}` typo is fixed (`$mynode1`; on Puppet 8 an undefined variable fails the compile).
- **examples_compile.sh:** compiles every example (never the passwd/ layer) against the working tree's module on the
  lab master, in a throwaway environment `p8examples`, with the master's facts renamed per example. Empty stand-ins
  for the site classes the examples include from passwd/ are given by name only (passwd_common,
  passwd_backups_srv). All 29 compile.
- **Tests:**
  - test_node_examples: one node per file, unique names, no old name, no `action`, no MCollective, no old-API
    mysql_server; and, with P8_LAB_TESTS=1, every example compiles (run once: passed).
  - test_install_puppet_node: argument handling, root check, help.
- **metadata.json:** source, project_page and issues_url point to github.com/ghomem/infra_populi.
- **Not yet done (item 6):** the installer's lab pass on stock images, then the installer-built baselines.

## 2026-12-15 — The lab reads the agent's own paths (HQ 2026-12-15 (3) items 6 and 7: installer-built baselines)
- **Why:** an installer-built node keeps the agent under /var/lib/puppet (vardir, ssldir, publicdir, client_datadir,
  statedir). The lab tools and 15 check sets wrote OpenVox's default paths out (/opt/puppetlabs/puppet/cache,
  /opt/puppetlabs/puppet/public, /etc/puppetlabs/puppet/ssl), so they would read nothing on such a node.
- **The rule:** nothing in the lab assumes an agent directory either. Every path comes from the agent itself:
  `/opt/puppetlabs/bin/puppet config print <setting> --section agent` on the node. The package's fixed binary path
  /opt/puppetlabs/bin/puppet is not an agent directory.
- **Tools:**
  - revert_node.sh's state token hashes the agent's `lastrunfile`.
  - test_class.sh reads the catalog under `client_datadir`, the summary at `lastrunfile` and the report at
    `lastrunreport`. It counts pluginsync as File notices outside Stage[main], wherever the vardir is.
  - Checked on the current 24.04 baseline: `test_class.sh --revert-first dns_client` is GREEN, with coverage read from
    the catalog and the same 165 pluginsync files as before.
- **Sets:** probe helper `p8_agent SETTING` (probe_helpers.sh, README, phase3's notes).
  - 15 sets have it in place of the written-out paths: dns_client, filesystem_base, filesystem_base_desktop,
    firewall_addon_hosting, nginx_static_domain, node_base, packages_base, puppet_boot_run, rsyslog_base,
    rsyslog_client, ssl_nginx, ssl_postfix, sysmon_base, user_desktop, user_desktop_sudoer.
  - All validate. Their reviews are stale until they run on the new baselines (the item 9 list).
  - rsyslog_base keeps its #23 expectation until item 7's change.
- **Tests:** test_harness_gate and test_record_green's fake ssh stubs follow the new commands (78 passed).

## 2026-12-15 — Items 6 and 7: the foolproofing passes, installer-built baselines, the agent-path sweep; stopped for HQ
- **Foolproofing:** five passes by fresh agents given only the page draft and the script, on stock Ubuntu 24.04.5 and
  26.04.1 cloud images (planned kinds inst2404 and inst2604; STOCK_v2 carries the lab master's name in cloud-init's hosts
  template, standing in for production DNS).
  - Passes 1-3 found script and page defects, each fixed and pushed.
  - Pass 4 found minor points only, all fixed.
  - Pass 5 was clean on both releases.
  - Desktops and RHEL had no stock image. Their path ran in the baseline rebuilds, which found that Ubuntu 24.04
    desktops have no curl: the page gives desktops `wget`.
- **Baselines:** eight kinds were rebuilt with the installer at their tested agent versions (nodes.yml). The main 24.04
  node is prepared for P8NODE_BASELINE_GREEN_v7, whose snapshot is Salatiel's. The static resolv.conf is dropped there
  (HQ 2026-12-14 (2) ruling 3).
  - The installer's secure_path edit stays on every rebuilt kind, as production's installer makes it. That point is put
    to HQ.
  - dc and the Puppet-server kinds are not rebuilt.
- **The sweep:**
  - **#48 (rsyslog_base):** the agent's own ssldir from the module fact infra_populi_agent.
    - Before: APPLY_FAILED on the installer-built 26.04 node (F1 reproduced).
    - After: ALL_PASS on 26.04, 24.04 and RHEL 9.
    - Reviews: PASS (Phase 1 on round 3, both FAILs on the row's wording; Phase 3 on both platforms).
  - **The lab tools and 15 sets:** read the agent's settings.
  - **The ssldir-copy fixture:** copies the agent's own ssldir.
  - **The hashman example:** asks for its lock; measured before and after.
  - **The MCollective orphans:** retired. They landed in 2f9cd024 under row #48's message (a background commit took
    them while they were staged; 9da9814b records it).
- **New escalations:** mariadb_server.datadir-2604.md (F3 on 26.04, AppArmor) and filesystem_base.locale-reboot.md
  (found by the passes).
- **Report:** escalations/hq-2026-12-15-3-leg1-report.md, with the sweep table, the re-run list and FOR SALATIEL.

## 2026-12-15 — HQ 2026-12-15 (5): rulings on the leg-1 report, and leg 2
Salatiel took P8NODE_BASELINE_GREEN_v7 (UUID 3c2295a5-ff0e-4884-90a9-1e26a84fc819, checked in VirtualBox's list).
- **Item 1:** the inventory's ubuntu kind points at v7 (nodes.yml, revert_node.sh's header, CLAUDE.md, the tool tests'
  fakes). v7 is v6 with its agent reinstalled by util/install-puppet-node.sh (ssldir /var/lib/puppet/ssl), the
  installer's sudo secure_path edit and systemd-resolved's stub resolv.conf.
- **Item 2:** Salatiel authorises the advisor to run the compile bundle's install step: start the master only, then
  `fleet_compile_bundle.sh ~/p8-bundle/infra_populi-compile-bundle.tar.gz`. The bundle and ~/p8-bundle/labels.tsv are
  never read on the laptop. The compile runs with three fact sets, results by label only, under COMPILE RESULTS; the data
  is then removed from the master and the removal confirmed. No wait for HQ.
- **Item 3:** prod_compile_export.sh hands its output directory to the caller (it was root's, mode 0700), with a test.
- **Item 4:** filesystem_base's locale is fixed under policy B. The check: after a real reboot on 24.04 and 26.04 the
  configured locale is in effect and the next agent run changes nothing. Preferred form: no release condition (writing
  through the link) if it passes; else a condition that leaves releases before 24.04 as they are. A documentation-list
  row: a defect production has today.
- **Item 5:** F3 on 26.04: mariadb_server writes its own AppArmor rule for a moved data directory, as mysql_server does.
  One correction round; if it does not pass, a documented limit instead.
- **Item 6:** the installer keeps the sudo secure_path edit (production's convention). This replaces HQ 2026-12-14 (2)
  ruling 3 on that edit; the resolv.conf part of that ruling stands. The export tests may use the laptop agent's Ruby
  and skip cleanly when it is absent.
- **Item 7:** re-run now the 14 changed sets and mariadb_server on 26.04, on the new baselines. The full pass on
  installer-built baselines is the last step of this stage.
- **Item 8 (leg 2):** util/install-puppet-master.sh as proposed (the Puppetfile at the repository root, the common.yaml
  template) with its page draft; a foolproofing rehearsal on a stock 26.04 cloud image (a master built, one
  installer-built node signed, a clean first run), repeated until one clean pass; rsyslog_server's two opt-in parameters
  (off by default) and util/rsyslog-check.sh with its page draft.
- **Item 9:** wiki pages stay local. Stop for HQ with the compile results, the rehearsal's passes and defects, the drafts.

## 2026-12-17 — HQ 2026-12-15 (5): what was done, and the decisions it took
- **The fleet compile (item 2):** five passes, each installing the bundle, compiling 82 machines under three fact sets on
  the master alone and removing everything (checked every time). Passes 1-4 fixed the run itself, not the fleet: the
  filter's "other" now shows a message's shape in Puppet's own words (a vocabulary from Puppet's source), continuation
  lines join their error, a scrubbed common.pp value keeps its structure and keys, the passwd-layer stand-ins take the
  parameter names passed to them, and a file meaningful_puppet's code reads but its repository lacks gets an empty
  stand-in. Pass 5: 28 of 82 compile, the same labels under all three fact sets. Results:
  diagnosis/fleet_compile_2026-12-15.md (labels only).
- **Decision: common.pp is part of the compile environment, scrubbed.** It holds 40 of the 41 site variables the node
  files read. The plan's "existing filter" leaves top-level files out; without it every machine would fail on undefined
  variables. Its 4 secret-looking values are replaced leaf by leaf (the export's rule), on the lab master only for the
  run's length.
- **lab_power.sh up --master-only:** HQ asked for the master only; `up` also starts the apt cache and reverts the node.
- **Item 3:** prod_compile_export.sh hands the directories it creates to the caller.
- **Item 4, local change #49:** the preferred form (`links => follow`) did not pass: Puppet 8 replaces a link with a file
  even with links => follow (measured). The fallback HQ named: on Ubuntu 24.04 and later the setting goes to
  /etc/locale.conf and /etc/default/locale is systemd's link. Cutover row 24.
- **Item 5, local change #50:** passed in the first round.
- **os_branches.py:** an exec's `unless =>` is not a branch; `<OS test> and <parameter test>` is decided by its OS terms
  (the parameter term is the fixture's, judged by the reviewer), and an earlier arm's reduced condition makes a later
  arm undecided. Found by mariadb_server's 26.04 review, which could not record a verdict.
- **Item 8, the master installer:** drafted by a subagent from the proposal, then rehearsed by fresh agents.
  - Decision (the draft's, kept): Forge modules go to /etc/puppetlabs/code/modules, apart from the infra_populi
    checkout, so r10k never purges the module (the lab's layout lets it). r10k pinned 5.0.3.
  - Pass 1 found: apt-daily restarted every few seconds on 26.04 by apt's udev rule (a VM's virtual battery), so three
    runs failed on apt's lock; both installers now mask the jobs (--runtime) for their whole run. Also: every Error:
    line shown; rust-coreutils' install cannot copy /dev/stdin over an existing file; the node installer keeps a
    pending request on a rerun.
  - Pass 2: the master built on its first run; minor page gaps, and the CA's names lacked puppet.DOMAIN.
- **rsyslog_server's opt-in parameters:** class_rulings.txt; plan required_external firewall. The apparmor variant
  showed that rsyslog (user syslog) cannot create a log root in root's directory: the page names that operator step,
  and node fixture p8test_log_root_dir stands for it.
- **The stop:** rsyslog_server's Phase 1 review FAILed: the rubric has no form for an HQ-ruled interface addition
  (escalations/rsyslog_server.ruled-interface-addition.md). Under batch-12 ruling 5 the leg stops for HQ; rehearsal pass
  3, 11 of the item 7 re-runs, rsyslog_server's Phase 3 reviews and the check script's lab measurement are not done.
  Report: escalations/hq-2026-12-15-5-leg2-report.md.

## 2026-12-17 — HQ 2026-12-17, rulings on the leg-2 report
- **Ruling 1, the ruled addition:** a third registry form (rules/ruled_additions.md, marker `; ruled additions: #N`)
  for a class change Salatiel or HQ rules on its merits. The reviewer accepts it when the row cites the ruling by date,
  the change is opt-in and the compiled catalog with it off is identical to before (digest compare:
  `.codex_state/tools/ruled_addition.py digest <class> <before-ref>`, 4 compiles, fixture and defaults on Debian and
  RedHat facts), a check shows it on, and the header names it. It differs from the escalation's option 1 in substance:
  option 1 asked for a ruling reference only; the ruling adds the off-proof and the on-check. rsyslog_server's two
  parameters are #1.
- **Ruling 2, stop rule for this stage:** a Phase 1 FAIL stops work on that class and what depends on it; unrelated
  work continues; every FAIL is in the report. This amends batch-12 ruling 5's "only a Phase 1 FAIL ... stops
  everything" for this stage.
- **Ruling 3:** resume rsyslog_server's reviews, the lab check of util/rsyslog-check.sh, rehearsal pass 3.
- **Ruling 4:** the master installer's module layout (Forge modules in /etc/puppetlabs/code/modules, apart from the
  infra_populi checkout) is approved.
- **Ruling 5, the compile's next passes:** firewall conversion (`action` to `jump`, a leftover fails the check); the
  bundle's modules.txt may be read (names and versions); a draft site Puppetfile under .codex_state/lab, installed in
  the compile environment only, moving to the site's repository at cutover; the passwd stand-in declares the users node
  files require, generated on the master, never printed; the filter may print identifiers, never values; labels per
  cause.
- **Ruling 6:** the full pass on installer-built baselines (v7) replaces the 11 pending re-runs. A set unchanged since
  its last passing review: one reviewer run per platform. A changed (stale) set: author and reviewer runs.
- **Ruling 7:** the installer draft's open questions go to Salatiel under FOR SALATIEL, who answers directly.
- **Ruling 8:** stop for HQ after the full pass, with the compile results; what a compile pass needs from Salatiel goes
  under FOR SALATIEL and work carries on.

## 2026-12-17 — HQ 2026-12-17: what was done
- **Ruled addition #1 (rsyslog_server):** off-proof IDENTICAL (diagnosis/ruled_additions/rsyslog_server.3b639e8d.txt;
  every resource digest equal in 4 compiles); on-checks ALL_PASS on 24.04 and 26.04; reviews PASS (Phase 1, Phase 3 on
  both platforms). The tool reverts the node first: compile-only reads the default node's facts.
- **util/rsyslog-check.sh** measured in the lab (server, client, and both failing as they should):
  diagnosis/rsyslog_check_2026-12-17.md.
- **Rehearsal pass 3: clean** (master on its first run, node signed, first run and reboot check clean); five page gaps,
  fixed in the local wiki drafts (diagnosis/master_rehearsal_pass3_2026-12-17.md).
- **The fleet compile, passes 6-12:** every failure understood (diagnosis/fleet_compile_2026-12-17.md).
  - Decision: no stand-in for a name a node statement uses or a module's main class; each broke compiles that were
    otherwise right (pass 9: the whole environment; pass 10: gitlab on 6 machines).
  - Decision: the OpenVox 8 fact sets carry the lab agent's `service_provider` (systemd): it is what an OpenVox 8 agent
    sends, and the exported Puppet 5 value is the cause of the openvpn_server failure, kept visible in the exported set.
  - Cutover rows 25-29.

## 2026-12-18 — HQ 2026-12-18: the documentation standard (every wiki page from now on)
Salatiel's verdict on the three drafts: technical documents with too much how and why; wanted: procedural pages the
reader follows and pastes. The work runs only while reviewer runs are in the background, never uses the lab, changes no
class, script or engine (a page that needs a script change reports it), and stays in the wiki repository (local
commits, no push); it does not pause the full pass.
1. Shape: one sentence on what the reader ends up with, a short "You need" checklist, numbered steps, then the bottom
   sections of point 5.
2. Each step: where it runs (master, node, your computer), one copy-paste block, one line on what the reader should see,
   taken from the rehearsal logs, never invented.
3. Every sentence outside a step passes the test: would a reader who follows the steps stop, or break something,
   without it? If not, it goes. Cut: how the scripts work inside, why a decision was made, lab measurements and
   timings, option lists in the main flow. Kept: a warning where skipping it breaks something.
4. Copy-paste: the values the reader chooses are set once as shell variables in the first block of each terminal, and
   every later block pastes unchanged; a new file is written with tee and a heredoc, an existing file's edit names the
   file and gives the exact block to add; no command inside a sentence; mind "$" in Puppet code inside heredocs.
5. Bottom, trimmed: "If a step stops" (a few lines), options (one line each, or --help), and on the rsyslog page the two
   parameter tables.
Applied to Node Configuration, Puppet Master Configuration and Rsyslog Centralized Logging (wiki f867f54). The next
rehearsal after the full pass runs each page by paste only.

## 2026-12-18 — the full pass: inst2604 mapped to the 26.04 platform
node_base's 24.04 review ran ALL_PASS but could not record its verdict: its 26.04-only arm (local change #30,
node_base.pp:157) was no longer "not run on this platform", because inst2604 (the installers' rehearsal kind, status
planned, added 2026-12-15) was mapped by no platform and so counted as a default-platform kind. A 26.04 kind belongs to
the 26.04 platform: nodes.yml maps it there (no set runs on it), and a test keeps every kind of a non-default platform's
release on that platform (3bfcafed). The review is dispatched again.

## 2026-12-19 — HQ 2026-12-19: Salatiel's review of the second wiki drafts (parts A, B, C)
- **Part A, applied (wiki 714a453, local):** values and commands never share a block: each terminal's values go in a
  block of their own, edited and pasted first. Node page: no fingerprint step (signing is by name); step 1 refuses to
  overwrite an existing node file; one line says the certificates are in /var/lib/puppet/ssl. Master page: the answers
  file is the main path, a commented values block with the whitelist and ssh-rsa warnings beside their values; the
  interactive run is one line under Options; follow-up 1 applies only over the installer's empty passwd_common; each
  sed is followed by a command that prints the changed line; "common.yaml is written once" and "the master's agent
  does not run on its own" stay. Left cut: the http2 note, the r10k deprecation warning, the Java heap sizing, the
  rotation diagram, the Desktop link.
- **Part B, decided, made after the stop when HQ orders it, in one batch:** script changes 1-4 accepted: (1) "bash" in
  rsyslog-check.sh's hint; (2) the rsyslog classes install rsyslog-check.sh; (3) an installer option for hashman_web
  and puppet_backup; (4) a --set-password mode. Then a paste-only rehearsal of the three pages.
- **Part C, for the stop report:** the option names and the class change for 1-4; what declaring rsyslog_client on the
  log server does (a compile after the pass; a page warning if it breaks or loops); that the four verdicts recorded
  before 3bfcafed are unaffected and how that was checked; the rehearsal after the batch re-registers a node on a
  machine that still has its old certificate under /var/lib/puppet/ssl.

## 2026-12-19 — HQ 2026-12-19 (2), (3): the pass's order, the RHEL revert's timeout, commit batches
- **(2)** Do not wait for a faster link. Order: the 26.04 reviews, then the 63 sets on 24.04 without RHEL runs, then the
  22 with RHEL runs. At the RHEL sets, if the metadata refresh still does not fit in 600 s, raise revert_node.sh's dnf
  timeout and record it; first report whether every revert downloads the same metadata again and, if it does, what
  refreshing it once in the RHEL baseline would take. No baseline changes without HQ.
- **(3)** FOR SALATIEL printed in full. Verdicts are committed in batches of about 20 for the rest of the pass (each
  commit runs the pre-commit suite).

## 2026-12-19 — HQ 2026-12-19 (4): Salatiel's answers on the installers
1. The installer writes the first administrator into passwd_common when it writes that class (script change 5,
   accepted); master follow-up 1 then leaves the page.
2. Production pulls the node files over HTTPS (puppet-nodes on the site's GitLab) as the deployment user; git asks for
   a user and token at every pull and nothing is stored. Such a credential is never read from a file and never stored.
3. puppet_backup runs nightly in production; its archives are 0644 under 0755 directories: a real defect, fixed under
   policy B with the directory and archives readable by root only.
4. Hashman's test mode stays until --relay.
5. Releases are branches named release-X.Y.Z, not tags; feature branches merge into the next release branch.
6. Updates are --ref release-X.Y.Z; staging moves first, production later.
For the stop report, as proposals (no change now): the installer's behaviour with an HTTPS repository that asks for
credentials, in an --answers run and an interactive one, and a proposal; the default with no --ref and whether --ref
with the same branch name updates an existing checkout; puppet_backup's before and after checks.

## 2026-12-19 — HQ 2026-12-19 (5): compile answers; the standing rule on site-specific code
1. The Splunk tokens are site keys (production's site Hiera; never infra_populi or its common.yaml template). The lab's
   compile Hiera gets placeholder values for the key forms looked up. No value leaves production.
4. m011, m069: the class named like a node statement is renamed by adding _config, never the node statement: a
   conversion rule in the lab copy, and cutover row 26.
5. recursive_file_permissions 0.6.2 is tested as it is: in the final compile pass, then one apply on a lab node after
   the full pass; report before proposing a replacement.
- **Standing rule (Salatiel):** opinionated and site-specific things stay out of infra_populi and go into the site
  module (meaningful_puppet). infra_populi holds only what anyone needs to run the module.

## 2026-12-23 — The RHEL revert's dnf timeout raised to 5400 s (HQ 2026-12-19 (2))
- HQ asked for a report before raising the timeout. The answer, measured on P8LAB_RHEL9_BASELINE_v6: every revert
  downloads the same metadata again.
  - The snapshot's cache, 315 MB refreshed 2026-12-15, is always past its expiry. metadata_expire is 86,400 s on the
    Red Hat repositories.
  - Red Hat publishes new metadata most days: BaseOS and AppStream were both new on 2026-12-23.
- One refresh with the revert's own steps took 3281 s and 330 MiB (about 105 KB/s on this uplink), well past the
  600 s of 2026-11-24.
- revert_node.sh's DNF_TIMEOUT_SECONDS is now 5400 s, with its test updated. On this link a RHEL revert costs about
  55 minutes.
- A one-time refresh in the baseline would take about 55 minutes plus an offline snapshot. It would not end the
  per-revert download unless the expiry also changes (a baseline change). That option and a revert that keeps the
  snapshot's cache are in the stop report for HQ. No baseline was changed.

## 2026-12-24 — The RHEL revert's dnf transfer limit loosened (HQ 2026-12-19 (2), continued)
caching_nameserver's 24.04 review (20261224T002855Z) failed in the rhel variant's revert. makecache stopped after about
an hour with Curl error 28 on BaseOS's filelists (dnf.log, 2026-12-23T23:52:42Z). dnf's defaults abort a transfer that
runs below 1000 B/s (minrate) for 30 s (timeout), and this uplink dips that low. The revert's makecache now passes
--setopt=minrate=1 --setopt=timeout=300, so a transfer aborts only after it has stalled for 300 s. This is the dnf
timeout the ruling allows raising; its test is updated.

## 2026-12-24 — HQ 2026-12-24: after the interrupted full pass
- **Record of the pass:**
  - 26.04: 88 of 88 pass.
  - 24.04 without RHEL runs: 62 of 63 pass.
  - docker_container, extra_packages_el and the 20 unrun RHEL sets are "not run: link", not failures.
  - The six corrections (hashman_web, openvpn_domain, sftp_only, user, user_base, filesystem_apt) are accepted.
  - caching_nameserver is an open finding, not a defect and not a pass, until its re-run with named's log lines
    in the check.
- **Order of work:**
  - A (now): the final compile pass, the one lab apply of recursive_file_permissions 0.6.2, and the stop report with
    COMPILE RESULTS, FOR SALATIEL and the part C items. None of it waits for the RHEL leg.
  - B (tool, option (b)):
    - The revert keeps the snapshot's metadata; the baseline is not changed. Record the rule and the date of the
      baseline's metadata.
    - A set whose packages cannot come from a cache (docker_container, or a RHEL set that still does not fit) gets
      a raised harness agent-run limit, recorded per run. It changes how long the tool waits, not what is tested.
  - C (script batch, right after the stop report, not waiting for HQ):
    - Script changes 1-5, with the option names proposed in the report.
    - The puppet_backup fix (policy B) and the rsyslog classes installing rsyslog-check.sh (ruled addition),
      through the normal gate on 26.04 and 24.04.
    - Page fixes:
      - the answers file is written by a heredoc (no ANSWERS variable, no restriction on ');
      - master follow-up 1 goes with script change 5, and what remains refuses an empty admin name;
      - node step 1's guard looks for the node name in all of nodes/, and one compile shows what two statements
        for one node do.
    - Left as they are until HQ rules: the nodes repository credentials, and the default when no --ref is given.
  - D: a paste-only rehearsal of the three pages, including registering again a node that still has its old
    certificate. Then stop for HQ, or earlier if a gate fails twice.
  - E (lab time left over):
    - the 20 unrun sets, extra_packages_el and docker_container, under B;
    - caching_nameserver again, with named's log lines in the check.
    A set that still cannot finish stays "not run: link", with no looping.

## 2026-12-24 — B: the RHEL revert keeps the snapshot's metadata; a set may raise the agent-run limit (HQ 2026-12-24 B)
- **The rule.** revert_node.sh no longer refetches dnf metadata on a RedHat node. It loads the snapshot's cache with the
  expiry off (`dnf makecache --setopt=*.metadata_expire=-1`, downloading only what the cache lacks). It then touches the
  cached repodata files, as libdnf does when it finds metadata current, so the agent's own dnf calls take the cache as
  fresh for the run (metadata_expire 86,400 s).
  - The baseline is not changed. P8LAB_RHEL9_BASELINE_v6's metadata is dated 2026-12-15 (BaseOS revision 1797332471,
    AppStream 1797333509).
  - Classes resolve packages against that day's repositories; Red Hat's CDN keeps the packages of older metadata.
  - The date is in revert_node.sh (RHEL_SNAPSHOT_METADATA) and printed by every RHEL revert.
  - The first real revert under the rule is its measurement (its REVERT_METRICS). A hand restore of the RHEL snapshot to
    measure it first was refused by the session's permission classifier and not worked around.
- **The agent-run limit.** A set whose packages cannot come from a cache (docker_container's HTTPS repository, a RHEL set
  that still does not fit) may declare `apply.agent_timeout` (601 to 5400 s) with `apply.agent_timeout_why`.
  - The public runner passes it to every mode (`BEHAVIOUR_AGENT_TIMEOUT` for a command; the lab's harness hook sets the
    harness's AGENT_TIMEOUT_SECONDS from it).
  - Each run's record names it (`apply.agent_timeout_s`, null for the default). It changes how long the tool waits, not
    what is tested.
  - No set declares it yet: each one that needs it gets it in E, with its reason.

## 2026-12-25 — HQ 2026-12-24 (2): E starts now; the revert starts the apt cache; rulings on the stop report
- **The ruling (HQ 2026-12-24 (2)), in short.**
  1. E starts after the "two statements" compile and the C/D report, with no power-down and no wait for HQ. Option (b)
     stays in force. First, revert_node.sh starts the cache VM and waits for its port, if that takes under an hour.
  2. On stop report section 4:
     - the names of script changes 1-5 are accepted;
     - the HTTPS nodes repository is accepted, with every prompt (git's user and token) right after the answers;
     - no --ref: no default guess; the first install takes the release from an answers key, and while no release-*
       branch exists the message says so;
     - the ' refusal in hashman_company and hashman_mailfrom stays, said in the answers block's comment, and the
       template fix goes on the clean-up list.
  3. On section 5:
     - accepted any time: the warm-up step for heavy sets, variant_params.py's two forms, and a wrapper's correction
       triggering its base class's coverage review;
     - accepted after E: the six set texts, and filesystem_base as rsyslog_client's required base, with their runs on
       both platforms;
     - clean-up list: a Hiera variant per run, and spot's display on 26.04.
  4. Stop for HQ when E ends, with the C/D report and E's results. The six FOR SALATIEL questions stay open.
- **Done for 1: revert_node.sh and the apt cache.** On a Debian-family node, the revert starts the cache VM (nodes.yml
  services.apt_cache) if it is off.
  - The start goes through `lab_vm.sh start`, so the memory floor applies, under the revert's own lock. It happens before
    the node's restore, so the two boot together.
  - Before apt runs, the revert waits up to 180 s (P8_CACHE_TIMEOUT_SECONDS) for `systemctl is-active apt-cacher-ng` on
    the cache.
  - A cache that does not start or does not answer is a warning, never a failure: apt goes direct, as ruling 6 has it.
  - A RedHat revert does not touch the cache. A cache that is already running is left alone.
  - REVERT_METRICS gains `cache_started`.
  - Why: on 2026-12-24 the cache was off while runs reverted nodes. The node's own probe then said DIRECT, and every
    package came over the slow uplink.
  - Tests: test_revert_node.py, 5 new tests; 56 pass.

## 2026-12-25 — HQ 2026-12-25: rulings on the C/D and E reports; the run record keeps the revert's metrics
- **The ruling (HQ 2026-12-25), in short.**
  - Accepted: the full pass (88 of 88 on 26.04, 63 of 63 on 24.04 without RHEL runs, 22 of 22 with them) and its
    correction rounds. The approval summary is printed for Salatiel; the tag waits for his approval.
  - caching_nameserver's finding is closed as environment; the journal diagnostic stays in the check.
  - Accepted, my two process fixes: a delegated lab step that waits gets a timeout of its own, and checking a delegated
    lab task includes `lab_lock.sh holder` against the task's last log time.
  - Accepted: REVERT_METRICS in the run record, and the InRelease signature check in the revert's cache path.
  - Order of work: A scripts (a stale Hashman lock under --set-password; measure setpwint's lock on two exit paths; the
    two installer changes of HQ 2026-12-24 (2) 2), B pages, C a paste-only rehearsal of what D did not cover, then stop
    for HQ with the pages' final commit; D (the six set texts, filesystem_base as rsyslog_client's base) may run while
    waiting. Clean-up list: the post-quantum key-exchange warning after ssh hardening.
- **Done: REVERT_METRICS in the run record.** The lab provider (behaviour_lab.py) puts each revert's whole REVERT_METRICS
  line, as a dict, in the run record's node entry (`nodes.<role>.revert_metrics`, null when the revert printed none).
  `apt_mirror` stays where it was.
- **Done: the InRelease signature check.** When apt through the lab cache reports an InRelease whose signatures were
  invalid, the revert prints `BAD_INRELEASE <url> ...` with the cache's file for it (a find under
  /var/cache/apt-cacher-ng, read-only), writes the same into the cache-failure log, and lists the URLs in REVERT_METRICS
  (`apt_bad_inrelease`, [] otherwise). apt has already refused such a file; the revert goes on directly as ruling 6
  has it. Moving the cached file aside stays a step by hand on the cache.

## 2026-12-25 — HQ 2026-12-25 A.1 and A.3: a stale Hashman lock; the release answer; git's prompts after the answers
- **A.1, a stale Hashman lock (util/install-puppet-master.sh).** Hashman's pp_auth.py takes /tmp/pp_auth.lock (a
  directory holding its copy of the database) before it prompts. Before each setpwint attempt, and before the install's
  Hashman step, the installer checks it: when the lock exists and no pp_auth.py process runs, it is moved aside to
  `/tmp/pp_auth.lock.stale-<UTC>` (never deleted) and one line says so. When a password is still not set and a lock is
  held, the message names the lock (and how to see its holder), not the account. Both password paths go through one
  function, hashman_setpwint. Whether a reboot clears the lock is measured in the lab (A.1's report).
- **A.3, the release (HQ 2026-12-24 (2) 2).** A new answer key, `release`: the first installation deploys the branch,
  tag or commit it names (--ref, when given, wins). There is no default guess any more. Without one, the installer
  stops and lists the repository's release-* branches, or says there is none yet. A name the repository does not have
  stops it the same way. A re-run without --ref leaves the deployed checkout where it is. The interactive run shows the
  release-* branches and asks for it.
- **A.3, git's prompts right after the answers.** An https nodes_repo is cloned right after the answers and the relay
  password, before the long steps: the installer says that git may ask for a user and token and that nothing stores
  them, clones with `-c credential.helper=` from the terminal into /root/install-puppet-master.nodes (0700), and the
  layout step moves it into manifests/nodes for the deployment user. Without a terminal git never prompts
  (GIT_TERMINAL_PROMPT=0) and a failure says to run in a terminal. A nodes_repo URL carrying a user or token is refused
  among the answers. SSH and local URLs are cloned at the layout step as before (no prompt).
- Tests: test_install_puppet_master.py, 66 pass (19 new: functions run alone with fake git, pgrep and pp_auth).

## 2026-12-25 — HQ 2026-12-25 (2): the rest of the wiki in batches; the tools of batches 1 and 2
- **The ruling (HQ 2026-12-25 (2)), in short.** Every page of the 2026-12-15 audit not done or retired, and the new
  pages accepted then, to the standard of 2026-12-18 as amended 2026-12-19, in five batches of local wiki commits. On top
  of the standard: general only (placeholders); one shape for a class page; long manual procedures stay paste blocks,
  with a per-page note of what a script would remove (Salatiel decides on scripts); generated pages come from a tool in
  the repository; every Puppet example compiles on the lab master (one apply unless it matches a reviewed run); every
  bash block passes bash -n and is run as written before its page is done. After each batch, its pages are copied to
  .codex_state/wiki_drafts/<batch>/ and pushed for HQ, with a short report, and the next batch starts. The lab checks
  come after C of HQ 2026-12-25 and before D; batch 5's CA test runs on a rehearsal master only.
- **util/run-puppet-agent.sh** (batch 1, "Launching agent runs ... using SSH"): the old page's inline script, shipped:
  `--user USER [--domain DOMAIN] [--port PORT] NODE`, as root on the master; a node needs a certificate signed by this
  CA (its signed/NODE.pem); ssh as USER with BatchMode and accept-new; `sudo -n /opt/puppetlabs/bin/puppet agent -t`;
  agent exit 0 and 2 are success, 4, 6 and 255 are named. Tests: test_run_puppet_agent.py (fake id, sudo and ssh).
- **.codex_state/tools/wiki_pages.py** (batch 2): `classes [--approval FILE]` prints the class table from the manifests,
  the check sets, the approval report and nodes.yml; `hiera` prints the Hiera reference from every lookup() in
  manifests/ and the master's common.yaml template. Each generated page names its command at the top. Tests:
  test_wiki_pages.py (fixtures only).

## 2026-12-25 — HQ 2026-12-25 (3) and (4): the order after C; Salatiel approves the full pass
- **(3)** A, B and C accepted as reported (hq-2026-12-25-abc-report.md), with local change #52 and the four accepted
  items. Order: the lab checks of wiki batches 1-4 (compile and apply each example, run each bash block as written);
  batch 5's CA test on a rehearsal master only, then its script and page; then D. A block or example that fails because
  the page is wrong: fix the page, re-run it, note it. Held (record and move on): the findings in wiki_drafts/README.md,
  every script note (no new scripts), the Moving page's Puppet 5 step, the HTTPS credential prompt test. Corrected
  drafts go to .codex_state/wiki_drafts/ per batch; nothing goes to the wiki. One stop report when 1-3 are done or
  blocked.
- **(4)** Salatiel approves the full pass (2026-12-25), as summarised in approval_report.md. Recorded in
  rules/salatiel_decisions.yml (`full_pass_approved`); the approval report shows it in its summary (approval_report.py
  `full_pass_lines`, with a test); tagged `full-pass-approved`. It does not pause the pass or change (3)'s order.

## 2026-12-26 — two tool defects found by the wiki's batch 1 lab check (HQ 2026-12-25 (3))
- **convert_consumers.py never walks a .git directory.** On the Moving page's run, `convert` rewrote three files of
  the nodes checkout's own git data (logs/HEAD, logs/refs/heads/master, COMMIT_EDITMSG). Git kept working, but 3 of the
  9 reported changes were git's. Now any .git directory is skipped, by `convert` and by `check`. Test:
  test_a_git_repositorys_own_data_is_never_touched_or_reported.
- **lab_exec.sh's detach guard leaves comments out** (hooks/lab_ssh_guard.py `detaches`). A page's values block was
  refused because its comment "(at most 20)" read as the `at` command. A comment runs nothing; the next line still
  counts, and so does a detach before a comment on the same line (tests in test_heavy_and_node_files.py).
- **Also recorded from the same check, not changed:** the master installer's update path (`--ref`) on a master with a
  relay asks for the relay password again. Without a terminal, `--answers <saved answers> --ref main` stops: "The relay
  password is read from the terminal, and there is none". Updating the rehearsal master to main needed a terminal (a
  pty, the lab's fake relay password). Before HQ decides on it, it is a candidate for the clean-up list.

## 2026-12-26 — HQ 2026-12-26: Salatiel's review of the 24 drafts; items 3 and 11 done
- **The ruling (HQ 2026-12-26), in short.**
  - Every section of the 24 drafts is good. It does not pause the pass.
  - Pages (no lab): the Node page sends desktops to the Desktop page first; User management says what to do with a lock
    left behind; the Hiera reference says when to use it and that some required keys are read on one branch only.
  - Code, policy B through the gate on both platforms:
    - (4) mariadb_server's and openvpn_server's private keys not readable by other local users;
    - (5) filesystem_apt's surface lists name each release's OpenSSL library package, measured per lab platform;
    - (6) filesystem_apt with relevant_updates_method 0 removes the apt_check_updates cron.
    Then the MariaDB, OpenVPN and Security Updates lines.
  - VPN compression (7-9): three tests, no code change, then documentation row 6 corrected.
  - No new scripts; the script notes are closed (10). convert_consumers.py ships in util/ (11).
  - Proposals only (12-14): moving a Puppet 5 machine; the /opt paths; the branch for converted node files.
  - Waiting on Salatiel (15-16): the first release branch; the HTTPS credential test (prepared, he types).
- **Item 3 done:** wiki_pages.py's Hiera page opens with when to use it, and its legend says that some required keys
  are read on one branch only (test_wiki_pages.py).
- **Item 11 done:** convert_consumers.py and module_name.py moved to util/, the one source of each.
  - .codex_state/tools/module_name.py is now a loader of util/module_name.py, so every engine tool that imports it or
    runs it is unchanged.
  - fleet_compile.sh and fleet_compile_bundle.sh call util/; rename_scope.txt names the new paths; the tests are kept,
    with the tool's new path.
  - The Moving page's draft calls `$INFRA/util/convert_consumers.py`.
