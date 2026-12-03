# Parameter sweep of the 90 sets (HQ 2026-12-02 (2), ruling 3), and the review history (ruling 4) — for HQ

**Status: for HQ before any correction.** This was a static sweep; nothing in the lab was run for it. No set was changed
for it. Gaps are listed in the table, not treated as stops.

## How it was made
- **The tool:** `.codex_state/tools/variant_params.py table`, which generated the table in the appendix. Nothing in it is
  hand-entered. The same list is now a standing input of the review: `phase3.py spot` prints it after the OS
  branches, and `verdict` records it.
- **"A run sets a parameter":**
  - the run's params fixture names the parameter (the base run's fixture and each variant's, found as the runner finds
    them);
  - a variant's parameter is listed only when its value differs from the base run's;
  - a value equal to the class's literal default is marked *the class default*: nothing differs from leaving it out.
- **The parameter's lines:** the lines of the class's baseline manifest that read it, plus the lines of the templates
  it uses that read it under the same name.
- **A check counts only when it belongs to that run** and its `derived_from`, or its row's `from`, cites one of those
  lines. A whole-file citation is shown apart: it is how rsyslog_client's gap hid.
- **Each check is marked by what its probe runs:**
  - **effect:** it runs on the peer, it mutates (an action judged on its effect), or it runs anything beyond reading
    files and state;
  - **state:** it reads the system's state, such as a cron entry, the loaded firewall ruleset, a package installed, or
    a user's groups;
  - **rendering:** it reads files and validates configuration, such as grep, stat, cmp, a catalog read, `nginx -t` or
    `rsyslogd -N1`.
- **Production:** the count of production node statements that set the parameter (fleet_variants.py, names and
  counts only). It is *undeterminable* for the classes declared in the passwd/ layer, which is never read.
- **Regression check:** run on rsyslog_client's set as approved on 2026-11-30 (4a1b8579), the tool marks port and
  check_names in the options run *rendering only*, which is the gap the 2026-12-02 review found by reading
  (test_variant_params). With round 3 (189e9f92) both read *effect shown*.

## Totals
- 346 (parameter, run) pairs in 62 sets; 28 sets have no run that sets a parameter (or are deferred). The count
  includes nginx_static_domain's new rhel run (www_root, shown in effect).

  | coverage | pairs |
  |---|---:|
  | effect shown | 240 |
  | state read only | 36 |
  | rendering only | 38 |
  | whole-file citation only | 3 |
  | NOT SHOWN | 17 |
  | the class default | 11 |
  | accepted gap | 1 |

- **Of the 94 pairs not shown in effect, 65 set a parameter production sets** (a count above 0, or undeterminable).
  The other 29 are parameters no production node statement sets, which the accepted-gap rule covers (HQ 2026-11-23
  ruling 1c).

## The 65 production-set pairs not shown in effect, read by hand
I read every check of the run. Each pair falls into one of four groups.

### A. Shown in effect by a check that does not cite the parameter's lines (11 pairs): a citation gap, not a coverage gap
| class | parameters (run) | production | the check that shows it |
|---|---|---:|---|
| nginx_frontend_domain | frontend_sslprefix, backend_hosts_and_ports, manage_ssl (base) | 16, 16, 3 | https-proxies-to-the-backend: HTTPS on both names returns the backend's page over the prefix's certificate, which verifies |
| docker_container | host_port (registry) | 3 | registry-the-private-image-is-pulled-and-runs: the image's page answers on 127.0.0.1 at the host port |
| firewall_secure_extra | acl (plain) | 37 | plain-strict-ssh-and-the-open-port-from-a-namespace: a source in the acl reaches SSH, an unlisted one is dropped |
| sftp_only | directory (base) | undeterminable | sftp-works-in-the-jail-and-nothing-else: the upload lands in the directory |
| backup | basedir, prefix, backdir, ndays (base) | undeterminable | a-run-writes-a-restorable-gzip-tar: the script, run, writes the prefix's archive into backdir from basedir and drops the aged ones |
| rsyslog_client | target (failover) | 36 | with-the-first-target-down-lines-go-to-the-failover: its output shows the dead target and the session to the failover |

The fix is the one HQ ruled for the OS branches' five arms: add the lines to the row at the set's next run.

### B. Gaps: production sets the parameter, the lab could show its effect, and no check does (27 pairs)
| class | parameters (run) | production | what the run shows | what would show the effect |
|---|---|---:|---|---|
| nginx_frontend_domain | proxy_read_timeout, proxy_connect_timeout, proxy_send_timeout (prod) | 7 each | `nginx -T` holds the values | a backend that answers after the read timeout: 504 after it, the page before it |
| nginx_frontend_domain | proxy_locations_adhoc_config, proxy_locations_others_config (prod) | 7, 3 | `nginx -T` holds the lines | a request the test line changes (a header it adds, a location it answers) |
| nginx_base | my_configs, ad_hoc_configs (custom) | 7, 1 | `nginx -T` holds worker_connections 2048 and client_max_body_size 21m | a 22 MB upload refused with 413, a 20 MB one accepted |
| nginx_base | my_configs (stream) | 7 | the stream block, `nginx -t`, nginx active | a stream server the block serves (the test fixture's) |
| ssl_base | owner, group (owners) | 1, 1 | stat: www-data:www-data 0600 | as node_base's round 1: www-data reads the key, another user is refused |
| rsyslog_base, rsyslog_client | ssldir_override (override, options) | 1, 1 | the catalog's source path, copies identical | the override names the default directory spelled differently, so the copy cannot tell; a copied ssldir with the node's files would |
| sftp_only | ip_whitelist, password_authentication (open) | undeterminable | `sshd -T -C` evaluates the Match blocks | a password login from a non-whitelisted source (a namespace, as firewall_secure_extra does) |
| backup_rsnapshot | basedir, prefix, backdir, ndays, user, hour, minute (other) | undeterminable | the config and nobody's crontab | the base run already exercises the mechanism (a snapshot, retention); the other values only reach the config |
| sync | localuser, hostlist (other) | undeterminable | the script's host list (a host on port 2222) and nobody's crontab | the base run mirrors from the peer; the other values only reach the script and the crontab |
| docker_container | network (nonet) | 2 | docker inspect: NetworkMode none, no port | inside the container: no interface but lo |
| user_sysmon | myname, myemail, mygrouplist (base) | undeterminable | the Naemon contact file | Naemon loading the contact (`naemon -v`), if the lab installs Naemon |

backup_rsnapshot's seven pairs and sync's two are one question: the mechanism is exercised with the base values, and
whether other values need exercising too is HQ's call (decision 2).

### C. The lab cannot show the effect, for reasons HQ has ruled on (7 pairs)
| class | parameters (run) | production | why |
|---|---|---:|---|
| letsencrypt_base | dns_api_token, email (base) | 1, 1 | no ACME endpoint (HQ 2026-11-23 ruling 3: a stand-in) |
| network_vpn, openvpn_server | openvpn_client_dns (clientdns), push_dns_server (other) | 1, 1 | no VPN client or gateway (HQ 2026-11-23 ruling 4: stand-ins) |
| user_samba | myname, mysmbhash (base) | undeterminable | the scripts the class calls are stand-ins that record their arguments |
| ssl_base | letsencrypt_certificate (letsencrypt) | 20 | the class only delivers the files; nginx_static_domain's prod run serves the Let's Encrypt-shaped files |

### D. The state is the class's effect, or another run or set shows it (20 pairs)
- **packages_base unattended_upgrades** (unattended, rhel-unattended; 1): the class's job is the package installed.
- **user_base / user_sudoer:**
  - The group lists, home, mode and shell (sudogroup, forwarded; undeterminable) are account attributes.
  - user_sudoer's forwarded ecryptfs values reach user_base, whose ecryptfs run unlocks the home with them.
  - ignorekey (ignorekey, ecryptfs) is a key not pushed; mykey empty (emptykey) is an unusable key pushed.
  - A refused key login would be the effect; the base runs show a pushed key logging in and another refused.
- **sync localuser, hour and minute** (base; undeterminable): the schedule is the crontab entry; the base run runs the
  script by hand and mirrors from the peer.
- **node_base ssh_acl and firewall_secure_extra acl** (base; 37): the base runs read the loaded rules. The acl's effect
  is shown in firewall_secure_extra's plain run (group A) and in firewall_secure's own set.

## The 29 pairs production does not set
Listed in the appendix: filesystem_apt 4, postfix_smtp_base 6, rsyslog_client 2, ssl_postfix 3, filesystem_sec 2,
node_base_desktop 2, openvpn_server 2, user_desktop(_sudoer) 3, and one each for dns_client, filesystem_base_desktop,
mount_shares_desktop, openvpn_domain, openvpn_set_vpn_passwd_file and ssl_nginx. The accepted-gap rule allows these.
Most have no accepted_gap row naming them yet, because the earlier sweep's rows covered the defaults' variants only.

## Ruling 4: the reviews that passed node_base and rsyslog_client, and the ones that failed them
Read from the review records (`.codex_state/checks/reviews/<class>/`), the set file's sha256 that each records, and git
history of the instructions (`.claude/agents/reviewer.md`, CLAUDE.md) and of the review tool (`phase3.py`).

| class | review | verdict | set file (sha256) | reviewer instructions | review tool | spawned with |
|---|---|---|---|---|---|---|
| node_base | 20261130T224728Z | PASS | fce9ba2b52… | 6e0e2ba2 (2026-11-30 11:44Z) | 3d29cf29 (2026-11-30 17:56Z) | `node_base --phase3` |
| node_base | 20261202T000840Z | **FAIL** (purpose) | fce9ba2b52… (the same) | 6e0e2ba2 (the same) | 3d29cf29 (the same) | `node_base --phase3` |
| rsyslog_client | 20261130T202818Z | PASS | e4b6216a77… | 6e0e2ba2 | 3d29cf29 | `rsyslog_client --phase3` |
| rsyslog_client | 20261202T175157Z | **FAIL** (purpose) | e4b6216a77… (the same) | **a3ff2bac** (2026-12-02 15:24Z) | **a3ff2bac** | `rsyslog_client --phase3` |

- **node_base: the same set, the same tool, the same instructions, the same spawn line.**
  - CLAUDE.md did not change between the two either.
  - What differed: the lab's toolchain (openvox-server 8.18.0 / agent 8.34.0 from 2026-12-01). It is not visible to
    the reviewer's coverage judgement, and both runs passed every check.
  - The PASS reviewer wrote "the rhel variant on the active rhel9 node covers the RedHat branches (firewalld
    masked/inactive, chronyd, filesystem_yum scripts and no apt scripts)" and did not look further.
  - The FAIL reviewer found node_base.pp:125-126.
  - **So the coverage judgement gave two answers on identical inputs.** It is the reviewer's own reading, and nothing
    in what it was handed made it look at that branch.
- **rsyslog_client: the same set and spawn line, but the instructions and the tool had changed.**
  - Between the two reviews, a3ff2bac (HQ 2026-12-02 ruling 3) added the OS BRANCHES section to `spot` and a paragraph
    to the coverage step.
  - That paragraph ends: "An arm inside a parameter's condition is exercised only by a run whose fixture takes that
    parameter's arm too: check the run's params."
  - rsyslog_client has no OS branch of its own, so the section listed none. The sentence about a run's params is the
    one change that bears on the gap the FAIL found: port and check_names only rendered, in a run with no peer.
  - **The PASS reviewer saw check_names only rendered, and accepted it.** It reasoned that no production statement sets
    check_names (fleet_variant_usage.md has no row for it, 0 today). It listed "port 10514 is rendered on every
    forwarding action" among the tested outcomes and did not notice that 36 production statements set port.
  - **The FAIL reviewer counted both.**
  - So the instructions differed, and the difference points at what was found. But the same set with the old
    instructions has also passed and failed (node_base above), so the instruction change cannot be shown to be the
    cause.
- **When the coverage step changed:**

  | date | change | commit |
  |---|---|---|
  | 2026-11-18 09:52Z | the purpose judgement (covered/gap) enters the verdict (HQ ruling C1) | 051efe0d |
  | 2026-11-19 | HQ defines a false PASS: an error past every gate that applied, recorded as approved | DESIGN_DECISIONS |
  | 2026-12-02 15:24Z | the OS-branch list becomes a standing input, with the paragraph above | a3ff2bac |
  | this stage | the parameter list becomes a standing input (ruling 3) | (this commit series) |

  - **Of the 90 sets' latest reviews, 86 predate 2026-12-02 15:24Z:** all PASS, judged without the branch list or the
    parameter list.
  - The four after it are the canary classes: node_base PASS, ssh_secure PASS, hashman_base PASS, rsyslog_client FAIL.
  - None of the 90 latest reviews predates 2026-11-18 09:52Z: every set carries a purpose judgement.
  - The parameter table (below) and the branch table are, in effect, those 86 sets' coverage step done again
    mechanically. They are not a re-review.

## Decisions for HQ
1. **Group B:** correct the sets the lab can test (nginx_frontend_domain, nginx_base, ssl_base, rsyslog_base and
   rsyslog_client's ssldir_override, sftp_only, docker_container), each as a correction round under the run rule.
   rsyslog_client is at its cap of 3 after round 3, so its ssldir_override would need HQ's leave or an open row.
   Recommended, in that order (by production count).
2. **backup_rsnapshot's and sync's other values, and user_sysmon's contact:** test them, or accept them in the
   approval report.
   Recommended: accept them (the mechanism is exercised; Naemon is not in the lab).
3. **Group A:** cite the lines at each set's next run, as for the OS branches' five arms. No lab run for that alone.
4. **The 29 production-0 pairs:** add accepted_gap rows at each set's next run, so the validator holds them. Or leave
   them to the approval report's list.

## Appendix: the table (generated by `variant_params.py table` at the commit that adds this file)

| class | parameter | run | production | coverage |
|---|---|---|---:|---|
| backup | basedir | base | undeterminable | state read only: script-installed-with-the-parameters (rendering), cron-runs-it-at-2300 (state), the-backup-directory-is-declared (rendering) |
| backup | prefix | base | undeterminable | state read only: script-installed-with-the-parameters (rendering), cron-runs-it-at-2300 (state), the-backup-directory-is-declared (rendering) |
| backup | backdir | base | undeterminable | state read only: script-installed-with-the-parameters (rendering), cron-runs-it-at-2300 (state), the-backup-directory-is-declared (rendering) |
| backup | ndays | base | undeterminable | state read only: script-installed-with-the-parameters (rendering), cron-runs-it-at-2300 (state), the-backup-directory-is-declared (rendering) |
| backup | bindir | base | undeterminable | effect shown: script-installed-with-the-parameters (rendering), cron-runs-it-at-2300 (state), the-backup-directory-is-declared (rendering), a-failed-run-is-loud (effect) |
| backup | basedir | plain | undeterminable | effect shown: plain-script-and-the-users-cron (state), plain-a-run-as-the-user-archives-both-directories-uncompressed (effect) |
| backup | user | plain | undeterminable | effect shown: plain-script-and-the-users-cron (state), plain-a-run-as-the-user-archives-both-directories-uncompressed (effect) |
| backup | hour | plain | undeterminable | effect shown: plain-script-and-the-users-cron (state), plain-a-run-as-the-user-archives-both-directories-uncompressed (effect) |
| backup | minute | plain | undeterminable | effect shown: plain-script-and-the-users-cron (state), plain-a-run-as-the-user-archives-both-directories-uncompressed (effect) |
| backup | monthday | plain | undeterminable | effect shown: plain-script-and-the-users-cron (state), plain-a-run-as-the-user-archives-both-directories-uncompressed (effect) |
| backup | compression | plain | undeterminable | effect shown: plain-script-and-the-users-cron (state), plain-a-run-as-the-user-archives-both-directories-uncompressed (effect) |
| backup_rsnapshot | basedir | base | undeterminable | effect shown: conf-file-mode (rendering), conf-rendered-values (rendering), conf-syntax (effect), daily-plan (effect), cron-daily-2300 (state), daily-backup-executes (effect) |
| backup_rsnapshot | prefix | base | undeterminable | effect shown: conf-file-mode (rendering), conf-rendered-values (rendering), conf-syntax (effect), daily-plan (effect), cron-daily-2300 (state), daily-backup-executes (effect) |
| backup_rsnapshot | backdir | base | undeterminable | effect shown: conf-file-mode (rendering), conf-rendered-values (rendering), conf-syntax (effect), daily-plan (effect), cron-daily-2300 (state), daily-backup-executes (effect) |
| backup_rsnapshot | ndays | base | undeterminable | effect shown: conf-file-mode (rendering), conf-rendered-values (rendering), conf-syntax (effect), daily-plan (effect), cron-daily-2300 (state), daily-retention-keeps-ndays (effect) |
| backup_rsnapshot | basedir | other | undeterminable | state read only: other-parameters-render-the-config-and-the-cron-entry (state) |
| backup_rsnapshot | prefix | other | undeterminable | state read only: other-parameters-render-the-config-and-the-cron-entry (state) |
| backup_rsnapshot | backdir | other | undeterminable | state read only: other-parameters-render-the-config-and-the-cron-entry (state) |
| backup_rsnapshot | ndays | other | undeterminable | state read only: other-parameters-render-the-config-and-the-cron-entry (state) |
| backup_rsnapshot | user | other | undeterminable | state read only: other-parameters-render-the-config-and-the-cron-entry (state) |
| backup_rsnapshot | hour | other | undeterminable | state read only: other-parameters-render-the-config-and-the-cron-entry (state) |
| backup_rsnapshot | minute | other | undeterminable | state read only: other-parameters-render-the-config-and-the-cron-entry (state) |
| caching_nameserver | allowed_networks | base | 0 | effect shown: named-runs-ipv4-only-without-global-ipv6 (effect), the-lab-nat-ipv6-route-is-removed (effect), the-names-that-failed-resolve-cold (effect), the-node-resolves-through-it-and-the-cache-answers-again (effect), the-peer-adds-an-allowed-and-an-outside-address (effect), an-allowed-client-is-answered-and-an-outside-one-refused (effect) |
| dns_client | nameservers | base | 0 | effect shown: resolv-conf-names-exactly-the-given-servers (rendering), names-resolve-through-the-given-server (effect), a-nameserver-is-added-by-hand (effect), the-next-agent-run-keeps-only-the-given-servers (effect) |
| dns_client | nameservers | empty | 0 | rendering only: an-empty-list-leaves-the-resolver-alone (rendering) |
| docker_container | image | base | 7 | effect shown: the-container-runs-the-image-under-systemd (state), the-container-is-killed (effect), the-service-starts-it-again (effect), the-image-tag-is-removed (effect), the-agent-run-pulls-the-image-and-restarts-the-container (effect), stopping-the-service-keeps-the-container (effect) |
| docker_container | tag | base | 7 | effect shown: the-container-runs-the-image-under-systemd (state), the-image-tag-is-removed (effect), the-agent-run-pulls-the-image-and-restarts-the-container (effect) |
| docker_container | app_port | base | 7 | effect shown: the-app-answers-on-loopback-only (effect) |
| docker_container | host_port | base | 3 | effect shown: the-app-answers-on-loopback-only (effect) |
| docker_container | env | runopts | 7 | effect shown: environment-volume-and-command-reach-the-container (effect) |
| docker_container | volumes | runopts | 5 | effect shown: environment-volume-and-command-reach-the-container (effect) |
| docker_container | command | runopts | 1 | effect shown: environment-volume-and-command-reach-the-container (effect) |
| docker_container | network | nonet | 2 | state read only: another-network-is-used (state) |
| docker_container | image | registry | 7 | effect shown: registry-the-login-is-stored (rendering), registry-the-private-image-is-pulled-and-runs (effect), registry-a-pull-without-the-login-is-refused (effect) |
| docker_container | tag | registry | 7 | effect shown: registry-the-private-image-is-pulled-and-runs (effect) |
| docker_container | host_port | registry | 3 | NOT SHOWN |
| docker_container | username | registry | 5 | effect shown: registry-the-login-is-stored (rendering), registry-the-private-image-is-pulled-and-runs (effect), registry-a-pull-without-the-login-is-refused (effect) |
| docker_container | token | registry | 5 | effect shown: registry-the-login-is-stored (rendering), registry-the-private-image-is-pulled-and-runs (effect), registry-a-pull-without-the-login-is-refused (effect) |
| filesystem_apt | server_mode | desktop | 0 | rendering only: the-desktop-surface-list-and-link (rendering) |
| filesystem_apt | relevant_updates_method | method0 | 0 | rendering only: method-0-installs-no-relevant-updates-script (rendering) |
| filesystem_apt | relevant_updates_no_kernel | custom | 0 | rendering only: no-kernel-and-a-custom-surface-list (rendering) |
| filesystem_apt | apt_surface_list | custom | 0 | rendering only: no-kernel-and-a-custom-surface-list (rendering) |
| filesystem_apt | relevant_updates_no_kernel | nokernel | 0 | effect shown: the-no-kernel-job-lists-no-kernel-package (effect) |
| filesystem_base | customize_syslog_mode | base | 0 | effect shown: the-syslog-mode-drifts (effect), the-next-agent-run-restores-the-syslog-mode (effect) |
| filesystem_base | customize_syslog_mode | default | 0 | the class default: the-syslog-file-is-left-alone-by-default (rendering) |
| filesystem_base_desktop | customize_syslog_mode | base | 1 | effect shown: syslog-file-owner-and-mode (rendering), the-syslog-file-drifts (effect), the-agent-run-restores-the-syslog-file (effect) |
| filesystem_base_desktop | customize_syslog_mode | default | 1 | the class default: the-syslog-file-is-left-alone-by-default (rendering) |
| filesystem_base_desktop | syslog_mode | mode | 0 | rendering only: another-syslog-mode-is-applied (rendering) |
| filesystem_sec | restricted_cmds | base | 0 | effect shown: restricted-commands-belong-to-the-sudo-group (rendering), only-the-sudo-group-can-run-them (effect), the-linked-commands-are-restricted-too (effect), uninstalled-commands-are-left-alone (rendering), a-restricted-command-is-opened-by-hand (effect), the-next-agent-run-restricts-it-again (effect) |
| filesystem_sec | restricted_mode | base | 0 | the class default: restricted-commands-belong-to-the-sudo-group (rendering), only-the-sudo-group-can-run-them (effect), the-linked-commands-are-restricted-too (effect), uninstalled-commands-are-left-alone (rendering), a-restricted-command-is-opened-by-hand (effect), the-next-agent-run-restricts-it-again (effect) |
| filesystem_sec | restricted_mode | custom | 0 | rendering only: a-custom-group-and-mode-are-applied (rendering) |
| filesystem_sec | restricted_group | custom | 0 | rendering only: a-custom-group-and-mode-are-applied (rendering) |
| firewall_addon_caching_nameserver | lan_iface | base | 0 | effect shown: the-nameserver-rule (state), a-lan-client-a-responder-and-a-default-drop (effect), the-lan-client-reaches-port-53-only (effect), rule-1301-accepted-the-lan-client (effect) |
| firewall_addon_openvpn_server | lan_bridge_iface | base | 0 | effect shown: forward-bridge-to-wan (state), forward-wan-to-bridge-established-only (state), forward-bridge-loopback (state), nat-masquerade-on-wan (state), a-lan-and-a-wan-behind-the-node (effect), a-lan-host-reaches-the-wan-masqueraded (effect), a-wan-host-cannot-open-a-connection-into-the-lan (effect), a-lan-host-reaches-another-subnet-on-the-bridge (effect), the-forward-rules-counted-the-flows (effect) |
| firewall_addon_openvpn_server | wan_iface | base | 1 | effect shown: forward-bridge-to-wan (state), forward-wan-to-bridge-established-only (state), nat-masquerade-on-wan (state), a-lan-host-reaches-the-wan-masqueraded (effect), a-wan-host-cannot-open-a-connection-into-the-lan (effect), the-forward-rules-counted-the-flows (effect) |
| firewall_secure | acl | base | 37 | effect shown: whitelist-is-the-hiera-list-plus-the-acl (state), a-whitelisted-host-is-not-limited (effect) |
| firewall_secure | acl | strict | 37 | effect shown: strict-mode-admits-a-listed-source-and-drops-an-unlisted-one (effect) |
| firewall_secure | strict | strict | 37 | effect shown: strict-mode-has-no-rate-limit-only-the-whitelist (state), strict-mode-admits-a-listed-source-and-drops-an-unlisted-one (effect) |
| firewall_secure | strict_purge | keep | 12 | effect shown: keep-two-unmanaged-rules-are-planted (effect), keep-the-agent-run-keeps-the-matching-rule (effect) |
| firewall_secure | ignore_patterns | keep | 12 | effect shown: keep-two-unmanaged-rules-are-planted (effect), keep-the-agent-run-keeps-the-matching-rule (effect) |
| firewall_secure_extra | acl | base | 37 | state read only: policies-and-ssh-rules (state) |
| firewall_secure_extra | anti_ddos | base | 0 | effect shown: mangle-anti-ddos-rules (state), icmp-echo-is-rate-limited (effect), bogus-packets-are-sent (effect), the-invalid-and-not-syn-rules-dropped-them (effect) |
| firewall_secure_extra | service_list | base | 0 | effect shown: a-service-listens (effect), the-service-is-reached-only-from-the-whitelist (effect), a-whitelisted-source-is-held-to-the-connection-limit (effect), a-whitelisted-source-is-held-to-the-new-connection-rate (effect) |
| firewall_secure_extra | ddos_limit | base | 0 | effect shown: a-whitelisted-source-is-held-to-the-connection-limit (effect), a-whitelisted-source-is-held-to-the-new-connection-rate (effect) |
| firewall_secure_extra | ddos_limit_per_time_unit | base | 0 | effect shown: a-whitelisted-source-is-held-to-the-connection-limit (effect), a-whitelisted-source-is-held-to-the-new-connection-rate (effect) |
| firewall_secure_extra | ddos_limit_time_unit | base | 0 | the class default: a-whitelisted-source-is-held-to-the-connection-limit (effect), a-whitelisted-source-is-held-to-the-new-connection-rate (effect) |
| firewall_secure_extra | ip_filter | base | 0 | effect shown: a-service-listens (effect), the-service-is-reached-only-from-the-whitelist (effect) |
| firewall_secure_extra | ip_whitelist | base | 0 | effect shown: a-service-listens (effect), the-service-is-reached-only-from-the-whitelist (effect) |
| firewall_secure_extra | ip_blacklist | base | 0 | effect shown: a-blacklisted-source-gets-nothing (effect) |
| firewall_secure_extra | ip_filter | ddosonly | 0 | the class default |
| firewall_secure_extra | acl | plain | 37 | NOT SHOWN |
| firewall_secure_extra | anti_ddos | plain | 0 | the class default |
| firewall_secure_extra | strict | plain | 37 | effect shown: without-anti-ddos-the-port-is-opened-and-ssh-is-strict (state), plain-strict-ssh-and-the-open-port-from-a-namespace (effect) |
| firewall_secure_extra | acl | listed | 37 | effect shown: listed-a-listed-source-bypasses-the-ssh-limits (effect) |
| gnome_lock_screen | screenlock_timeout_minutes | timing | 1 | effect shown: another-timeout-and-grace-period-are-served (effect) |
| gnome_lock_screen | screenlock_grace_seconds | timing | 1 | effect shown: another-timeout-and-grace-period-are-served (effect) |
| gnome_lock_screen | screenlock_timeout_minutes | gnome | 1 | effect shown: a-gnome-session-locks-after-the-idle-time (effect) |
| gnome_lock_screen | screenlock_grace_seconds | gnome | 1 | effect shown: a-gnome-session-locks-after-the-idle-time (effect) |
| hello_world_flask | ip_address | base | 0 | effect shown: service-running-and-enabled (state), unit-runs-gunicorn-in-the-app-dir (rendering), not-served-on-another-address (effect) |
| hello_world_flask | port | base | 0 | effect shown: service-running-and-enabled (state), unit-runs-gunicorn-in-the-app-dir (rendering), not-served-on-another-address (effect) |
| hello_world_flask | welcome_msg | base | 0 | effect shown: app-serves-the-welcome-message (effect) |
| letsencrypt_base | email | base | 1 | state read only: renew-cron-with-nginx-reload-hook (state) |
| letsencrypt_base | dns_api_token | base | 1 | rendering only: dns-credentials-file-private (rendering) |
| letsencrypt_base | domains | base | 1 | effect shown: deploy-script-rendered (effect), deploy-cron (state) |
| letsencrypt_base | provider | base | 1 | effect shown: dns-plugin-installed (state), certbot-finds-the-dns-plugin (effect), dns-credentials-file-private (rendering) |
| letsencrypt_base | provider | hetzner | 1 | effect shown: hetzner-certbot-and-plugin-in-their-environment (state), hetzner-credentials-file (rendering), hetzner-renew-and-deploy-on-the-fixtures-days (state), hetzner-renew-cron-runs-the-environments-certbot (effect), hetzner-certbot-finds-the-plugin (effect) |
| letsencrypt_base | renew_cron_monthday | hetzner | 1 | effect shown: hetzner-certbot-and-plugin-in-their-environment (state), hetzner-credentials-file (rendering), hetzner-renew-and-deploy-on-the-fixtures-days (state), hetzner-renew-cron-runs-the-environments-certbot (effect), hetzner-certbot-finds-the-plugin (effect) |
| letsencrypt_base | provider | hetzner-dns | 1 | effect shown: hetzner-dns-certbot-and-plugin-in-their-environment (state), hetzner-dns-renew-cron-runs-the-environments-certbot (effect), hetzner-dns-certbot-finds-the-plugin (effect) |
| linux_policies_user | username | base | 0 | effect shown: user-policy-script-composed (rendering), policies-run-on-an-agent-run-while-logged-in (effect), no-policy-runs-before-the-session (effect) |
| linux_policies_user | policies | base | 0 | accepted gap: user-policy-script-composed (rendering) |
| mariadb_server | root_pw | base | 0 | effect shown: mariadb-server-installed-and-running (effect), server-runs-the-override-options (effect), ed25519-plugin-active (effect), insecure-transport-refused (effect), the-users-are-ed25519-and-require-tls (effect), the-users-log-in-with-their-grants (effect) |
| mariadb_server | rw_user | base | 0 | effect shown: the-users-are-ed25519-and-require-tls (effect), the-users-log-in-with-their-grants (effect) |
| mariadb_server | rw_hash | base | 0 | effect shown: the-users-are-ed25519-and-require-tls (effect), the-users-log-in-with-their-grants (effect) |
| mariadb_server | ro_user | base | 0 | effect shown: the-users-are-ed25519-and-require-tls (effect), the-users-log-in-with-their-grants (effect) |
| mariadb_server | ro_hash | base | 0 | effect shown: the-users-are-ed25519-and-require-tls (effect), the-users-log-in-with-their-grants (effect) |
| mount_shares_desktop | username | base | 0 | rendering only: scripts-on-the-desktop-root-owned-executable (rendering), scripts-render-the-share-and-options (rendering) |
| mount_shares_desktop | shares | base | 0 | effect shown: scripts-on-the-desktop-root-owned-executable (rendering), scripts-render-the-share-and-options (rendering), the-server-serves-the-test-share (effect), a-wrong-password-does-not-mount (effect), the-mount-script-mounts-the-share (effect), the-unmount-script-unmounts-it (effect) |
| mount_shares_desktop | explorer | base | 0 | effect shown: scripts-on-the-desktop-root-owned-executable (rendering), scripts-render-the-share-and-options (rendering), the-server-serves-the-test-share (effect), a-wrong-password-does-not-mount (effect), the-mount-script-mounts-the-share (effect) |
| mount_shares_desktop | symlinks | base | 0 | effect shown: scripts-on-the-desktop-root-owned-executable (rendering), scripts-render-the-share-and-options (rendering), the-server-serves-the-test-share (effect), a-wrong-password-does-not-mount (effect), the-mount-script-mounts-the-share (effect) |
| mysql_db | db_name | base | 0 | effect shown: mysql-server-survives-the-define (state), database-created-with-charset-and-collation (effect), users-from-any-host-require-tls (effect), grants-on-the-database (effect), rw-user-logs-in-over-tls (effect), the-accounts-read-and-write-as-granted (effect), another-host-logs-in-over-tls (effect) |
| mysql_db | rw_user | base | 0 | effect shown: database-created-with-charset-and-collation (effect), users-from-any-host-require-tls (effect), grants-on-the-database (effect), rw-user-logs-in-over-tls (effect), the-accounts-read-and-write-as-granted (effect), another-host-logs-in-over-tls (effect) |
| mysql_db | rw_pass | base | 0 | effect shown: database-created-with-charset-and-collation (effect), users-from-any-host-require-tls (effect), grants-on-the-database (effect), rw-user-logs-in-over-tls (effect), the-accounts-read-and-write-as-granted (effect), another-host-logs-in-over-tls (effect) |
| mysql_db | ro_user | base | 0 | effect shown: users-from-any-host-require-tls (effect), grants-on-the-database (effect), rw-user-logs-in-over-tls (effect), the-accounts-read-and-write-as-granted (effect) |
| mysql_db | ro_pass | base | 0 | effect shown: users-from-any-host-require-tls (effect), grants-on-the-database (effect), rw-user-logs-in-over-tls (effect), the-accounts-read-and-write-as-granted (effect) |
| mysql_server | root_pw | base | 1 | effect shown: mysql-not-mariadb-installed-and-running (state), server-reports-mysql-from-the-managed-config (effect), managed-config-file-rendered (rendering), root-needs-the-password-and-defaults-are-gone (effect) |
| mysql_server | ssl_chain | base | 0 | effect shown: a-client-needs-tls-and-verifies-the-server (effect), the-tls-key-is-readable-by-mysql-only (effect) |
| mysql_server | ssl_key | base | 0 | effect shown: a-client-needs-tls-and-verifies-the-server (effect), the-tls-key-is-readable-by-mysql-only (effect) |
| mysql_server | ssl_cert | base | 0 | effect shown: a-client-needs-tls-and-verifies-the-server (effect), the-tls-key-is-readable-by-mysql-only (effect) |
| mysql_server | version | base | 0 | effect shown: mysql-not-mariadb-installed-and-running (state), server-reports-mysql-from-the-managed-config (effect), managed-config-file-rendered (rendering), root-needs-the-password-and-defaults-are-gone (effect) |
| mysql_server | base_dir | base | 0 | effect shown: server-reports-mysql-from-the-managed-config (effect), a-client-needs-tls-and-verifies-the-server (effect) |
| network_dhcp | iface | base | 1 | effect shown: the-interface-stanza-says-dhcp-at-boot (state), ifupdown-and-the-networking-service (state), a-lan-with-a-dhcp-server-on-the-interface (effect), the-boot-step-gives-the-interface-a-dhcp-address (effect), a-restart-of-networking-keeps-the-address (effect), the-test-lan-comes-back-at-boot (effect), after-a-reboot-the-interface-has-a-dhcp-address (effect), after-a-reboot-the-primary-interface-keeps-working (effect) |
| network_static | iface | base | 0 | effect shown: the-interface-stanza-says-static-at-boot (state), ifupdown-and-the-networking-service (state), a-lan-on-the-interface (effect), the-boot-step-brings-the-interface-up (effect), a-restart-of-networking-keeps-the-address (effect), the-default-route-goes-through-the-gateway (effect), the-test-lan-comes-back-at-boot (effect), after-a-reboot-the-interface-is-up-with-its-address-and-route (effect), after-a-reboot-the-gateway-answers-and-the-other-routes-stay (effect) |
| network_static | ipaddress | base | 0 | effect shown: the-interface-stanza-says-static-at-boot (state), ifupdown-and-the-networking-service (state), a-lan-on-the-interface (effect), the-boot-step-brings-the-interface-up (effect), a-restart-of-networking-keeps-the-address (effect), the-default-route-goes-through-the-gateway (effect), the-test-lan-comes-back-at-boot (effect), after-a-reboot-the-interface-is-up-with-its-address-and-route (effect), after-a-reboot-the-gateway-answers-and-the-other-routes-stay (effect) |
| network_static | gateway | base | 0 | effect shown: the-interface-stanza-says-static-at-boot (state), the-default-route-goes-through-the-gateway (effect), the-test-lan-comes-back-at-boot (effect), after-a-reboot-the-interface-is-up-with-its-address-and-route (effect), after-a-reboot-the-gateway-answers-and-the-other-routes-stay (effect) |
| network_vpn | wan_iface | base | 1 | effect shown: forwarding-and-nat-to-the-wan (state), vpn-server-on-the-vpn-network (rendering), vpn-account-on-the-server (effect), a-wan-host-and-default-drops (effect), client-connects-and-resolves-through-the-vpn-nameserver (effect), the-client-resolves-and-reaches-the-wan-through-the-server (effect), the-composed-rules-counted-the-flows (effect), the-stand-in-primary-interface-comes-back-at-boot (effect), after-a-reboot-the-gateway-is-back (effect), after-a-reboot-the-wan-host-is-there-again (effect), after-a-reboot-a-client-connects-resolves-and-reaches-the-wan (effect) |
| network_vpn | openvpn_static_ip | base | 0 | effect shown: vpn-server-on-the-vpn-network (rendering), vpn-account-on-the-server (effect), client-connects-and-resolves-through-the-vpn-nameserver (effect), the-stand-in-primary-interface-comes-back-at-boot (effect), after-a-reboot-the-gateway-is-back (effect), after-a-reboot-the-wan-host-is-there-again (effect), after-a-reboot-a-client-connects-resolves-and-reaches-the-wan (effect) |
| network_vpn | openvpn_network | base | 0 | effect shown: nameserver-serves-the-vpn-network (effect), firewall-accepts-dns-on-the-bridge (state), vpn-server-on-the-vpn-network (rendering), vpn-account-on-the-server (effect), the-lab-nat-ipv6-route-is-removed (effect), client-connects-and-resolves-through-the-vpn-nameserver (effect), the-stand-in-primary-interface-comes-back-at-boot (effect), after-a-reboot-the-gateway-is-back (effect), after-a-reboot-the-wan-host-is-there-again (effect), after-a-reboot-a-client-connects-resolves-and-reaches-the-wan (effect) |
| network_vpn | openvpn_broadcast | base | 0 | effect shown: vpn-server-on-the-vpn-network (rendering), vpn-account-on-the-server (effect), client-connects-and-resolves-through-the-vpn-nameserver (effect), the-stand-in-primary-interface-comes-back-at-boot (effect), after-a-reboot-the-gateway-is-back (effect), after-a-reboot-the-wan-host-is-there-again (effect), after-a-reboot-a-client-connects-resolves-and-reaches-the-wan (effect) |
| network_vpn | openvpn_pool_start | base | 0 | effect shown: vpn-server-on-the-vpn-network (rendering), vpn-account-on-the-server (effect), client-connects-and-resolves-through-the-vpn-nameserver (effect), the-stand-in-primary-interface-comes-back-at-boot (effect), after-a-reboot-the-gateway-is-back (effect), after-a-reboot-the-wan-host-is-there-again (effect), after-a-reboot-a-client-connects-resolves-and-reaches-the-wan (effect) |
| network_vpn | openvpn_pool_end | base | 0 | effect shown: vpn-server-on-the-vpn-network (rendering), vpn-account-on-the-server (effect), client-connects-and-resolves-through-the-vpn-nameserver (effect), the-stand-in-primary-interface-comes-back-at-boot (effect), after-a-reboot-the-gateway-is-back (effect), after-a-reboot-the-wan-host-is-there-again (effect), after-a-reboot-a-client-connects-resolves-and-reaches-the-wan (effect) |
| network_vpn | openvpn_client_dns | clientdns | 1 | rendering only: another-client-dns-is-pushed (rendering) |
| nginx_base | my_configs | stream | 7 | state read only: with-stream-enabled-the-stream-block-logs-nothing (state) |
| nginx_base | my_configs | custom | 7 | rendering only: my-configs-and-ad-hoc-lines-reach-nginx (rendering) |
| nginx_base | ad_hoc_configs | custom | 1 | rendering only: my-configs-and-ad-hoc-lines-reach-nginx (rendering) |
| nginx_frontend | domain | base | 13 | effect shown: a-backend-answers (effect), http-redirects-to-https (effect), https-proxies-to-the-backend (effect), the-default-server-answers-404 (effect), the-monitoring-server-answers (effect) |
| nginx_frontend | frontend_sslprefix | base | 13 | effect shown: a-backend-answers (effect), http-redirects-to-https (effect), https-proxies-to-the-backend (effect) |
| nginx_frontend | backend_hosts_and_ports | base | 13 | effect shown: a-backend-answers (effect), http-redirects-to-https (effect), https-proxies-to-the-backend (effect) |
| nginx_frontend | backend_protocol | base | 13 | effect shown: a-backend-answers (effect), http-redirects-to-https (effect), https-proxies-to-the-backend (effect) |
| nginx_frontend | server_monitoring_create | base | 0 | effect shown: the-monitoring-server-answers (effect) |
| nginx_frontend | letsencrypt_certificate | prod | 14 | effect shown: production-parameters-render (rendering), unknown-names-and-the-naked-domain-redirect-to-www (effect) |
| nginx_frontend | proxy_read_timeout | prod | 4 | effect shown: production-parameters-render (rendering), unknown-names-and-the-naked-domain-redirect-to-www (effect) |
| nginx_frontend | proxy_connect_timeout | prod | 4 | effect shown: production-parameters-render (rendering), unknown-names-and-the-naked-domain-redirect-to-www (effect) |
| nginx_frontend | proxy_send_timeout | prod | 4 | effect shown: production-parameters-render (rendering), unknown-names-and-the-naked-domain-redirect-to-www (effect) |
| nginx_frontend | proxy_locations_adhoc_config | prod | 4 | effect shown: production-parameters-render (rendering), unknown-names-and-the-naked-domain-redirect-to-www (effect) |
| nginx_frontend | domain_backend_set_headers | prod | 11 | effect shown: production-parameters-render (rendering), unknown-names-and-the-naked-domain-redirect-to-www (effect) |
| nginx_frontend | base_ssl_protocols_prefix | prod | 2 | effect shown: production-parameters-render (rendering), unknown-names-and-the-naked-domain-redirect-to-www (effect) |
| nginx_frontend | decorate_naked | prod | 3 | effect shown: production-parameters-render (rendering), unknown-names-and-the-naked-domain-redirect-to-www (effect) |
| nginx_frontend | www_fix_redirect | prod | 1 | effect shown: production-parameters-render (rendering), unknown-names-and-the-naked-domain-redirect-to-www (effect) |
| nginx_frontend | domain_backend_pass_suffix | prod | 1 | effect shown: production-parameters-render (rendering), unknown-names-and-the-naked-domain-redirect-to-www (effect) |
| nginx_frontend | redirect_default | prod | 1 | effect shown: production-parameters-render (rendering), unknown-names-and-the-naked-domain-redirect-to-www (effect) |
| nginx_frontend | proxy_locations_others_config | prod | 3 | effect shown: production-parameters-render (rendering), unknown-names-and-the-naked-domain-redirect-to-www (effect) |
| nginx_frontend | dynamic_dns_resolution | dyn | 2 | effect shown: dynamic-dns-proxies-through-the-variable (effect) |
| nginx_frontend_domain | domain | base | 16 | effect shown: a-backend-answers (effect), http-redirects-to-https (effect), https-proxies-to-the-backend (effect) |
| nginx_frontend_domain | frontend_sslprefix | base | 16 | NOT SHOWN |
| nginx_frontend_domain | backend_hosts_and_ports | base | 16 | NOT SHOWN |
| nginx_frontend_domain | backend_protocol | base | 16 | effect shown: https-proxies-to-the-backend (effect) |
| nginx_frontend_domain | manage_ssl | base | 3 | NOT SHOWN |
| nginx_frontend_domain | letsencrypt_certificate | prod | 17 | effect shown: production-parameters-render (rendering), the-naked-domain-redirects-to-www (effect) |
| nginx_frontend_domain | proxy_read_timeout | prod | 7 | NOT SHOWN |
| nginx_frontend_domain | proxy_connect_timeout | prod | 7 | NOT SHOWN |
| nginx_frontend_domain | proxy_send_timeout | prod | 7 | NOT SHOWN |
| nginx_frontend_domain | proxy_locations_adhoc_config | prod | 7 | NOT SHOWN |
| nginx_frontend_domain | domain_backend_set_headers | prod | 11 | effect shown: production-parameters-render (rendering), the-naked-domain-redirects-to-www (effect) |
| nginx_frontend_domain | base_ssl_protocols_prefix | prod | 2 | effect shown: production-parameters-render (rendering), the-naked-domain-redirects-to-www (effect) |
| nginx_frontend_domain | decorate_naked | prod | 3 | effect shown: production-parameters-render (rendering), the-naked-domain-redirects-to-www (effect) |
| nginx_frontend_domain | www_fix_redirect | prod | 1 | effect shown: production-parameters-render (rendering), the-naked-domain-redirects-to-www (effect) |
| nginx_frontend_domain | domain_backend_pass_suffix | prod | 1 | effect shown: production-parameters-render (rendering), the-naked-domain-redirects-to-www (effect) |
| nginx_frontend_domain | security_headers | prod | 3 | effect shown: production-parameters-render (rendering), the-naked-domain-redirects-to-www (effect) |
| nginx_frontend_domain | x_frame_options_value | prod | 3 | effect shown: production-parameters-render (rendering), the-naked-domain-redirects-to-www (effect) |
| nginx_frontend_domain | proxy_locations_others_config | prod | 3 | NOT SHOWN |
| nginx_frontend_domain | dynamic_dns_resolution | dyn | 2 | effect shown: dynamic-dns-proxies-through-the-variable (effect) |
| nginx_frontend_mail | domain | base | 0 | effect shown: nginx-config-valid-and-running (state), mail-ports-listen (effect), auth-servers-point-each-protocol-at-its-stream (effect), streams-listen-and-stream-access-log-off (effect), smtp-25-greets-with-the-helo-name (effect), smtps-and-imaps-serve-the-frontend-certificate (effect), the-peer-serves-the-mail-backend (effect), smtp-25-delivers-through-the-proxy (effect), smtps-465-relays-the-client-login-to-the-backend (effect), imaps-993-logs-in-at-the-backend-and-sees-the-mail (effect), smtps-465-wrong-password-is-refused-by-the-backend (effect), imaps-993-wrong-password-is-refused-by-the-backend (effect), https-443-proxies-to-the-backend-web-interface (effect), the-backend-received-the-sessions-from-the-proxy (effect) |
| nginx_frontend_mail | mail_backend | base | 0 | effect shown: nginx-config-valid-and-running (state), mail-ports-listen (effect), auth-servers-point-each-protocol-at-its-stream (effect), streams-listen-and-stream-access-log-off (effect), streams-leave-the-backend-certificate-unverified (rendering), smtps-and-imaps-serve-the-frontend-certificate (effect), the-peer-serves-the-mail-backend (effect), smtp-25-delivers-through-the-proxy (effect), smtps-465-relays-the-client-login-to-the-backend (effect), imaps-993-logs-in-at-the-backend-and-sees-the-mail (effect), smtps-465-wrong-password-is-refused-by-the-backend (effect), imaps-993-wrong-password-is-refused-by-the-backend (effect), https-443-proxies-to-the-backend-web-interface (effect), the-backend-received-the-sessions-from-the-proxy (effect) |
| nginx_frontend_mail | frontend_sslprefix | base | 0 | effect shown: smtps-and-imaps-serve-the-frontend-certificate (effect), https-443-proxies-to-the-backend-web-interface (effect) |
| nginx_frontend_mail | letsencrypt_certificate | base | 0 | effect shown: smtps-and-imaps-serve-the-frontend-certificate (effect) |
| nginx_static | domain | base | 0 | effect shown: nginx-config-valid (rendering), http-serves-www-root-for-the-domain (effect) |
| nginx_static | www_root | base | 0 | effect shown: nginx-config-valid (rendering), http-serves-www-root-for-the-domain (effect) |
| nginx_static_domain | domain | base | 1 | effect shown: nginx-config-valid (rendering), http-redirects-to-https-same-host (effect), https-serves-www-root (effect), https-no-directory-listing (effect), served-certificate-is-the-bundle (effect), https-name-verifies (effect), tls12-only (effect), server-cipher-order-and-dh-group (effect), ecdh-curve-prime256v1 (effect) |
| nginx_static_domain | www_root | base | 1 | effect shown: nginx-config-valid (rendering), https-serves-www-root (effect), https-no-directory-listing (effect), served-certificate-is-the-bundle (effect), https-name-verifies (effect), tls12-only (effect), server-cipher-order-and-dh-group (effect), ecdh-curve-prime256v1 (effect) |
| nginx_static_domain | static_sslprefix | base | 1 | effect shown: served-certificate-is-the-bundle (effect), https-name-verifies (effect) |
| nginx_static_domain | ssl | base | 1 | effect shown: https-serves-www-root (effect), served-certificate-is-the-bundle (effect), https-name-verifies (effect) |
| nginx_static_domain | manage_ssl | base | 1 | effect shown: served-certificate-is-the-bundle (effect), https-name-verifies (effect) |
| nginx_static_domain | redirect_to_https | base | 1 | effect shown: nginx-config-valid (rendering), http-redirects-to-https-same-host (effect), https-name-verifies (effect) |
| nginx_static_domain | letsencrypt_certificate | prod | 1 | effect shown: prod-an-unknown-host-gets-404-from-the-default-server (effect), prod-serves-the-letsencrypt-shaped-files (effect), prod-the-domain-still-redirects-to-https (effect) |
| nginx_static_domain | server_default_create | prod | 1 | effect shown: prod-an-unknown-host-gets-404-from-the-default-server (effect), prod-serves-the-letsencrypt-shaped-files (effect), prod-the-domain-still-redirects-to-https (effect) |
| nginx_static_domain | www_root | rhel | 1 | effect shown: on-redhat-https-is-served-with-the-key-from-pki-tls-private (effect), on-redhat-https-serves-www-root (effect) |
| node_base | ssh_acl | base | 37 | state read only: the-base-components-are-all-applied (state), the-firewall-is-firewall-secure-with-the-acl (state) |
| node_base | ssh_strict | prod | 37 | effect shown: production-parameters-strict-keep-and-boot-run (state), prod-two-unmanaged-rules-are-planted (effect), prod-the-agent-run-keeps-the-matching-rule (effect) |
| node_base | firewall_strict_purge | prod | 11 | effect shown: production-parameters-strict-keep-and-boot-run (state), prod-two-unmanaged-rules-are-planted (effect), prod-the-agent-run-keeps-the-matching-rule (effect) |
| node_base | firewall_ignore_patterns | prod | 11 | effect shown: production-parameters-strict-keep-and-boot-run (state), prod-two-unmanaged-rules-are-planted (effect), prod-the-agent-run-keeps-the-matching-rule (effect) |
| node_base | run_puppet_on_boot | prod | 2 | effect shown: production-parameters-strict-keep-and-boot-run (state), prod-two-unmanaged-rules-are-planted (effect), prod-the-agent-run-keeps-the-matching-rule (effect) |
| node_base_desktop | log_target | base | 0 | rendering only: logs-forwarded-to-the-log-target (rendering) |
| node_base_desktop | log_target_ip | base | 0 | rendering only: logs-forwarded-to-the-log-target (rendering) |
| node_base_desktop | manage_gnome_screenlock | base | 0 | effect shown: gnome-lock-policy-served (effect) |
| openvpn_domain | join_user | base | 0 | effect shown: smb-conf-joins-as-a-domain-member (rendering), the-node-is-joined-to-the-domain (effect), domain-users-and-groups-resolve-through-winbind (state), the-dc-holds-the-node-machine-account (effect) |
| openvpn_domain | join_password | base | 0 | whole-file citation only; whole file: smb-conf-joins-as-a-domain-member, the-node-is-joined-to-the-domain, the-dc-holds-the-node-machine-account |
| openvpn_domain | domain_hostname | base | 0 | effect shown: smb-conf-joins-as-a-domain-member (rendering), kerberos-realms-against-the-dc (effect), the-dc-name-resolves-through-wins (effect) |
| openvpn_domain | domain_netbios_name | base | 0 | effect shown: smb-conf-joins-as-a-domain-member (rendering), the-node-is-joined-to-the-domain (effect), domain-users-and-groups-resolve-through-winbind (state), pam-winbind-requires-the-group-and-openvpn-pam-installed (rendering), the-dc-holds-the-node-machine-account (effect), domain-users-for-the-login-checks (effect), pam-logins-through-winbind (effect), kerberos-realms-against-the-dc (effect), the-dc-name-resolves-through-wins (effect) |
| openvpn_domain | domain_tld | base | 0 | effect shown: smb-conf-joins-as-a-domain-member (rendering), the-node-is-joined-to-the-domain (effect), domain-users-and-groups-resolve-through-winbind (state), the-dc-holds-the-node-machine-account (effect), kerberos-realms-against-the-dc (effect), the-dc-name-resolves-through-wins (effect) |
| openvpn_domain | winbind_separator | base | 0 | effect shown: pam-winbind-requires-the-group-and-openvpn-pam-installed (rendering), domain-users-for-the-login-checks (effect), pam-logins-through-winbind (effect) |
| openvpn_domain | groups | base | 0 | effect shown: pam-winbind-requires-the-group-and-openvpn-pam-installed (rendering), domain-users-for-the-login-checks (effect), pam-logins-through-winbind (effect) |
| openvpn_nm_connection | vpn_username | base | 0 | effect shown: vpn-settings-from-the-parameters (effect), only-the-local-user-may-use-it (effect), uuid-is-the-stable-version-5-uuid-of-the-name (effect), a-test-vpn-pki-and-route (effect), the-peer-serves-openvpn (effect), the-profile-connects-with-the-password (effect), the-server-accepted-the-user (effect), a-wrong-password-does-not-connect (effect), the-server-refused-the-wrong-password (effect) |
| openvpn_nm_connection | local_username | base | 0 | effect shown: vpn-settings-from-the-parameters (effect), only-the-local-user-may-use-it (effect), uuid-is-the-stable-version-5-uuid-of-the-name (effect) |
| openvpn_nm_connection | remote | base | 0 | effect shown: vpn-settings-from-the-parameters (effect), only-the-local-user-may-use-it (effect), uuid-is-the-stable-version-5-uuid-of-the-name (effect), a-test-vpn-pki-and-route (effect), the-peer-serves-openvpn (effect), the-profile-connects-with-the-password (effect), the-server-accepted-the-user (effect), a-wrong-password-does-not-connect (effect), the-server-refused-the-wrong-password (effect) |
| openvpn_nm_connection | ca_crt | base | 0 | effect shown: profile-file-root-only (rendering), networkmanager-loads-the-vpn-profile (effect), vpn-settings-from-the-parameters (effect), only-the-local-user-may-use-it (effect), uuid-is-the-stable-version-5-uuid-of-the-name (effect), a-test-vpn-pki-and-route (effect), the-peer-serves-openvpn (effect), the-profile-connects-with-the-password (effect), the-server-accepted-the-user (effect), a-wrong-password-does-not-connect (effect), the-server-refused-the-wrong-password (effect) |
| openvpn_server | lan_static_ip | base | 0 | effect shown: server-listens-on-the-bound-address (effect), server-config-rendered (rendering), bridge-holds-the-lan-address-and-tap0 (effect), networking-brings-up-the-bridge-at-boot (state), vpn-account-on-the-server (effect), client-connects-gets-a-pool-address-and-reaches-the-server-side (effect), the-stand-in-primary-interface-comes-back-at-boot (effect), after-a-reboot-the-bridge-and-the-server-are-back (effect), after-a-reboot-a-client-connects-again (effect) |
| openvpn_server | lan_netmask | base | 0 | effect shown: server-listens-on-the-bound-address (effect), server-config-rendered (rendering), bridge-holds-the-lan-address-and-tap0 (effect), networking-brings-up-the-bridge-at-boot (state), vpn-account-on-the-server (effect), client-connects-gets-a-pool-address-and-reaches-the-server-side (effect), the-stand-in-primary-interface-comes-back-at-boot (effect), after-a-reboot-the-bridge-and-the-server-are-back (effect), after-a-reboot-a-client-connects-again (effect) |
| openvpn_server | lan_network | base | 0 | effect shown: bridge-holds-the-lan-address-and-tap0 (effect), networking-brings-up-the-bridge-at-boot (state), the-stand-in-primary-interface-comes-back-at-boot (effect), after-a-reboot-the-bridge-and-the-server-are-back (effect), after-a-reboot-a-client-connects-again (effect) |
| openvpn_server | lan_broadcast | base | 0 | effect shown: bridge-holds-the-lan-address-and-tap0 (effect), networking-brings-up-the-bridge-at-boot (state), the-stand-in-primary-interface-comes-back-at-boot (effect), after-a-reboot-the-bridge-and-the-server-are-back (effect), after-a-reboot-a-client-connects-again (effect) |
| openvpn_server | vpn_pool_start | base | 0 | effect shown: server-listens-on-the-bound-address (effect), server-config-rendered (rendering), vpn-account-on-the-server (effect), client-connects-gets-a-pool-address-and-reaches-the-server-side (effect), after-a-reboot-a-client-connects-again (effect) |
| openvpn_server | vpn_pool_end | base | 0 | effect shown: server-listens-on-the-bound-address (effect), server-config-rendered (rendering), vpn-account-on-the-server (effect), client-connects-gets-a-pool-address-and-reaches-the-server-side (effect), after-a-reboot-a-client-connects-again (effect) |
| openvpn_server | lan_iface | base | 0 | the class default: server-listens-on-the-bound-address (effect), server-config-rendered (rendering), bridge-holds-the-lan-address-and-tap0 (effect), networking-brings-up-the-bridge-at-boot (state), vpn-account-on-the-server (effect), client-connects-gets-a-pool-address-and-reaches-the-server-side (effect), the-stand-in-primary-interface-comes-back-at-boot (effect), after-a-reboot-the-bridge-and-the-server-are-back (effect), after-a-reboot-a-client-connects-again (effect) |
| openvpn_server | lan_bridge_iface | base | 0 | the class default: server-listens-on-the-bound-address (effect), server-config-rendered (rendering), bridge-holds-the-lan-address-and-tap0 (effect), networking-brings-up-the-bridge-at-boot (state), vpn-account-on-the-server (effect), client-connects-gets-a-pool-address-and-reaches-the-server-side (effect), the-stand-in-primary-interface-comes-back-at-boot (effect), after-a-reboot-the-bridge-and-the-server-are-back (effect), after-a-reboot-a-client-connects-again (effect) |
| openvpn_server | local | base | 0 | effect shown: server-listens-on-the-bound-address (effect), server-config-rendered (rendering), vpn-account-on-the-server (effect), client-connects-gets-a-pool-address-and-reaches-the-server-side (effect), the-stand-in-primary-interface-comes-back-at-boot (effect) |
| openvpn_server | local_interface | base | 0 | effect shown: bridge-holds-the-lan-address-and-tap0 (effect), networking-brings-up-the-bridge-at-boot (state) |
| openvpn_server | push_dns_server | other | 1 | state read only: another-dns-cipher-and-isolation-off (state) |
| openvpn_server | cipher | other | 0 | state read only: another-dns-cipher-and-isolation-off (state) |
| openvpn_server | client_isolation | other | 0 | state read only: another-dns-cipher-and-isolation-off (state) |
| openvpn_server | compression | nocomp | 0 | effect shown: nocomp-the-server-carries-no-compression (effect), nocomp-vpn-account-on-the-server (effect), nocomp-a-client-without-compression-connects (effect), nocomp-the-data-channel-is-uncompressed-both-ways (effect) |
| openvpn_set_vpn_passwd_file | file_path | base | 0 | rendering only: script-installed-with-the-list (rendering) |
| openvpn_set_vpn_passwd_file | vpn_list | base | 0 | effect shown: script-installed-with-the-list (rendering), a-test-vpn-pki-and-route (effect), vpn-profiles-and-a-dialog-stub (effect), the-peer-serves-openvpn-accepting-pass-a (effect), matching-answers-set-the-listed-connection (effect), the-peer-now-accepts-pass-c (effect), a-second-run-changes-the-password (effect) |
| packages_base | unattended_upgrades | unattended | 1 | state read only: unattended-upgrades-installed-when-asked (state) |
| packages_base | unattended_upgrades | rhel-unattended | 1 | state read only: on-redhat-dnf-automatic-installed-when-asked (state) |
| postfix_smtp_base | smtp_hostname | base | 0 | effect shown: smtpd-on-the-configured-port-with-the-hostname (rendering), starttls-presents-the-sslprefix-bundle (effect) |
| postfix_smtp_base | smtp_sslprefix | base | 0 | effect shown: starttls-presents-the-sslprefix-bundle (effect) |
| postfix_smtp_base | postfix_port | base | 0 | rendering only: smtpd-on-the-configured-port-with-the-hostname (rendering) |
| postfix_smtp_base | smtp_users | base | 0 | whole-file citation only; whole file: sasl-user-authenticates-through-dovecot, client-access-map-allows-the-listed-ip |
| postfix_smtp_base | allowed_client_ips | base | 0 | NOT SHOWN |
| postfix_smtp_base | allowed_mail_from_addresses | base | 0 | NOT SHOWN |
| postfix_smtp_base | allowed_users_per_mail_from_address | base | 0 | NOT SHOWN |
| postfix_smtp_base | do_not_warn_from_addresses_regexes | base | 0 | effect shown: relayed-to-another-domain (effect), the-sink-received-the-relayed-mail (effect) |
| rsyslog_apparmor_exception | logs_dir | base | 1 | effect shown: local-exception-file (rendering), profile-compiles-with-the-exception (effect), confined-rsyslogd-writes-to-logs-dir (effect), a-directory-outside-the-exception-stays-denied (effect) |
| rsyslog_base | ssldir_override | override | 1 | rendering only: the-catalog-copies-from-the-override (rendering) |
| rsyslog_client | target | base | 36 | effect shown: forwarding-rule-sends-everything-over-tls (rendering), tls-material-is-the-nodes-puppet-identity (rendering), the-target-is-pinned-in-hosts (state), the-server-received-the-line-from-the-node (effect), a-line-is-written-to-auth-log (effect), the-server-received-the-auth-log-line (effect), the-forwarding-rule-drifts (effect), the-agent-run-restores-the-rule-and-restarts-rsyslog-once (effect) |
| rsyslog_client | target_ip | base | 0 | effect shown: the-target-is-pinned-in-hosts (state), rsyslog-starts-without-a-config-error (effect) |
| rsyslog_client | forward_auth_log | base | 1 | effect shown: forwarding-rule-sends-everything-over-tls (rendering), tls-material-is-the-nodes-puppet-identity (rendering), the-server-received-the-line-from-the-node (effect), rsyslog-starts-without-a-config-error (effect), a-line-is-written-to-auth-log (effect), the-server-received-the-auth-log-line (effect), the-forwarding-rule-drifts (effect), the-agent-run-restores-the-rule-and-restarts-rsyslog-once (effect) |
| rsyslog_client | ssldir_override | options | 1 | rendering only: options-render-the-forwarding-rules (rendering), options-copy-the-tls-files-from-the-ssldir-override (rendering) |
| rsyslog_client | check_names | options | 0 | effect shown: options-render-the-forwarding-rules (rendering), options-the-peer-runs-a-tls-log-server-on-the-port (effect), options-a-line-arrives-under-name-checking-on-the-port (effect), options-the-server-received-the-line-on-the-port (effect), options-a-line-is-written-to-auth-log (effect), options-the-server-received-the-auth-log-line-on-the-port (effect), options-a-peer-name-the-certificate-lacks-is-refused (effect), options-the-server-did-not-receive-the-line-for-the-wrong-name (effect) |
| rsyslog_client | failover | options | 0 | effect shown: options-render-the-forwarding-rules (rendering), options-the-peer-runs-a-tls-log-server-on-the-port (effect), options-a-line-arrives-under-name-checking-on-the-port (effect), options-the-server-received-the-line-on-the-port (effect), options-a-line-is-written-to-auth-log (effect), options-the-server-received-the-auth-log-line-on-the-port (effect), options-a-peer-name-the-certificate-lacks-is-refused (effect), options-the-server-did-not-receive-the-line-for-the-wrong-name (effect) |
| rsyslog_client | failover_ip | options | 0 | rendering only: options-render-the-forwarding-rules (rendering) |
| rsyslog_client | port | options | 36 | effect shown: options-render-the-forwarding-rules (rendering), options-the-peer-runs-a-tls-log-server-on-the-port (effect), options-a-line-arrives-under-name-checking-on-the-port (effect), options-the-server-received-the-line-on-the-port (effect), options-a-line-is-written-to-auth-log (effect), options-the-server-received-the-auth-log-line-on-the-port (effect), options-a-peer-name-the-certificate-lacks-is-refused (effect), options-the-server-did-not-receive-the-line-for-the-wrong-name (effect) |
| rsyslog_client | target | failover | 36 | whole-file citation only; whole file: with-the-first-target-down-lines-go-to-the-failover, the-failover-server-received-the-line-from-the-node |
| rsyslog_client | target_ip | failover | 0 | NOT SHOWN |
| rsyslog_client | failover | failover | 0 | effect shown: failover-the-peer-runs-a-tls-log-server (effect), with-the-first-target-down-lines-go-to-the-failover (effect), the-failover-server-received-the-line-from-the-node (effect) |
| rsyslog_client | failover_ip | failover | 0 | effect shown: failover-the-peer-runs-a-tls-log-server (effect), with-the-first-target-down-lines-go-to-the-failover (effect), the-failover-server-received-the-line-from-the-node (effect) |
| rsyslog_client | forward_auth_log | failover | 1 | the class default; whole file: with-the-first-target-down-lines-go-to-the-failover, the-failover-server-received-the-line-from-the-node |
| rsyslog_server | port | custom | 1 | effect shown: custom-listener-config (rendering), custom-tls-listener-on-the-port (effect), custom-rotation-time-and-rule (state), custom-retention-values-and-cron (state), custom-remote-message-lands-under-the-root (effect) |
| rsyslog_server | log_root | custom | 1 | effect shown: custom-listener-config (rendering), custom-tls-listener-on-the-port (effect), custom-rotation-time-and-rule (state), custom-retention-values-and-cron (state), custom-remote-message-lands-under-the-root (effect) |
| rsyslog_server | active_days | custom | 1 | effect shown: custom-listener-config (rendering), custom-tls-listener-on-the-port (effect), custom-rotation-time-and-rule (state), custom-retention-values-and-cron (state), custom-remote-message-lands-under-the-root (effect) |
| rsyslog_server | retention_days | custom | 1 | effect shown: custom-listener-config (rendering), custom-tls-listener-on-the-port (effect), custom-rotation-time-and-rule (state), custom-retention-values-and-cron (state), custom-remote-message-lands-under-the-root (effect) |
| rsyslog_server | rotation_hour | custom | 1 | effect shown: custom-listener-config (rendering), custom-tls-listener-on-the-port (effect), custom-rotation-time-and-rule (state), custom-retention-values-and-cron (state), custom-remote-message-lands-under-the-root (effect) |
| rsyslog_server | rotation_minute | custom | 1 | effect shown: custom-listener-config (rendering), custom-tls-listener-on-the-port (effect), custom-rotation-time-and-rule (state), custom-retention-values-and-cron (state), custom-remote-message-lands-under-the-root (effect) |
| rsyslog_server | retention_hour | custom | 1 | effect shown: custom-listener-config (rendering), custom-tls-listener-on-the-port (effect), custom-rotation-time-and-rule (state), custom-retention-values-and-cron (state), custom-remote-message-lands-under-the-root (effect) |
| rsyslog_server | retention_minute | custom | 1 | effect shown: custom-listener-config (rendering), custom-tls-listener-on-the-port (effect), custom-rotation-time-and-rule (state), custom-retention-values-and-cron (state), custom-remote-message-lands-under-the-root (effect) |
| sftp_only | user_name | base | undeterminable | effect shown: allow-block-from-the-whitelist (rendering), deny-block-from-other-addresses (rendering), an-sftp-user-and-its-jail (effect), sftp-works-in-the-jail-and-nothing-else (effect) |
| sftp_only | ip_whitelist | base | undeterminable | effect shown: allow-block-from-the-whitelist (rendering), deny-block-from-other-addresses (rendering), an-sftp-user-and-its-jail (effect), sftp-works-in-the-jail-and-nothing-else (effect) |
| sftp_only | directory | base | undeterminable | NOT SHOWN |
| sftp_only | ip_whitelist | open | undeterminable | rendering only: open-the-jail-from-any-address-with-passwords-and-no-deny-block (rendering) |
| sftp_only | password_authentication | open | undeterminable | rendering only: open-the-jail-from-any-address-with-passwords-and-no-deny-block (rendering) |
| ssh_secure | client_alive_interval | base | 0 | effect shown: client-alive (rendering), unchanged-hardening-defaults (rendering), login-test-accounts-and-key (effect), an-idle-session-is-ended-after-the-interval (effect) |
| ssh_secure | password_authentication | password | 0 | effect shown: with-password-authentication-a-password-logs-in (effect) |
| ssl_base | myprefix | base | 19 | effect shown: the-key-is-private-and-matches-the-certificate (rendering), the-bundle-is-the-leaf-then-its-issuer (effect), the-key-drifts (effect), the-agent-run-restores-the-key-and-restarts-the-service-once (effect), the-bundle-drifts (effect), the-agent-run-restores-the-bundle-and-restarts-the-service-once (effect) |
| ssl_base | myservice | base | 1 | effect shown: the-key-is-private-and-matches-the-certificate (rendering), the-bundle-is-the-leaf-then-its-issuer (effect), the-key-drifts (effect), the-agent-run-restores-the-key-and-restarts-the-service-once (effect), the-bundle-drifts (effect), the-agent-run-restores-the-bundle-and-restarts-the-service-once (effect) |
| ssl_base | myservicename | base | 1 | effect shown: the-key-is-private-and-matches-the-certificate (rendering), the-bundle-is-the-leaf-then-its-issuer (effect), the-key-drifts (effect), the-agent-run-restores-the-key-and-restarts-the-service-once (effect), the-bundle-drifts (effect), the-agent-run-restores-the-bundle-and-restarts-the-service-once (effect) |
| ssl_base | letsencrypt_certificate | letsencrypt | 20 | rendering only: letsencrypt-key-and-bundle (rendering) |
| ssl_base | owner | owners | 1 | rendering only: other-owners-and-groups (rendering) |
| ssl_base | group | owners | 1 | rendering only: other-owners-and-groups (rendering) |
| ssl_nginx | sslprefix | base | 0 | rendering only: private-key-installed-root-only (rendering), nginx-bundle-cert-then-intermediate (rendering), bundle-certificate-matches-the-key (rendering) |
| ssl_nginx_domain | sslprefix | base | 18 | effect shown: the-key-is-private-and-matches-the-certificate (rendering), the-bundle-is-the-leaf-then-its-issuer (effect), nginx-serves-tls-with-the-pair (effect) |
| ssl_nginx_domain | letsencrypt_certificate | letsencrypt | 19 | effect shown: letsencrypt-key-is-private-and-matches-the-certificate (rendering), letsencrypt-bundle-is-the-leaf-then-its-chain (effect), letsencrypt-pair-served-by-nginx (effect) |
| ssl_postfix | sslprefix | base | 0 | rendering only: private-key-installed-root-only (rendering) |
| ssl_postfix | letsencrypt_certificate | base | 0 | rendering only: private-key-installed-root-only (rendering) |
| ssl_postfix | letsencrypt_certificate | letsencrypt | 0 | NOT SHOWN |
| sync | localdir | base | undeterminable | effect shown: script-installed-root-0755 (rendering), script-carries-the-parameters (rendering), script-is-valid-bash (effect) |
| sync | remotedir | base | undeterminable | effect shown: script-installed-root-0755 (rendering), script-carries-the-parameters (rendering), script-is-valid-bash (effect) |
| sync | localuser | base | undeterminable | state read only: daily-cron-for-the-local-user (state) |
| sync | remoteuser | base | undeterminable | effect shown: script-installed-root-0755 (rendering), script-carries-the-parameters (rendering), script-is-valid-bash (effect) |
| sync | hour | base | undeterminable | state read only: daily-cron-for-the-local-user (state) |
| sync | minute | base | undeterminable | state read only: daily-cron-for-the-local-user (state) |
| sync | hostlist | base | undeterminable | effect shown: script-installed-root-0755 (rendering), script-carries-the-parameters (rendering), script-is-valid-bash (effect) |
| sync | suffix | base | undeterminable | effect shown: script-installed-root-0755 (rendering), script-carries-the-parameters (rendering), script-is-valid-bash (effect) |
| sync | bwlimit_mbitps | base | undeterminable | effect shown: bandwidth-limit-converted (rendering), the-script-mirrors-the-remote-dir (effect) |
| sync | localuser | other | undeterminable | state read only: no-limit-another-port-and-local-user (state) |
| sync | hostlist | other | undeterminable | state read only: no-limit-another-port-and-local-user (state) |
| sync | bwlimit_mbitps | other | undeterminable | the class default: no-limit-another-port-and-local-user (state) |
| sysmon_fs_health | basedir | base | 0 | effect shown: check-script-rendered (effect), nagios-may-run-it-through-sudo (rendering) |
| sysmon_fs_health | size_threshold | base | 0 | effect shown: check-script-rendered (effect), nagios-may-run-it-through-sudo (rendering) |
| sysmon_fs_health | nfiles | base | 0 | effect shown: check-script-rendered (effect), nagios-may-run-it-through-sudo (rendering) |
| sysmon_integrity_master | filelist | base | 0 | effect shown: checklist-script-rendered (effect) |
| sysmon_integrity_node | checklist | base | 0 | effect shown: check-script-carries-the-checklist (effect) |
| sysmon_mysqldump_health | mysqluser | base | 0 | effect shown: check-script-rendered (effect) |
| sysmon_mysqldump_health | mysqlpassword | base | 0 | effect shown: check-script-rendered (effect) |
| sysmon_mysqldump_health | dirs | base | 0 | effect shown: check-script-rendered (effect), a-mysql-server-with-a-dump (effect), restores-are-checked (effect) |
| user | myname | base | undeterminable | effect shown: user-and-own-primary-group (state), no-supplementary-groups (state), home-created-and-owned (rendering), password-hash-set (state), the-given-key-is-pushed (rendering), key-file-owned-and-private (rendering), the-password-logs-in-and-a-wrong-one-is-refused (effect), no-ecryptfs-passphrase-files (state), an-out-of-band-key-is-planted (effect), the-agent-run-purges-the-out-of-band-key (effect), the-pushed-key-logs-in (effect), another-key-is-refused (effect) |
| user | myhash | base | undeterminable | effect shown: user-and-own-primary-group (state), no-supplementary-groups (state), home-created-and-owned (rendering), password-hash-set (state), the-given-key-is-pushed (rendering), key-file-owned-and-private (rendering), the-password-logs-in-and-a-wrong-one-is-refused (effect), no-ecryptfs-passphrase-files (state), an-out-of-band-key-is-planted (effect), the-agent-run-purges-the-out-of-band-key (effect), the-pushed-key-logs-in (effect), another-key-is-refused (effect) |
| user | mykey | base | undeterminable | effect shown: user-and-own-primary-group (state), no-supplementary-groups (state), home-created-and-owned (rendering), password-hash-set (state), the-given-key-is-pushed (rendering), key-file-owned-and-private (rendering), the-password-logs-in-and-a-wrong-one-is-refused (effect), no-ecryptfs-passphrase-files (state), an-out-of-band-key-is-planted (effect), the-agent-run-purges-the-out-of-band-key (effect), the-pushed-key-logs-in (effect), another-key-is-refused (effect) |
| user | myhash | locked | undeterminable | effect shown: the-wrapper-passes-a-locked-hash-home-shell-and-groups (effect) |
| user | mykey | locked | undeterminable | effect shown: the-wrapper-passes-a-locked-hash-home-shell-and-groups (effect) |
| user | mygrouplist | locked | undeterminable | effect shown: the-wrapper-passes-a-locked-hash-home-shell-and-groups (effect) |
| user | myhome | locked | undeterminable | effect shown: the-wrapper-passes-a-locked-hash-home-shell-and-groups (effect) |
| user | myhomemode | locked | undeterminable | effect shown: the-wrapper-passes-a-locked-hash-home-shell-and-groups (effect) |
| user | user_shell | locked | undeterminable | effect shown: the-wrapper-passes-a-locked-hash-home-shell-and-groups (effect) |
| user | mykey | emptykey | undeterminable | rendering only: the-wrapper-passes-an-empty-key (rendering) |
| user_base | myname | base | undeterminable | effect shown: user-and-own-primary-group (state), no-supplementary-groups (state), home-created-and-owned (rendering), password-hash-set (state), the-pushed-key-is-the-only-authorized-key (effect), the-password-logs-in-and-a-wrong-one-is-refused (effect), an-out-of-band-key-is-planted (effect), the-agent-run-purges-the-out-of-band-key (effect), the-pushed-key-logs-in (effect), another-key-is-refused (effect) |
| user_base | myhash | base | undeterminable | effect shown: user-and-own-primary-group (state), no-supplementary-groups (state), home-created-and-owned (rendering), password-hash-set (state), the-pushed-key-is-the-only-authorized-key (effect), the-password-logs-in-and-a-wrong-one-is-refused (effect), an-out-of-band-key-is-planted (effect), the-agent-run-purges-the-out-of-band-key (effect) |
| user_base | ignorekey | base | undeterminable | effect shown: the-pushed-key-is-the-only-authorized-key (effect), an-out-of-band-key-is-planted (effect), the-agent-run-purges-the-out-of-band-key (effect), the-pushed-key-logs-in (effect), another-key-is-refused (effect) |
| user_base | mykey | base | undeterminable | effect shown: the-pushed-key-is-the-only-authorized-key (effect), an-out-of-band-key-is-planted (effect), the-agent-run-purges-the-out-of-band-key (effect), the-pushed-key-logs-in (effect), another-key-is-refused (effect) |
| user_base | myhash | locked | undeterminable | effect shown: a-locked-hash-with-other-home-shell-and-groups (effect) |
| user_base | mygrouplist | locked | undeterminable | effect shown: a-locked-hash-with-other-home-shell-and-groups (effect) |
| user_base | myhome | locked | undeterminable | effect shown: a-locked-hash-with-other-home-shell-and-groups (effect) |
| user_base | myhomemode | locked | undeterminable | effect shown: a-locked-hash-with-other-home-shell-and-groups (effect) |
| user_base | user_shell | locked | undeterminable | effect shown: a-locked-hash-with-other-home-shell-and-groups (effect) |
| user_base | mykey | emptykey | undeterminable | rendering only: an-empty-key-pushes-an-unusable-key (rendering) |
| user_base | ignorekey | ignorekey | undeterminable | state read only: with-ignorekey-no-key-is-pushed (state) |
| user_base | ignorekey | ecryptfs | undeterminable | NOT SHOWN |
| user_base | myppsigs | ecryptfs | undeterminable | effect shown: ecryptfs-the-wrapped-passphrase-is-pushed (rendering), ecryptfs-the-login-password-unwraps-the-mount-passphrase (effect), ecryptfs-the-pushed-passphrase-opens-the-home (effect), ecryptfs-the-wrapped-passphrase-is-damaged-out-of-band (effect), ecryptfs-the-agent-run-repairs-it (effect) |
| user_base | myppwrapped | ecryptfs | undeterminable | effect shown: ecryptfs-the-wrapped-passphrase-is-pushed (rendering), ecryptfs-the-login-password-unwraps-the-mount-passphrase (effect), ecryptfs-the-pushed-passphrase-opens-the-home (effect), ecryptfs-the-wrapped-passphrase-is-damaged-out-of-band (effect), ecryptfs-the-agent-run-repairs-it (effect) |
| user_base | mygrouplist | sudogroup | undeterminable | state read only: sudogroup-a-list-beginning-with-sudo-keeps-the-own-group (state) |
| user_desktop | myname | base | 0 | effect shown: user-with-own-primary-group (state), desktop-groups (state), the-given-key-is-pushed (rendering), kde-lock-settings-applied-in-the-session (rendering), the-given-password-logs-in (effect) |
| user_desktop | myhash | base | 0 | effect shown: user-with-own-primary-group (state), desktop-groups (state), the-given-key-is-pushed (rendering), kde-lock-settings-applied-in-the-session (rendering), the-given-password-logs-in (effect) |
| user_desktop | mykey | base | 0 | effect shown: user-with-own-primary-group (state), desktop-groups (state), the-given-key-is-pushed (rendering), kde-lock-settings-applied-in-the-session (rendering), the-given-password-logs-in (effect) |
| user_desktop | mygrouplist | base | 0 | state read only: user-with-own-primary-group (state), desktop-groups (state), the-given-key-is-pushed (rendering), kde-lock-settings-applied-in-the-session (rendering) |
| user_desktop | mygrouplist | sudofirst | 0 | state read only: sudofirst-the-own-group-stays-primary (state) |
| user_desktop | ignorekey | hashman | 0 | effect shown: hashman-the-account-as-hashman-declares-it (effect), hashman-the-wrapped-passphrase-is-pushed (rendering), hashman-the-login-password-unwraps-the-mount-passphrase (effect), hashman-the-pushed-passphrase-opens-the-home (effect) |
| user_desktop | myppsigs | hashman | 0 | effect shown: hashman-the-account-as-hashman-declares-it (effect), hashman-the-wrapped-passphrase-is-pushed (rendering), hashman-the-login-password-unwraps-the-mount-passphrase (effect), hashman-the-pushed-passphrase-opens-the-home (effect) |
| user_desktop | myppwrapped | hashman | 0 | effect shown: hashman-the-account-as-hashman-declares-it (effect), hashman-the-wrapped-passphrase-is-pushed (rendering), hashman-the-login-password-unwraps-the-mount-passphrase (effect), hashman-the-pushed-passphrase-opens-the-home (effect) |
| user_desktop_sudoer | myname | base | 0 | effect shown: user-with-own-primary-group (state), desktop-and-admin-groups (state), the-given-key-is-pushed (rendering), kde-lock-settings-applied-in-the-session (rendering), the-given-password-logs-in (effect) |
| user_desktop_sudoer | myhash | base | 0 | effect shown: user-with-own-primary-group (state), desktop-and-admin-groups (state), the-given-key-is-pushed (rendering), kde-lock-settings-applied-in-the-session (rendering), the-given-password-logs-in (effect) |
| user_desktop_sudoer | mykey | base | 0 | effect shown: user-with-own-primary-group (state), desktop-and-admin-groups (state), the-given-key-is-pushed (rendering), kde-lock-settings-applied-in-the-session (rendering), the-given-password-logs-in (effect) |
| user_desktop_sudoer | mygrouplist | base | 0 | effect shown: user-with-own-primary-group (state), desktop-and-admin-groups (state), the-user-may-run-any-command-with-sudo (effect), the-given-key-is-pushed (rendering), kde-lock-settings-applied-in-the-session (rendering), the-user-becomes-root-with-sudo (effect) |
| user_desktop_sudoer | mygrouplist | sudofirst | 0 | state read only: sudofirst-the-own-group-stays-primary (state) |
| user_desktop_sudoer | ignorekey | hashman | 0 | effect shown: hashman-the-account-as-hashman-declares-it (effect), hashman-the-wrapped-passphrase-is-pushed (rendering), hashman-the-login-password-unwraps-the-mount-passphrase (effect), hashman-the-pushed-passphrase-opens-the-home (effect) |
| user_desktop_sudoer | myppsigs | hashman | 0 | effect shown: hashman-the-account-as-hashman-declares-it (effect), hashman-the-wrapped-passphrase-is-pushed (rendering), hashman-the-login-password-unwraps-the-mount-passphrase (effect), hashman-the-pushed-passphrase-opens-the-home (effect) |
| user_desktop_sudoer | myppwrapped | hashman | 0 | effect shown: hashman-the-account-as-hashman-declares-it (effect), hashman-the-wrapped-passphrase-is-pushed (rendering), hashman-the-login-password-unwraps-the-mount-passphrase (effect), hashman-the-pushed-passphrase-opens-the-home (effect) |
| user_kde_lock_screen | screenlock_timeout_minutes | base | 1 | effect shown: lock-settings-in-the-users-kscreenlockerrc (rendering), applied-in-the-session-and-reloaded-live (effect), the-idle-session-locks-after-the-timeout (effect), the-user-turns-the-lock-off (effect), the-agent-run-turns-the-lock-back-on (effect) |
| user_kde_lock_screen | screenlock_timeout_minutes | timing | 1 | the class default: timing-the-user-logs-in (effect), timing-the-settings-reach-the-users-kscreenlockerrc (effect) |
| user_kde_lock_screen | screenlock_grace_seconds | timing | 1 | effect shown: timing-the-settings-reach-the-users-kscreenlockerrc (effect) |
| user_samba | myname | base | undeterminable | rendering only: user-created-with-split-name (rendering), samba-hash-set-for-the-user (rendering) |
| user_samba | mysmbhash | base | undeterminable | rendering only: user-created-with-split-name (rendering), samba-hash-set-for-the-user (rendering) |
| user_sudoer | myname | base | undeterminable | effect shown: user-with-own-primary-group (state), the-given-key-is-pushed (rendering), the-user-becomes-root-with-sudo (effect) |
| user_sudoer | myhash | base | undeterminable | effect shown: user-with-own-primary-group (state), the-given-key-is-pushed (rendering), the-user-becomes-root-with-sudo (effect) |
| user_sudoer | mykey | base | undeterminable | effect shown: user-with-own-primary-group (state), the-given-key-is-pushed (rendering), the-user-becomes-root-with-sudo (effect) |
| user_sudoer | mygrouplist | forwarded | undeterminable | state read only: forwarded-the-group-list-home-and-shell (state) |
| user_sudoer | ignorekey | forwarded | undeterminable | state read only: forwarded-the-group-list-home-and-shell (state) |
| user_sudoer | myhome | forwarded | undeterminable | state read only: forwarded-the-group-list-home-and-shell (state) |
| user_sudoer | myhomemode | forwarded | undeterminable | state read only: forwarded-the-group-list-home-and-shell (state) |
| user_sudoer | user_shell | forwarded | undeterminable | state read only: forwarded-the-group-list-home-and-shell (state) |
| user_sudoer | ignorekey | ecryptfs | undeterminable | rendering only: ecryptfs-the-forwarded-passphrase-is-pushed (rendering) |
| user_sudoer | myppsigs | ecryptfs | undeterminable | rendering only: ecryptfs-the-forwarded-passphrase-is-pushed (rendering) |
| user_sudoer | myppwrapped | ecryptfs | undeterminable | rendering only: ecryptfs-the-forwarded-passphrase-is-pushed (rendering) |
| user_sysmon | myname | base | undeterminable | rendering only: naemon-contact-file (rendering) |
| user_sysmon | myhash | base | undeterminable | effect shown: thruk-htpasswd-entry (rendering), the-thruk-entry-accepts-the-password (effect) |
| user_sysmon | myemail | base | undeterminable | rendering only: naemon-contact-file (rendering) |
| user_sysmon | mygrouplist | base | undeterminable | rendering only: naemon-contact-file (rendering) |
| users_sudoers | configs | base | undeterminable | effect shown: managed-user-is-a-sudoer (state), unmanaged-user-is-left-alone (state), the-managed-user-becomes-root-with-sudo (effect), an-unmanaged-account-made-by-hand (effect), the-agent-run-leaves-the-unmanaged-account-alone (effect) |
| users_sudoers | unmanaged_users | base | undeterminable | effect shown: managed-user-is-a-sudoer (state), unmanaged-user-is-left-alone (state), the-managed-user-becomes-root-with-sudo (effect), an-unmanaged-account-made-by-hand (effect), the-agent-run-leaves-the-unmanaged-account-alone (effect) |

17 NOT SHOWN, 1 accepted gap, 240 effect shown, 38 rendering only, 36 state read only, 11 the class default, 3 whole-file citation only

No parameter set by a run, or a deferred set (28): backup_rsnapshot_pre, extra_packages_el, filesystem_lib64, filesystem_yum, firewall, firewall_addon_hosting, firewall_addon_web, firewall_addon_xrdp, firewall_ipv6_drop, firewall_ipv6_drop_policy, firewall_ipv6_drop_policy_desktop, hashman_base, hashman_web, hello_world_flask_common, letsencrypt_certificate, linux_policies_common, nginx_default_removal, node_base_domain_desktop, postfix_smtp_node, puppet_backup, puppet_boot_run, puppet_commush, puppet_reports_cleanup, sysmon_backup, sysmon_base, sysmon_puppet_cert_status, user_kde_lock_screen_common, user_lock
