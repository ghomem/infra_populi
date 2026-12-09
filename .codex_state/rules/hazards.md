# Pre-migration hazard checklist — SINGLE SOURCE (step 3.5)
<!-- Consumed by CLAUDE.md (@-import), the migrate-next skill (step 2) and the Codex prompt (the wrapper
appends this file to the runbook). Edit only here. Items 1-8: CLAUDE.md before 2026-10-27; items 9-13:
diagnosis G, approved by HQ ruling 12 (2026-10-26). -->

Run on EVERY class before the generation path starts — the plan cannot predict these.
`.codex_state/tools/pregate.sh <class>` mechanises items 1, 2, 4, 5, 6, 8, 9 and 14 (plus parse, lint, templates);
the rest are read from the manifest, its templates and the plan.

1. External custom types from modules whose Puppet-8/OpenVox compatibility is unverified. Check the module's
   declared Puppet compatibility on the Forge BEFORE installing: three blockers so far (puppet-network /
   puppet-filemapper, sysctl, leinaddm-htpasswd) declared Puppet 3.x-7.x and called APIs removed in Puppet 8
   (e.g. `Puppet.newtype`) — treat such a module as a category-1 candidate, do not install hopefully.
2. Anything altering node→master connectivity: OUTPUT chain policy/purge, default-drop, NEW-outbound
   to master:8140.
3. Class comments claiming a dependency or base — verify against code.
4. Undeclared runtime prerequisites: an absolute path consumed by file/cron/template/exec whose parent
   dir the manifest never declares. Mechanised (pregate `hazard4-prereq`, HQ 2026-11-11): file parents, link targets,
   local sources and exec/cron command paths (lookup() resolved against the master's Hiera) are checked against the
   clean-node inventory (`node_inventory.py`); a missing path that no class of the required_base closure declares,
   and that no `rules/provided_paths.txt` provider in the closure creates, is a finding → context-gap (plan fix).
5. OS-specific EXECUTION (exec/dnf/rpm/subscription-manager) without an OS guard. Note the guard
   inversion: an `unless`/`onlyif` whose command doesn't exist makes Puppet RUN the command.
6. stdlib-4-era functions removed in stdlib 9 (`validate_*`, `is_*`, ...).
7. Variables read from another class's scope with no local assignment/param/lookup (legacy dynamic
   scoping — compile failure on Puppet 8, "Unknown variable"). Repository-standard fix: `lookup()` of the
   matching Hiera key (found in user_samba's `$localdir`); the plan's risks column notes known carriers.
8. Baseline drift: local manifest (or a template/file it uses) differs from release-0.9.10
   (`.codex_state/tools/baseline.py drift <class>`). Baseline-sync it verbatim in its own
   `P8: baseline-sync <class> to release-0.9.10` commit first; escalate only if a synced template
   is shared with an already-Done class or the baseline needs newer dep content.
9. Exec idempotency: every `exec` needs `unless`/`onlyif`/`creates`/`refreshonly`, and the guard must be
   runnable on the node. Gate v2 holds an unguarded exec RED by design; one that is unguarded AT THE
   BASELINE is an upstream defect — escalate per class (HQ ck1 ruling 2), never add a guard silently.
10. Define params fixture present: `test_class.sh --render-only <class>` must succeed before any agent
    run (`classify_path.py` reports a missing one as context-gap).
11. Shared template/file: list every `template()`/`epp()`/`source =>` the class uses and whether another
    class consumes it (`git grep` in the baseline); a change to a shared one is beyond-target.
12. Package/service side effects on the node: a class that installs packages or restarts services
    (ssh, nginx, mysql, networking) must not cut the harness's own SSH path — say how it stays alive. SSH
    rate limits (firewall_secure family): the harness and the reviewer multiplex over one ESTABLISHED connection
    (`.codex_state/tools/sshmux/ssh`), and the params fixture must whitelist the harness's SSH source as the node
    sees it (`ssh puppet8node 'echo $SSH_CLIENT'`: the static host-only 192.168.56.1 since the 2026-11-10 lab-network
    change; still re-check before dispatch).
13. Runtime-baseline drift of the node itself (apt lists, timers): the revert refreshes apt lists; anything
    else a class depends on that is not in P8NODE_BASELINE_GREEN_v5 is a fixture to declare, not to assume.
14. Module resources without the module's base class: the class uses a Puppetfile module's defines/native types
    (or `Exec['apt_update']`) but never declares that module's class, and the plan has no required_external for it.
    Production declares the base elsewhere; the harness needs `required_external=<module>` (advisor). pregate reports
    it (`hazard14-module-base`) and classify_path routes a class whose only finding it is to context-gap.
    Evidence: firewall needed Class['firewall'] for rule persistence (batch 1, 7bc4be6).

Also known (each cost a cycle):
- `internal_deps` in migration_plan.md is an Ubuntu-node projection, not universal (see the plan header).
- `r10k --force` purges the `infra_populi` module (r10k owns the moduledir the harness deploys into).
  The next harness run redeploys it; anything needing a catalog before that fails with the module missing.
- Ubuntu 26.04's coreutils are rust-coreutils (coreutils-from-uutils), and their `test` / `[` program differs from GNU's
  in permission tests (HQ 2026-12-09 (2) ruling 4; measured 2026-12-09 on p8lab-ubuntu2604 against GNU on puppet8node).
  - `-r` and `-x` ignore the caller's supplementary groups: an account in `sudo` gets "no" for a root:sudo 0640 / 0750
    file it can read / run.
  - As root, `-r` and `-w` follow the mode bits: a 0000 file is "not readable/writable" (GNU: yes).
  - `-s`, `-f` and `-a` behave as GNU's.
  A shell's builtin `test` / `[` is not affected. Affected is the program, reached by a Puppet exec's command, `unless` or
  `onlyif` under the default posix provider, or through runuser / sudo / env / xargs / find -exec. Never take a
  permission verdict from `/usr/bin/test` on 26.04: run the file, or test inside `sh -c`. Cost one cycle:
  filesystem_sec's 26.04 run. Our code's two direct calls are root guards that are not permission tests
  (mariadb_server.pp:104 `-s ... -a ...`, mysql_server.pp:109 `-f`), measured unchanged.
