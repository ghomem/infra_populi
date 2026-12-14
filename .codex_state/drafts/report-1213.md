# Report on HQ 2026-12-13 rulings (three messages) — for HQ

Three messages: HQ 2026-12-13 rulings 1-7, (2) rulings 1-4 and (3) rulings 1-7. This report takes them in that order,
then what came up on the way, the tool changes, and the skipped tests. One ruling comes back: mariadb_server's
data-directory guard ((3) ruling 5), with measurements and a working variant. The lab goes down when it is committed.

Before the lab came up, the laptop was checked after Salatiel's VPN session with its Puppet agent: the lab's ssh
aliases, vboxnet0 (192.168.56.1), VirtualBox 7.2.6, the repository and its hook were as before. /etc/hosts had been
rewritten (17:26, 4.6 MB), but it names none of the hosts the lab's VMs resolve through the laptop. `lab_power.sh up`
then worked over the host-only network.

## HQ 2026-12-13

### Ruling 1 — hashman_web's gunicorn.ctl: local change #40
- **The change** (cd873725, row 40): `ignore => ['gunicorn.ctl']` on the recursive copy of the web code, with a comment.
- **Before** on 26.04: run 2 set gunicorn's control socket from 0600 to 0644 and restarted hashman (author run
  20261213T191314Z, APPLY_FAILED; the harness the same).
- **After:** 26.04 (20261213T232648Z) and 24.04 (20261213T233645Z) are ALL_PASS. On 26.04, run 2 has only the plan's
  expected events: no gunicorn.ctl change and no hashman restart. 24.04 is unchanged.
- **Found by the first after-run on 26.04, and fixed as local change #41 (hashman_base, 2b637dfb):**
  - hashman's /sign answered HTTP 500 (20261213T194125Z, FINDINGS): pyOpenSSL 25.3.0 (26.04's python3-openssl) has no
    `crypto.sign`.
  - sign_OpenSSL now signs with cryptography, which pyOpenSSL is built on: `load_pem_private_key(...).sign(message,
    PKCS1v15(), SHA512)`. That is the same deterministic PKCS#1 v1.5 signature: on 24.04 both calls gave identical
    256-byte signatures over one key and message.
  - Policy B, one clear fix. Both after-runs above show `sign http 200`, `verify OK`, and `NOK` for the altered message.
- **The first before-run on 26.04 (20261213T190444Z) failed on CLOCK_SKEW:** p8lab-puppetserver2604 was 97.3 s behind,
  after its revert had passed. The laptop was within 3.5 ms of NTP. The re-run was clean; the cause is not determined.
- **Reviews:** {{REV_HW}}

### Ruling 2 — the fixture tool, and why rename_check missed the path (59a8477e)
- **The fix:** `write` (and `verify`) now give each run LOCALDIR as the lab has it now (`now_ctx`). With it, the four
  fixtures of the 12-12 report stay as they are. The leftover local params file variants/listed/firewall_secure_extra.json
  is deleted (local, never committed).
- **What the record had missed:** the regenerated record lists 118 params and 8 node fixtures. `verify` had walked 109:
  14 suite fixtures written after the move were never in it, so they were never proven. All are proven now (126,
  then 127 with the first release overlay). Four of them use the suite's throwaway placeholders, which the move's roles
  cannot rebuild; `write` now keeps such a fixture when it renders back to the local file in every run.
- **Why rename_check missed it:** it compares each file line by line against the tag. behaviour_move.py is excluded
  from the rename as a whole (its proof keeps the move's values), and the file that went wrong (fixtures_move.py) names
  no old form in its text: the value came in through `bm.context()`. A text comparison cannot see that.
- **The new check:** `rename_check.py --frozen-uses` follows such flows. Through the syntax tree, it finds each name of
  an excluded module whose value carries an old-name form, directly or through the module's own names, and every live
  (non-test) file that takes one. Each flow must be declared in rename_scope.txt: `old-name-api` for a module whose job
  is the old name (module_name), or `frozen-use <consumer> <module>.<name> -- how it maps it`. A test runs the sweep on
  the repository, so a new undeclared flow fails the suite.
- **The sweep found 26 flows:**
  - 20 from module_name, a mapper by design.
  - 6 from behaviour_move, through four readers:
    - fixtures_move.py: the reported bug, fixed.
    - manifest_compare.py's command line: 3 of 4 runs of backup/backup_rsnapshot differed on the path; now 4 equal.
    - phase3.load_set (validate, the reviewer's spot, the approval report): spot showed reviewers
      `/opt/puppet-infrastructure` probes. It now renders with today's path. view_sha keeps the move's frame, because
      moved.json's identities hash it.
    - suite_check: leaves LOCALDIR out, so it is unaffected.

### Ruling 3 — no read before boot has finished (9963d85e)
- **Where the early reads were:** the reviewer tool's fixtures check (review_class.py) read the node's NICs and
  accounts over ssh before its harness run, so it met nodes that were off or still booting. It happened five times, not
  two: 2026-11-21 to 2026-12-13, on puppet8node, p8lab-puppetserver, p8lab-gnome and p8lab-rhel9.
- **The fix:**
  - revert_node.sh, the way every reader reaches a node (harness, runner, reviewer, inventory), now waits for
    `systemctl is-system-running --wait` before any other read. It accepts running or degraded within 300 s, records
    the state, and otherwise fails with no state token.
  - The harness prints NODE_IDENTITIES right after its revert, and the reviewer's fixtures check reads them from there.
  - Tests cover both.
- **Could a check have passed because of an early read?** No:
  - An unreachable node makes the fixtures check an error, and all three verdicts that took one were recorded FAIL
    (user_lock 11-23, filesystem_yum 11-29, openvpn_domain 11-21).
  - In the two runs of the 12-13 report (hashman_base, openvpn_nm_connection), the recorded PASSes came from re-runs
    whose read met the previous attempt's applied node. That could hide something only if the class removed a real NIC
    or account. Re-judged today against the clean nodes (each reverted, then read), both are `ok`.
  - No other check reads a node except after a revert.
- **node_base's rhel failure:** it does not fit, as far as measured. After a revert, boot had finished on both kinds
  when revert_node.sh returned (rhel9 `running` at 391 s of uptime, ubuntu at 19 s). Both rhel failures (12-10 and
  12-12) were run 1 exiting 6. The failed resource cannot be recovered: the record keeps a 1.4 KB tail, the master
  stores no agent reports, and the node has been reverted since. The harness now prints the run's `Error:` lines, so
  the next failure will name it. A lead: rhel9's dnf-makecache.timer was due about 13 minutes after the revert, which
  can fall inside a run.

### Ruling 4 — nginx_frontend's send-timeout check and node_base's wording: at each set's next run (noted).

### Ruling 5 — mount_shares_desktop
- **Two open rows** (efbcefec):
  - The already-mounted path, with `accepted:` naming Salatiel's ruling and the evidence that no production statement
    declares the class.
  - The two share-data variants the review named (a share's domain; an empty cifs_version, CIFS 1.0), as an accepted
    gap of `shares`, for Salatiel's acceptance.
- **The tools learnt `accepted:`:**
  - An open row may carry `accepted: <who, when, why>` with its evidence instead of a lifting kind; the approval report
    groups such rows.
  - The engine's own validator lacked it at first, so the set's commit went in while `phase3.py validate` said INVALID
    (my command chain did not stop on it). It was fixed with a test in 15f03cbf, before any run.
- **Runs:** 26.04 (20261214T001234Z) and 24.04 (20261214T001934Z) are ALL_PASS; no check changed.
- **The one re-review:** {{REV_MSD}}

### Ruling 6 — coverage FAILs neither list could have named
- **The 12-12 report said "none". That was wrong.** Since the 12-09 report, five coverage FAILs named an item that
  neither list (os_branches, variant_params) could have named:
  - openvpn_server on 26.04: the br0 resolver (12-10).
  - mount_shares_desktop: the kdialog prompt (12-12).
  - mount_shares_desktop: the already-mounted path (12-13).
  - mariadb_server: the grants.
  - nginx_frontend_domain round 1: the TLS settings (prefer_server_ciphers, dhparam).
- **With the one before that, six since item coverage began.**
- **nginx_frontend_domain's three rounds:** two FAILs named items the lists carry (proxy_send_timeout,
  security_headers), and one (round 1, above) neither.
- **FAILs a list did name, for completeness:** filesystem_apt twice, and mount_shares_desktop's explorer parameter.
  node_base's was a run failure, not a coverage FAIL.

### Ruling 7 — items 4 to 7: ruled since by HQ 2026-12-13 (3), below.

## HQ 2026-12-13 (2) (65ae5c25)
- **The counts:** diagnosis/fleet_os_counts.md, counts only. 82 machines in 30 days: 36 on 22.04, 41 on 24.04, 1 on
  20.04, 1 on 26.04, 3 on RedHat (8.10, 9.3, 9.7).
- **The decision:** recorded in DESIGN_DECISIONS, with the planned kinds left unbuilt and their open rows standing.
- **Cutover row 18:** no-op agent run first for machines re-pointed on 22.04 or 20.04. Row 15 carries the decision.
- **packages_base's RHEL deferral:** its reason is corrected (salatiel_decisions.yml, appended; the finding's status line).

## HQ 2026-12-13 (3)
### (3) ruling 1 — filesystem_apt is Debian-only by nature: recorded in platform_scope.yml (65ae5c25).

### (3) ruling 2 — the 24.04 baseline
- **Recorded** (65ae5c25): the sudoers edit (nodes.yml, the ubuntu kind), and cutover row 19 (which PATH the
  monitoring server's call gets on a production node).
- **Lead 1, sudoers: not saz-sudo.** The baseline's /etc/sudoers is the sudo package's own file (1.9.15p5-3ubuntu5.24.04.4)
  with `:/opt/puppetlabs/bin` added to secure_path, dated 2026-01-12.
- **Lead 2, resolv.conf: yes.** The static /etc/resolv.conf is saz-resolv_conf 8.0.1's template, written 2026-02-17 18:38
  by dns_client's harness runs. dns_client's migrate commit followed at 19:09, before the baseline was taken.
- **The list against a stock 24.04 cloud image:** {{BASELINE_LIST}}

### (3) ruling 3 — openvpn_domain on a 26.04 node with a short hostname
{{OVPN}}

### (3) ruling 4 — mysql_server: the overlay is built; the 26.04 run shows my item-5 statement was wrong (back to HQ)
- **Built** (024ff67b, with tests and the full suite):
  - `releases/<os name>-<major>/<class>.json` in a params directory overrides the named keys for nodes of that release.
    The runner reads the release from Facter; the harness reads it from the inventory.
  - Checks take a value from the run's effective parameters as `{{PARAM:<key>}}` (or `|re`).
  - No lab names: the key is the OS release.
- **The sets** (ef89530c): mysql_server and mysql_db take the version from the run.
- **Runs:** on 24.04, both ALL_PASS (20261213T235223Z, 20261214T000524Z). On 26.04, both APPLY_FAILED (20261213T234645Z,
  20261213T235917Z): `apt-get install mysql-server-8.4` returned 100.
- **Measured:** 26.04 has no `mysql-server-<version>` package. Its 8.4 server is `mysql-server` (8.4.13.1); on 24.04,
  `mysql-server` is a metapackage over mysql-server-8.0.
  - My 12-12 statement that "a 26.04 node passes `version => '8.4'`" was an inference from the archive's version, not a
    measurement. Cutover row 21, built on it, is marked under correction.
  - No value of `$version` installs MySQL on 26.04, so the class itself must change, with more than one reasonable
    design.
- **The options and my recommendation** are in escalations/ubuntu-2604-pass-escalations.md item 5 (b2ece5b3):
  1. `$version` optional, with `mysql-server` when absent — recommended.
  2. `mysql-server` everywhere.
  3. The name by release.
  4. Not run on 26.04 until production needs it.
- **Until HQ rules,** the class, the sets and the overlay stay as committed.

### (3) ruling 5 — mariadb_server: back to HQ (c7af5b8c)
- **The ruled guard (run only on an empty directory) cannot work.** Measured on p8lab-ubuntu2604; the details are in
  escalations/ubuntu-2604-pass-escalations.md item 6, "Back to HQ".
  - puppetlabs-mysql 17.3.0 writes my.cnf (`datadir = /var/lib/mysql`) and creates /var/lib/mysql before it installs the
    package.
  - The package's postinst then starts mariadbd on that directory, which writes its InnoDB files there but no system
    tables.
  - So the directory is never empty when the class's exec would run. The exec was skipped, and the module's root-run
    install-db failed under AppArmor as before (harness 2026-12-13 21:28).
- **Measured on the same node:** with the server stopped, `runuser -u mysql -- mariadb-install-db` into that directory
  (InnoDB files, no system tables) exits 0 with no AppArmor denial, and the server starts on it (`@@datadir`
  /var/lib/mysql/, 6 accounts).
- **A working variant, for HQ:** the same exec guarded `unless test -d /var/lib/mysql/mysql` (the module's own test:
  the system tables are absent), stopping the server first if the package started it.
- **State:** row 42 is withdrawn and the class is unchanged. The tried diff is kept outside the tree.

### (3) ruling 6 — firewall_addon_hosting rule 149, local change #43 (3ea0d76c)
- **The change:** `proto => 'all'` on rule 149, with a comment.
- **Before** on 26.04: 20261210T135335Z, FINDINGS (getent printed nothing; rule 149 was `-p tcp`).
- **The first after-runs** (20261213T215850Z on 26.04, 20261213T220945Z on 24.04) failed only on the set's own
  expectation, which listed the rule as `-p tcp -m state`. The set now expects the rule without a protocol (fd3dc1e8):
  a correction the local change makes necessary.
- **After:** 26.04 (20261213T222743Z) and 24.04 (20261213T223856Z) are ALL_PASS, `resolves` and `answers` on both.
- **Reviews:** {{REV_FAH}}
- **The sweep:** every firewall rule in the module with no explicit proto is in firewall_secure_extra. Rules whose
  purpose is not TCP-only:
  - 501, drop INVALID (mangle).
  - 518, drop fragments.
  - 524, the drop at the end of WHITELIST_SIDE_CHAIN, where rule 521 sends marked traffic of every protocol.

  Each of the three is tcp in effect by the module's default. The three internal_service port rules are TCP by
  purpose, so the default fits them. firewall_secure_extra is used in production (58 node statements), so this is a
  report only, for HQ.

### (3) ruling 7 — the Elasticsearch localhost ports: Phase 5 backlog row 19 (65ae5c25). The set wording: at each set's
next edit.

## Found on the way
{{FOUND}}

## Tool changes
{{TOOLS}}

## Skipped tests
Every suite run skipped the same five, each "needs puppet8master (set P8_LAB_TESTS=1)":
- test_compile::test_filter_prints_titles_never_parameters_on_the_master
- test_compile::test_filter_withholds_unparseable_input_on_the_master
- test_compile::test_filter_file_digest_hashes_never_prints_content_on_the_master
- test_compile::test_filter_empty_target_exit_code_on_the_master
- test_compile::test_filter_resource_digests_hash_parameters_never_print_them_on_the_master
