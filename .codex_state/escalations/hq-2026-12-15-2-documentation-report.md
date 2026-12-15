# HQ 2026-12-15 (2): the documentation stage, report and plan
**Status: for HQ and Salatiel. Nothing else is done until Salatiel has read it.**
- No lab was started, no wiki page changed and no script written.
- The old wiki (~/work/puppet_infrastructure.wiki, 29 pages, HEAD a198fd6) was read, not changed. infra_populi.wiki holds
  only its initial Home page.
- **Code read:** infra_populi at `ubuntu2604-confirmed` (a6e20ba8), with the upstream pin cf477c6 for what the pages
  were written against.
- **Production data:** puppet-nodes was read by the existing filter (every group but deleted/, tests/ and passwd/;
  names and counts only). The passwd layer and the params were not read.
- **How the pages were checked:** I checked Home, Node Configuration, Puppet Master Configuration and Rsyslog myself.
  Three agents checked the other 25 pages in three groups. Each was told to verify every claim in the code and to give
  file:line evidence. I re-checked a sample of their claims in the code (11, all confirmed).
- Items marked "unverified" are leads: checking them needs the lab or a source not on this laptop.

## 0. In short
- **Every page is out of date.** The three that matter most describe a toolchain that no longer exists:
  - Puppet Master Configuration (Puppet 5 from the bionic repo, 20 hand-installed modules at Puppet 5 versions,
    MCollective);
  - Node Configuration (`puppet cert`; an installer that installs Puppet 5);
  - Regenerate the Puppet CA (`puppet certregen`, `puppet cert`; both gone in OpenVox 8).
- **Wrong on almost every page:**
  - the old namespace;
  - `/opt/puppet-infrastructure`;
  - `firewall { ... action => }`: the migrated code uses `jump`, which is puppetlabs-firewall 8.3.0's name;
  - `sudo puppet ...`, which finds no `puppet` on stock Ubuntu 24.04/26.04 (cutover row 19).
- **Coverage:** 53 of the 91 classes are never shown declared on any page. 51 of them appear only as a row of Tested
  Puppet Classes, and two (mariadb_server, mysql_db) appear nowhere. Nothing the migration added (rename, local
  changes, findings, the documentation list, 26.04) is on any page.
- **Five code findings surfaced on the way (section 5).** They are not documentation questions. F1 and F2 can break
  production machines at the cutover, and HQ should rule on them before any page is written:
  - **F1:** local change #23 conflicts with the documented node installer's `ssldir`.
  - **F2:** production's one MySQL statement uses the API that is now mariadb_server.
  - **F3:** #46 breaks a custom `datadir` (production does not use one).
  - **F4:** node_base_desktop's `ssh_port` does not reach the firewall. This is a baseline defect; production does
    not use the parameter.
  - **F5:** util/ and node-examples/ were never migrated. The installer installs Puppet 5, and the examples name a
    class that does not exist.

## 1. Page by page
Verdicts:
- **rewrite:** most of the page goes.
- **update:** corrections and additions.
- **merge / retire:** the content moves elsewhere or is dropped.

Applies to every page and is not repeated below (each verified once):
- **The namespace:** `puppet_infrastructure::` → `infra_populi::` (references `Infra_populi::`), rename row 1.
- **The path:** `/opt/puppet-infrastructure` → `<filesystem::localdir>`, conventionally `/opt/infra-populi`, rename
  row 5.
- **Firewall rules:** `action =>` → `jump =>` (firewall_addon_web.pp:16-17; 10 manifests use `jump`, none `action`).
- **`sudo puppet`:** use `/opt/puppetlabs/bin/puppet`, or say that the installer patches sudo's secure_path
  (util/install-puppet-node.sh:165).
- **Links:** github.com/ghomem/puppet_infrastructure → the new repository and wiki.

| page | verdict | the main points (evidence in the subsections) |
|---|---|---|
| Home | update | supported releases; three pages unlinked (MCO, Demo LXD; encrypted homes only from the master page) |
| Why this module | update | name; requires Puppet 8/OpenVox 8 and pinned modules; supported OSes; the behaviour suite as evidence |
| Feature list | rewrite | "Ubuntu" only (RHEL 9 is verified); MariaDB only (Oracle MySQL is now a class); misses firewall, central logging, monitoring, DNS, network, desktop, AD/Samba, VPN clients, mail proxy, master helpers |
| Puppet Master Configuration | rewrite → script | section 2 |
| Hashman web configuration | update | wrong file path and key prefix; hashman_web needs hashman_base; missing Hiera keys; the CA steps belong in a script |
| Node Configuration | rewrite → existing script, migrated | below |
| Basic secure configuration | update | required Hiera keys; SSH rate limits; what node_base brings |
| Internal Caching Nameserver | update (wrong) | `lan_iface` does not open the nameserver: `allowed_networks` does |
| NGINX Static server | update (wrong claims) | the "default config can be removed only once" claim is wrong; `server_default_create` is described backwards; `$domain` is undefined on Puppet 8 |
| NGINX Frontend | update | the same wrong claim; the `ssl_nginx_domain` requirement; undocumented parameters; ordering |
| NGINX Frontend and Static with same SSL | merge into SSL for NGINX | it is one example with no context |
| SSL for NGINX | update (wrong) | "the frontend uses the same parameters" is wrong; "does not request or renew certificates" is wrong |
| MySQL Server configuration | rewrite, split in two | it documents what is now mariadb_server; mysql_server is a different class (finding F2) |
| Let's Encrypt certificates | rewrite | wrong provider values (`hetzner-cloud` fails on the certificate define); wrong renewal schedule; `sudo certbot` does not exist since #28 |
| OpenVPN Server | update | the rename's instance; compression (finding, rows 3 and 6); #7, #25 |
| Docker container behind NGINX | rewrite | the fork install is obsolete (upstream 10.4.1); the `latest` re-pull is back; two examples do not compile |
| Synchronization of local and remote directories | update | defines, not classes; `bindir` passed to backup_rsnapshot fails to compile; `hostlist` format; Ed25519 keys fail |
| Rsyslog Centralized Logging | update, after F1 | below |
| Desktop Configuration | update | `user_kde_lock_screen` is a define; the firewall needs `include firewall` to persist rules; node_base_desktop's other effects; F4 |
| User management with hashman | update | undocumented commands; `useradd` creates the user locked; RSA-only keys; the `ssh_in` group |
| User management with hashman and encrypted homes | update | a wrong define name; `mco` is gone; ecryptfs on 26.04 |
| Launching agent runs via SSH | update, ship as a util/ script | the certname list parsing; the firewall's SSH limits and `acl` |
| Security Updates | update | the surface lists name 22.04-era packages; schedule, threshold and RHEL behaviour |
| Regenerate the Puppet CA | rewrite → script | certregen, `puppet cert` and the CA paths are all gone on OpenVox 8 |
| Tested Puppet Classes | replace with a generated table | 22.04/24.04 columns, a retired class, missing classes, old counts |
| MCO command execution | retire | MCollective is gone (Puppet 6+); orphan files remain in the module (F5) |
| Demo environment with LXD | HQ's choice: rewrite or retire | 22.04 images; no OpenVox install; containers vs the VMs the lab verified on |

### Home, Why this module, Feature list
- **Home:**
  - "MCO command execution" and "Demo environment with LXD" are linked from no page. "User management with hashman and
    encrypted homes" is linked only from Puppet Master Configuration.
  - Nothing states the supported releases: Ubuntu 24.04 and 26.04 and RHEL 9, on OpenVox 8 (rules/salatiel_decisions.yml,
    2026-12-14; nodes.yml platforms). Nothing states that there is no 22.04 pass (cutover row 15).
- **Why this module:** the old name at L1 and L7. Missing: the OpenVox 8 requirement, the pinned module versions (the
  lab Puppetfile; metadata.json declares only stdlib ≥ 4.25.1 and no OS list), and the behaviour suite. The "12 years
  of stability" claim is unverified.
- **Feature list:**
  - L3 says "Ubuntu", but node_base has RedHat arms (node_base.pp:64, 113).
  - L11 says "MariaDB", but there is now also Oracle MySQL (mysql_server, mysql_db).
  - L9's "SMTP clients" omits postfix_smtp_base, an SMTP server.
  - Missing whole features that have classes: firewall_*, rsyslog_*, sysmon_*, caching_nameserver/dns_client,
    network_*, the desktop classes, openvpn_domain/user_samba, openvpn_nm_connection, nginx_frontend_mail, the
    puppet_* master helpers, extra_packages_el/filesystem_yum.

### Puppet Master Configuration (403 lines)
**Wrong / no longer applies:**
- **L1:** "Ubuntu 22.04". The new master is Ubuntu 26.04 (Hetzner, cutover row 14). The lab master is 24.04 with
  openvox-server 8.11.0.
- **L24-25:** Puppet 5's `puppet5-release-bionic` and `puppetserver`. Now OpenVox 8's release package and
  `openvox-server`.
- **L37-59:** 20 `puppet module install` lines at Puppet 5 versions (stdlib 4.25.1, firewall 1.9.0, nginx 0.15.0,
  mysql 10.5.0, letsencrypt 9.2.0, docker 3.14.0, ...).
  - The module now runs with the 27 pins of the lab Puppetfile (stdlib 9.7.0, firewall 8.3.0, nginx 8.4.0, mysql
    17.3.0, letsencrypt 13.4.0, docker 10.4.1, openvpn 12.0.0, ...), deployed with r10k. `puppet module list` must show
    no `invalid` (the module rules, CLAUDE.md).
  - rabbitmq, postgresql, vcsrepo and recursive_file_permissions are not infra_populi's dependencies: they are the
    site's.
- **L86-93:** cloning `ghomem/puppet_infrastructure` into `modules/puppet_infrastructure`. The module directory must
  be named `infra_populi` (metadata.json:2).
- **L137-155:** the master's node statement uses the old names and `action =>`.
  - L150 opens 61614 for MCollective, and node-examples/puppet.pp:6 includes `infra_populi::mcollective_master`, a
    class that does not exist. MCollective was removed in Puppet 6.
- **L178-271, the common.yaml example:**
  - `mcollective_node::*` (L186-190) is read by no code.
  - `%{hiera('...')}` is Hiera 3's interpolation; `%{lookup('...')}` is the current form. Whether OpenVox 8 still
    accepts `hiera()` in interpolation is unverified.
  - `filesystem::localdir: '/opt/puppet-infrastructure'` (rename row 5).
  - `gcc-4.8` in restricted_cmds is a 2014-era name.
  - `rsyslog::*`, `sudo::*` and `openvpn::server_directory` are module keys, not infra_populi's.
    `openvpn::server_directory` is now set by openvpn_server itself (openvpn_server.pp:154).
- **L384-398, Step 6 (strict_variables):** OpenVox 8 already defaults to `strict_variables = true` and `strict = error`.
  The step is obsolete, but its effect matters: a top-scope variable no source defines now fails the compile (section 4).

**Missing:**
- Hiera keys the code reads that the example lacks:
  - `puppet::compression` (puppet_backup.pp:12, default true);
  - `sysmon::basedir|address|backdir|backdays|compression` (sysmon_backup, the same lookups with `$mysystype = 'sysmon'`);
  - `hashman::client_side_timeout`, `server_side_timeout`, `active_session_expiration` (hashman_web.pp:38-40, with
    defaults).
- The required keys are not marked as required. The full list of lookups is short: 42 fixed keys, plus 18 forms built
  from `${clientcert}` (per-node overrides) or `${mysystype}`.
- The master needs puppet_backup, whose failures are now loud (#14, #15; cutover row 7). Nothing says to include it.
- The hashman plugin `hashman-puppet.sh` waits on `/var/lib/puppet/state/agent_catalog_run.lock`
  (templates/hashman/plugins/1/hashman-puppet.sh.erb:3). That is the node installer's vardir, not the master's default
  (/opt/puppetlabs/puppet/cache). On the master the wait would never wait. Unverified: whether the plugin runs on the
  master.
- Nothing covers the rename for an existing master: consumer conversion of node files, Hiera keys and Hashman's
  generated declarations (rename rows 6-8; convert_consumers.py).

**Could be improved:** the page mixes three jobs: installing a server, a Hiera reference and bootstrapping Hashman.
Section 2 splits them.

### Node Configuration (96 lines)
**Wrong / no longer applies:**
- **L2:** "Ubuntu 22.04, Ubuntu 24.04, RHEL8 and RHEL9". Now 24.04, 26.04 and RHEL 9. 22.04 has no pass (row 15) and
  RHEL 8 has no lab node.
- **L28-29:** the installer URL is the old repository's `main`. infra_populi's own util/install-puppet-node.sh
  installs **Puppet 5**:
  - `puppet5-release-bionic` (:200), `apt-get install -t bionic puppet-agent` (:225);
  - an older text than the baseline's (cf477c6 pins puppet-agent 5.5.22; F5).
  - No installer in either repository installs an OpenVox 8 agent.
- **L39 and L90:** `puppet cert sign|clean` were removed in Puppet 6. Now `puppetserver ca sign|clean --certname <name>`.
- **L56-58:** "Import the puppet_infrastructure repository into modules". The module is now `infra_populi`.
- **L77:** the desktop example uses `action =>`, and `$::printserver`, a top-scope variable that must now be defined
  (strict_variables).
- **L83:** the `pp_auth.sh` path uses the old localdir.
- **L96:** `rm -rf /var/lib/puppet` matches the installer's vardir (:240-242). A default OpenVox agent keeps its state
  in /opt/puppetlabs/puppet/cache and /etc/puppetlabs/puppet/ssl.

**Missing:**
- **The desktop installer:** util/install-puppet-node-desktop.sh exists at the baseline but not in infra_populi (F5).
  The page does not mention it.
- **What the installer does besides the agent:**
  - disables cloud-init (:129);
  - pins the MTU in dhclient.conf, which netplan-only 24.04/26.04 lacks, so the step is skipped there (:135);
  - creates swap in containers (:97);
  - patches sudo's secure_path (:165), which cutover row 19 and local change #31 depend on.
- **The agent settings it writes:** `node_name=cert`, `vardir=/var/lib/puppet`, `ssldir=/var/lib/puppet/ssl`
  (:238-242), and their consequence for rsyslog (F1).
- **First runs on a fresh 26.04 node:** apt's lock during the first runs (row 16); nginx settles on the second run (item 5).
- **Domain joins:** a hostname of 15 characters or fewer (row 20).

**Standard:** the page is already the model HQ names: one node statement, one `curl | bash`, one signature, one
check run. It needs an OpenVox 8 installer behind it.

### Rsyslog Centralized Logging (198 lines; edited upstream until 2026-09-09)
**Wrong:**
- **L175, "For Puppet masters acting as rsyslog clients, the SSL directory usually differs":** since local change #23,
  any AIO agent without `ssldir_override` copies from /etc/puppetlabs/puppet/ssl (rsyslog_base.pp:36-42). That is
  right for the master and for default agents, and wrong for nodes installed with the wiki's installer (F1). The page's
  guidance and cutover row 10 both contradict #23 now.
- **L181:** a real-looking production log host name in an example. Use a placeholder.

**Missing:**
- `rsyslog_server`'s `max_sessions` (2000) and `notify_on_connection_close`.
- `rsyslog_client`'s `forward_auth_log`, which forwards /var/log/auth.log on its own ruleset.
  - #22 removed its `deleteStateOnFileMove`.
  - 35 production statements run on the default, false: they do not forward auth.log (escalations/param-sweep-2026-12-03.md).
- The failover path under check_names and the auth.log ruleset's failover are untested (accepted 2026-12-03), with a
  Phase 5 lead: the legacy PermittedPeer.
- `rsyslog_base` restarts on a change of any of the three TLS files (#1).
- The firewall rule examples use `action =>`.

**Could be improved:** the operational notes at L189-198 repeat the body. The page is otherwise the best on the wiki:
parameters, defaults and behaviour, all matching the code (verified parameter by parameter).

### The other 22 pages, condensed (from the three checks; each claim carries its file:line there)
- **Hashman web configuration:**
  - Wrong:
    - L5 is a broken link.
    - L91 is a pre-AIO path (`/etc/puppet/code`).
    - The relay credentials are keyed by certname, not hostname (postfix_smtp_node.pp:20-21).
    - Uncommenting hashman_web alone fails: it requires `Class['infra_populi::hashman_base']` (hashman_web.pp:73).
  - Missing:
    - the required keys `postfix_smtp_node::relayhost|relayport|myorigin` and `hashman::address|bindir|logdir|customname|company|dbdir|mailfrom`;
    - the optional ones (logos, cutover row 5; timeouts);
    - `letsencrypt_certificate` and its file names;
    - ports 80/443;
    - a local MTA (mail goes to 127.0.0.1);
    - #2 (the backend on 127.0.0.1:8080 only), #36, #40, #41.
  - Improve:
    - `-extensions v3_ca` on a CSR contradicts `CA:FALSE`;
    - `-des3` → `-aes256`;
    - a missing closing fence (L117-118).
- **Basic secure configuration:**
  - Wrong: `action =>` (L76).
  - Missing:
    - the required Hiera (`firewall::whitelist`, the five `filesystem::*` dirs, `filesystem::restricted_*`);
    - the SSH rate limits (8 concurrent and 15/min per IP, 20/min overall; firewall_secure.pp:149-173);
    - sshd AllowGroups (ssh_secure.pp:109);
    - the 4 h idle cut on OpenSSH 9.2+ (#8);
    - #6 (restricted commands follow symlinks);
    - what node_base brings (sysmon_base, dns_client, ntp/ntpsec #30, IPv6 drop, unattended-upgrades removed; on
      RedHat firewalld masked, chrony, filesystem_yum).
- **Internal Caching Nameserver:**
  - Wrong: L13-24 say `lan_iface` opens the nameserver to the LAN. It adds one UDP accept only. named listens on
    127.0.0.1 and allows localhost only unless `allowed_networks` is set (caching_nameserver.pp:7;
    named.conf.options.erb:3, 9-10).
  - Missing:
    - `allowed_networks` and `port`;
    - TCP/53 is not opened;
    - IPv4-only named without global IPv6 (#9);
    - no forwarders;
    - on RHEL the whole named.conf is replaced.
- **NGINX Frontend / Static / same SSL / SSL for NGINX:**
  - **Wrong claims:**
    - "nginx_frontend and nginx_static cannot be combined because the default config can be removed only once" was
      wrong already at cf477c6. All four only `include` nginx_default_removal. The real clash is two `default_server`
      servers on port 80.
    - "the define does not create the default server" while the example sets `server_default_create => true`.
    - "with redirect_default false, IP requests go to the first site"; with a default server they get 404.
    - "the frontend uses the same SSL parameters": it has `enable_ssl`/`frontend_sslprefix`, and different
      manage_ssl defaults.
    - "this module does not request or renew certificates": letsencrypt_base/_certificate do.
    - `"/var/www/html/${domain}/..."` relied on the legacy `domain` fact. On Puppet 8 it is a compile error.
  - **Missing:**
    - `enable_ssl` requires `Infra_populi::Ssl_nginx_domain[<prefix>]` (nginx_frontend.pp:177), so `manage_ssl => false`
      with files placed by hand fails to compile;
    - two `manage_ssl` resources on one prefix give a duplicate declaration;
    - the TLS defaults (frontend TLS 1.3 only; static TLS 1.2 only);
    - the parameters `letsencrypt_certificate`, `servers_create`, `security_headers`, the timeouts and the resolver;
    - `www_root` is never created;
    - `server_monitoring_create`'s needs;
    - nginx_base's parameters and its warning;
    - cutover rows 2 and 5, and rename row 3.
- **MySQL Server configuration:**
  - The page documents the cf477c6 `mysql_server` API, which is now `mariadb_server` (mariadb_server.pp:29-38).
    Today's `mysql_server` is Oracle MySQL from 874f854: `root_pw, ssl_chain, ssl_key, ssl_cert, base_dir` required,
    `version` optional (#44). Every example fails to compile as written.
  - L10-13 call rw/ro user and hash "Required"; they default to undef.
  - **L117 moves `datadir`**: F3.
  - Missing:
    - mysql_db (MySQL only, class_rulings.txt:14);
    - mariadb_server's Hiera keys `db::organization|cname|email`;
    - #46 and cutover row 22;
    - server-key.pem deployed 0644;
    - mysql_server's own setup (SSL from `extra_files/ssl/`, `zz-infra-populi.cnf` with require_secure_transport,
      AppArmor, no users);
    - cutover row 21 and rename row 4.
  - **Split into a MariaDB page and a MySQL page.**
- **Let's Encrypt certificates:**
  - Wrong:
    - L10's module version: 9.2.0 → 13.4.0 via the Puppetfile.
    - The same `provider` value is passed to both classes, but letsencrypt_certificate accepts only `digitalocean|hetzner`
      (letsencrypt_certificate.pp:8). `hetzner-cloud`, valid for letsencrypt_base, fails to compile on the define.
    - The renewal is not "every 5 days" but 04:00 on days 5/10/15/20/25, with deployment at 05:00.
    - `sudo certbot` does not exist since #28: certbot lives in `<localdir>/certbot/bin/certbot`.
    - L125's manual deploy contradicts the deploy cron.
  - Missing:
    - letsencrypt_base must run on the Puppet server (it writes /etc/puppetlabs/puppet/extra_files/ssl);
    - `domains` are suffix matches;
    - the cron parameters;
    - how to retire a certificate;
    - issuance is proven only by a stand-in (cutover row 8; the 26.04 deferral).
- **OpenVPN Server:**
  - Wrong: `action =>` (L55).
  - Missing:
    - the rename's instance `openvpn-server@infra_populi`; the old one must be stopped first (rename row 2);
    - #7 (data-ciphers);
    - the compression finding and the client change (rows 3 and 6; the L76 client example still has `comp-lzo yes`);
    - #25 (`compression => 'none'`);
    - #10 (network_dhcp installs ifupdown);
    - the stand-in uplink (row 9);
    - binding to `networking.ip` only;
    - server.key at 0644;
    - `client_isolation => false` is not implemented in the firewall addon;
    - #39 for 26.04 client profiles.
- **Docker container behind NGINX:**
  - L1-40 (the docker-compat fork, 14 commands) are obsolete: upstream puppetlabs-docker 10.4.1 from the Puppetfile.
  - So the fork's fix is gone: a `latest` tag (the define's default) is pulled and the container restarted on every
    run. The examples should pin tags.
  - Two examples do not compile:
    - two containers on one `image` declare `docker::image` twice;
    - single-quoted `'star.${domain}'` is not interpolated, so the `require` fails.
  - L102 has a registry token inline; it belongs in Hiera.
  - Missing:
    - ports are bound to 127.0.0.1 only;
    - the unit is named `docker-<title>`;
    - `volumes`, `command` and `ensure` (image only);
    - `digest` is untested (an accepted gap).
- **Synchronization of local and remote directories:**
  - Wrong:
    - backup_rsnapshot and sync are defines, not classes;
    - L56 passes `bindir` to backup_rsnapshot, which has no such parameter (a compile error);
    - `hostlist` is one space-separated string of `host:port`;
    - `ssh-keygen` without `-t rsa` gives Ed25519, but user_base installs keys as `ssh-rsa` (user_base.pp:100), so login
      fails;
    - L229 is a site-specific path.
  - Missing:
    - #14, #15, #26;
    - `prefix => ''` side effects;
    - documentation item 1 (the rsnapshot restore path);
    - defaults (23:00);
    - `ssh::othergroups` keyed by certname;
    - rename row 6.
- **Desktop Configuration:**
  - Wrong:
    - `user_kde_lock_screen` is a define;
    - L183's claim that packages_base makes the firewall persist is not shown. The lab persisted rules only with
      `Class['firewall']` (7bc4be6), so the page should say `include firewall`;
    - stray fences;
    - a real account name as the example user.
  - Missing:
    - what node_base_desktop also does: removes unattended-upgrades, cloud-init and supervisor; nightly relevant updates
      at 02:00; enables the puppet service;
    - `log_target` is mandatory;
    - `firewall::whitelist`;
    - a duplicate declaration when a `screenlock_users` entry is also a user_desktop user;
    - the KDE lock applies only while the user has a session (#37, logind on 26.04);
    - GNOME's dconf profile is overwritten;
    - cutover row 16 (laptops);
    - node_base_domain_desktop and mount_shares_desktop;
    - **F4**.
- **User management with hashman / with encrypted homes:**
  - Wrong:
    - `user_sudoer_desktop` does not exist (it is `user_desktop_sudoer`);
    - `mco shell run`;
    - `rm -f` on a directory;
    - real-looking account and domain in examples;
    - old wiki links.
  - Missing:
    - `useradd` creates the user locked and expired;
    - `inform|reset|testemail` need hashman_web;
    - SSH login for non-sudo users needs the `ssh_in` group;
    - keys must be RSA;
    - 12 undocumented commands;
    - `hashman::bindir` must be `<localdir>/hashman` (pp_auth.sh.erb:4);
    - #36, #41;
    - the compile logs each encrypted user's signatures and wrapped passphrase on the master (`notice`, user_base.pp:111);
    - ecryptfs on 26.04: no fresh install support, universe only.
- **Launching agent runs via SSH:**
  - The certname list keeps header words and compares short names with FQDNs.
  - Missing:
    - firewall_secure's SSH limits and `acl`, so the master's address belongs in `acl`;
    - the SSH port;
    - exit code 2 means changes.
  - Use `StrictHostKeyChecking accept-new`. Ship the script in util/.
- **Security Updates:**
  - Wrong:
    - the surface lists name `libssl1.1`/`flashplugin-installer`, not 24.04's `libssl3t64` (filesystem_apt.pp:35-52).
      On 24.04 the surface update never touches the TLS library; 26.04's name is unverified.
    - the threshold is Hiera `filesystem_apt::prio_threshold`;
    - node_base adds the class on non-RedHat nodes only.
  - Missing:
    - the cron time keys;
    - method 0 calls a script that is not deployed (filesystem_apt.pp:116-117, 174);
    - the other scripts;
    - RHEL's filesystem_yum (#27);
    - #24, #29;
    - documentation item 4.
- **Regenerate the Puppet CA:**
  - Every command is gone on OpenVox 8:
    - `puppet certregen` ("Unknown subcommand", escalations/sysmon_puppet_cert_status.behaviour.md);
    - `certregen::client`;
    - `puppet cert`;
    - the CA path /etc/puppetlabs/puppet/ssl/ca: the CA is in /etc/puppetlabs/puppetserver/ca.
  - Missing:
    - sysmon_puppet_cert_status (#19) monitors node certificates only, not the CA certificate itself (it globs
      `signed/*.pem`, check_puppet_cert_health.py:11, 26);
    - the Puppet 8 renewal mechanics (unverified here: `puppetserver ca` and puppetlabs-ca_extend are the leads; they
      need a lab test).
- **Tested Puppet Classes:**
  - It lists the retired nginx_proxy_smtp_auth_ppa.
  - Its columns are 22.04/24.04.
  - Its mysql_server row means today's mariadb_server.
  - It misses five classes: firewall_ipv6_drop_policy_desktop, gnome_lock_screen, rsyslog_apparmor_exception,
    mariadb_server, mysql_db.
  - Its counts (59/87) are old.
  - Replace it with a table generated from approval_report.md: one row per class, with the 24.04/RHEL 9 and 26.04
    states.
- **MCO command execution:** retire. Point to the SSH page.
- **Demo environment with LXD:**
  - `ubuntu:22.04` images;
  - nothing installs OpenVox;
  - containers vs VMs: the lab verified on VMs, and iptables/sysctl/AppArmor/network classes are unverified in
    unprivileged containers;
  - a missing NetworkManager restart.
  - HQ's choice: rewrite on `lxc launch --vm` with 26.04, or retire.

### Missing from every page: what the migration added
- **A page "Moving from puppet_infrastructure to infra_populi" (new):**
  - the rename's nine node-visible names with what to do for each (documentation list, rename table);
  - convert_consumers.py for node files, Hiera keys and Hashman's declarations;
  - the one-time cutover rows (section 3);
  - the retired class (item 2);
  - `action` → `jump` in node files: 25 of the 39 production node files use `action =>`. Whether firewall 8.3.0 still
    accepts it is unverified; the plan of section 4 answers it.
  - **F2's mariadb_server move.**
- **A page "Ubuntu 26.04" (new):**
  - 26.04 is verified (2026-12-14);
  - its 17 local changes, one line each;
  - the behaviours an operator meets: ntpsec, no utmp (row 17), rust coreutils (`/usr/bin/test`, hazards.md), MySQL
    8.4 (row 21), the MariaDB datadir (row 22), apt's lock (row 16), nginx's second run (item 5), 15-character
    hostnames (row 20).
- **Known findings and limits, on the class pages:**
  - firewall_secure_extra and openvpn_server (findings accepted as known);
  - packages_base on RedHat (item 4);
  - the stand-ins (letsencrypt, VPN, Zentyal, the monitoring server);
  - the accepted gaps that matter to an operator.
- **A Hiera reference page (new):** the 42 keys the code looks up (and their 18 per-node or per-system forms), the class that reads each one, required or with
  its default. Generated from the manifests, so it cannot drift.

### What could be improved across the wiki
- **One page per class family, with the same layout:** purpose, declaration, parameters with defaults, Hiera keys,
  what it does on the node, limits, releases. The class headers and the check sets' `purpose` and `outcomes` already
  hold most of it.
- **Generate what can be generated:**
  - the class table (approval_report.md);
  - the Hiera keys (the lookups);
  - the parameter lists (the class signatures).
- **Examples:** every code example compiles. The repository's node-examples/ should be the source, and the pages
  should link to them (once F5 is fixed).
- **Placeholders only:** no real-looking account, host or company name. Four pages have one.

## 2. Procedures against the node-installation standard
The standard: a short page, and a script that does almost everything and asks for little (util/install-puppet-node.sh:
four arguments, four manual steps on the page).

| procedure | page | manual steps now (counted from the page) | proposal |
|---|---|---|---|
| Puppet master installation | Puppet Master Configuration | about 30 actions: 22 commands, 20 module installs as one script block, 4 file edits, 70 lines of Hiera to hand-edit, 4 pp_auth calls, 2 agent runs | **script, below** |
| rsyslog central logging | Rsyslog Centralized Logging | per server: a mount, an AppArmor exception, a firewall rule, the declaration; per client: the declaration (+ ssldir_override); no check of the result | **below** |
| Node installation | Node Configuration | 4: the standard; its script needs OpenVox 8 (F5) | migrate the script (server and desktop) |
| CA renewal / revival | Regenerate the Puppet CA | healthcheck 2; refresh 7 (one an edit per environment); revival 4 on the master + about 9 per node | `util/puppet-ca.sh status\|renew\|revive\|node-renew`: asks for the new lifetime, confirms the CA's serial and expiry, and the SSH user and node selection; dry-run by default; backs up the CA dir first. Needs a lab test of OpenVox 8's mechanics first. |
| Hashman web certificate | Hashman web configuration | about 16 (12 openssl/shell, 2 Hiera, 1 manifest, 1 run) | `util/hashman-web-cert.sh`: asks for the domain, the subject and the validity; writes the files where ssl_base reads them; prints the Hiera lines |
| Hashman user onboarding (and encrypted homes) | User management pages | 1-3 CLI calls per operation; onboarding about 4; encrypted homes 7 steps across master and node | a wrapper `pp_auth.sh onboard USER EMAIL NAME COMPANY PUBKEY` (useradd, setpubkey, unlock, inform); the ecryptfs steps as one node-side and one master-side command |
| OpenVPN server PKI | OpenVPN Server | 9 commands, 4 copies, 1 chown | `util/openvpn-server-pki.sh`: asks for the CA/server subject and validity; writes into extra_files |
| Let's Encrypt operations | Let's Encrypt certificates | about 7 | `cert-status`, `cert-renew` (the right certbot, venv or system), `cert-retire NAME` (delete, clean live/ and extra_files/ssl, remind to remove the declaration) |
| Docker module install | Docker page | 14 | none: one Puppetfile line (already done by the module pins) |
| Agent runs over SSH | Launching agent runs | already a script, about 3 setup steps | ship it in util/ (`NODE` or `--all`) |
| Backups user and key exchange | Synchronization page | 7 + 3 | `util/backup-user.sh`: keygen (RSA), the Hashman calls, `ssh-copy-id`; asks for user, email, company and the remote certnames |
| Security updates on a machine | Security Updates | 3-4 per machine | a fleet loop over SSH (host list, threshold, dry-run/apply), reusing the SSH page's transport |
| LXD demo | Demo environment | about 6 | one script, if the page is kept |

### Puppet master installation: the proposal
**The script, `util/install-puppet-master.sh` (asks, then runs without stopping):**
1. **Checks first:**
   - Ubuntu 26.04 (or 24.04) server;
   - the RAM, which sets `JAVA_ARGS` itself (the page's L62-65 step);
   - `localhost` on the 127.0.0.1 line (Step 0).
2. **Installs:**
   - hostname and /etc/hosts;
   - OpenVox 8's release package, `openvox-server` and the agent;
   - the agent's puppet.conf: certname, server, dns_alt_names;
   - sudo's secure_path, as the node installer does (or not: HQ's call with F1, since the lab baseline drops it);
   - r10k.
3. **Deploys:**
   - infra_populi at a tag (default: the newest release tag);
   - **the module's Puppetfile**: the repository gains one at its root, from the lab Puppetfile that the module is
     verified with. Production has no Puppetfile today (DESIGN_DECISIONS 2026-09-30).
   - It runs `r10k puppetfile install` and refuses to continue on any `invalid` in `puppet module list`.
4. **Lays out:**
   - the `deployment` user, the ownership and the symlinks;
   - `safe.directory`;
   - the nodes directory, or a clone of a given repository;
   - an empty `passwd_common` class file, only if none exists (never overwritten);
   - the fileserver mount `[extra_files]` and its directories (the lab's master_fixtures.sh does the same);
   - `/etc/puppetlabs/code/environments/production/data/common.yaml` from a template in the repository, every key
     there with a comment naming the class that reads it.
5. **Starts:** puppetserver, then the first agent run with the generated master node statement, then a check that
   puppetserver answers on 8140.
6. **Bootstraps Hashman's first admin:** the four pp_auth calls as one, with the given public key.

**It asks the operator for:**
- the master's FQDN and the operations domain;
- the nodes repository URL (optional);
- NTP servers and the firewall whitelist addresses;
- the Hashman fields (company, sender, team addresses, website, sslprefix);
- the first admin's user name, e-mail, full name and SSH public key;
- optionally the mail relay (host, port, origin, user). The password is read without echo, never as an argument, and
  written into common.yaml at mode 0640 puppet:puppet, as the master's node statement enforces.

**The page shrinks to:**
- prerequisites (a 26.04 server, a DNS name, RAM);
- one command line;
- the answers it asks for;
- the two follow-ups (Hashman web once a certificate exists; the relay once credentials exist: re-run with `--relay`);
- links to the Hiera reference and to "Moving from puppet_infrastructure" for an existing master.

### Rsyslog: the proposal
The page is declarations, not commands. The manual parts are:
- the firewall rule on the server;
- the AppArmor exception and the mount when `log_root` is not under /var/log;
- the same port on server and clients;
- `ssldir_override`;
- no way to check that it works.

What can be taken over:
- **A check script, `util/rsyslog-check.sh`** (no class change):
  - **On a client:** it sends a tagged line with `logger`, shows the forwarding action's state and the established
    TLS session to the target:port, and prints the line to look for on the server.
  - **On the server:** it finds that tagged line under `<log_root>/<host>/` and checks the listener and the TLS
    identity files.
  - It asks for nothing beyond the tag. It reads the rest from the rendered configuration.
  - The behaviour suite's rsyslog probes do exactly this today and can be its source.
- **Class options, each a behaviour change for HQ to rule on** (two reasonable designs each, so not under policy B):
  - the server opens its own port (a `manage_firewall` parameter, default off);
  - the server declares the AppArmor exception itself when `log_root` is outside /var/log.
  - With both, the server page becomes one declaration.
- **The ssldir guidance waits for F1.**

**The page shrinks to:** a server declaration, a client declaration, the parameter table (as now, completed), and one
line: "check it with util/rsyslog-check.sh".

## 3. Where each cutover-list row lands
The cutover list (rules/documentation_list.md, "Production cutover", 22 rows) mixes two kinds of row:
- **What an operator of the module must know at any time.** It goes on the class's page.
- **One-time steps of this project's move to the new master.** These go on one new page, "Moving from
  puppet_infrastructure to infra_populi", or stay in the repository.

| row | class: what | lands on | why there |
|---|---|---|---|
| 1 | openvpn_server / network_vpn: read service_provider and the running unit on one gateway | nowhere (the move's own checklist, in the repository) | a one-time read before the move |
| 2 | nginx_base: modules-enabled include, `.conf` suffix only | NGINX Frontend and NGINX Static server (both use nginx_base) | lasting behaviour of puppet-nginx 8.4.0 |
| 3 | nginx_base + nginx_frontend_mail: nginx-core / libnginx-mod packages for mail/stream | new page "Mail frontend (nginx_frontend_mail)"; no page covers the class | a declaration every mail frontend needs |
| 4 | nginx_frontend_mail: `stream_access_log => 'off'`; `nginx_version` for a one-run build | the same new page | lasting |
| 5 | SSL nginx servers: the second run adds `http2 off;` on a fresh 26.04 node | NGINX Frontend, NGINX Static server, the 26.04 page | lasting on 26.04 |
| 6 | VPN clients: drop comp-lzo/compress | OpenVPN Server | lasting (OpenVPN 2.6+) |
| 7 | puppet_backup: check the backup directory and the cron mail | the move page (one-time), plus a line on the master page that backup failures are now loud (#14, #15) | both |
| 8 | letsencrypt_certificate: prove issuance on staging | Let's Encrypt certificates (how to test against staging), plus the move page (before the new master renews) | both |
| 9 | the first VPN gateway is a recreated test gateway | the move page | one-time |
| 10 | rsyslog_base: ssldir_override | Rsyslog Centralized Logging, rewritten after HQ rules on F1 | the row is out of date since #23 |
| 11 | user_sysmon: test on the monitoring server | the move page | one-time; the lab had a stand-in |
| 12 | user_samba: test against the client's Zentyal server | the move page | one-time |
| 13 | the full suite on the cutover's versions | nowhere on the wiki (the move's checklist; spec/behaviour's README) | a project step |
| 14 | Hetzner's 26.04 image against the cloud image | nowhere on the wiki (the move's checklist) | one-time |
| 15 | no 22.04 pass; machines migrated to 26.04 | Home (supported releases) and the move page | the support statement is lasting |
| 16 | apt's lock during first runs on 26.04, laptops at plug-in | Node Configuration, Desktop Configuration, the 26.04 page | lasting on 26.04 |
| 17 | monitoring scripts that read who/w/last | nowhere in this wiki (the monitoring repository's documentation); a line on the 26.04 page | not this module's code |
| 18 | a 22.04/20.04 machine gets one `--noop` run first | the move page | one-time |
| 19 | sysmon_base: the PATH of the Puppet check | new page "Monitoring classes (sysmon_*)"; no page covers them | lasting (#31) |
| 20 | domain joins: hostnames of 15 characters or fewer | Desktop Configuration (node_base_domain_desktop), a new "Domain join (openvpn_domain)" section, the 26.04 page | lasting (Samba's limit) |
| 21 | mysql_server on 26.04: drop `version`, 8.0 → 8.4, the native password plugin | the new MySQL page, after F2 | lasting on 26.04; F2 shows that no production node runs today's mysql_server |
| 22 | mariadb_server keeps /var/lib/mysql on 26.04 | the new MariaDB page, the 26.04 page | lasting on 26.04 |

The same file's other tables:
- **Documentation items 1-5:**
  - 1 (the rsnapshot restore path) goes on the Synchronization page, or a new backups page;
  - 2 (the retired class) goes on the move page;
  - 3 goes on OpenVPN Server;
  - 4 goes on Security Updates;
  - 5 goes where row 5 goes.
- **The rename's node-visible names (rows 1-9):** all go on the move page. Row 5 (`/opt/infra-populi`) also goes on
  the master page's Hiera section.
- **Before promotion (2 rows):** nowhere on the wiki (the behaviour suite's own wording pass).

## 4. Plan for HQ: compile every production machine's catalog on the lab master, nothing applied
Plan only. Nothing is built or run.

### What it answers
For each production machine: does its catalog compile on OpenVox 8 against infra_populi and the module versions the
lab verified? If not, why not?

The behaviour suite proves each class on lab nodes. This proves each real composition: the node statement,
meaningful_puppet, the site's Hiera and the machine's facts. No catalog is applied, and no node is involved.

### What the existing data already shows
Read from puppet-nodes by the existing filter: names and counts only.
- **39 node files.** 37 name `puppet_infrastructure::` and need the consumer conversion.
- **25 declare `firewall` with `action =>`.** The module uses `jump`. convert_consumers.py does not translate it, and
  whether firewall 8.3.0 accepts `action` is unverified.
- **All 39 read top-scope variables (`$::name`):** 61 distinct names, none a legacy fact name.
  - 15 end in `_pwd_hash`, `_ssh_key` or `_cname`: Hashman's per-user variables.
  - 46 are site variables.
  - With OpenVox 8's default `strict_variables = true`, an undefined one fails the compile.
- **F2:** one statement declares mysql_server with the parameters `root_pw`, `rw_user`, `rw_hash` and
  `custom_mariadb_configs`. That API is now mariadb_server's.
- **No exported resources and no PuppetDB queries** in the node files, infra_populi or meaningful_puppet. The lab master
  needs no PuppetDB.

### How it would run
1. **A separate environment on the lab master,** `fleetcompile`, beside the harness's `production` (never touched).
   It holds:
   - infra_populi at a named tag;
   - the lab Puppetfile's modules;
   - meaningful_puppet and the modules it needs;
   - a copy of puppet-nodes taken by the existing filter: passwd/ is replaced by an empty stand-in `passwd_common`, as
     in the lab now, and deleted/ and tests/ are left out.
   - The copy is converted with convert_consumers.py. Its `check` must report no leftover old name.
2. **Facts:** one file per machine from the production master's facts cache (Salatiel's export, below). Each machine
   compiles under three fact sets:
   - **as exported:** its current OS, and a Puppet 5 agent's facts, legacy facts included;
   - **without legacy facts:** what an OpenVox 8 agent sends by default. It shows site code still reading
     `$::osfamily` and the like;
   - **as Ubuntu 26.04:** the os facts rewritten, as compile/facts.py already does for RHEL 9. It shows the arms each
     machine takes after its move to 26.04, e.g. mysql_server's `version` (row 21) and mariadb_server's
     initialisation (#46).
3. **Compile:** `puppet catalog compile <certname> --environment fleetcompile --facts_terminus yaml` on the lab master
   (compile/run.sh). The output passes through compile/filter.rb, extended to print only:
   - compiled or not;
   - the resource count;
   - the infra_populi classes;
   - on failure, the error's kind, class and file:line, with every quoted literal replaced by `<value>`.

   No parameter value and no catalog leaves the master. test_compile gains a redaction test.
4. **Results:** one table per fact set. Failures are grouped by cause, each with its count and the classes named in it:
   - an unknown class or type (a missing module, the retired class);
   - an undefined variable;
   - a type mismatch;
   - a `fail()` of the module;
   - a removed function or attribute (`action`).
5. **The lab rules hold:**
   - the master only, with no node started;
   - under the lab lock, never alongside a behaviour run;
   - the memory floor as for any start;
   - times as measured.
6. **At the end:** the environment and the facts are removed from the lab master, and the removal is checked and
   reported.

### What Salatiel must supply or run themselves
1. **Facts:** on the production master, a read-only export script, to be written like prod_os_counts.sh and read by
   Salatiel before running it.
   - It copies the facts cache of the machines that checked in within the last 30 days, dropping the SSH host keys and
     the other key and serial facts.
   - The files go to the lab master over Salatiel's own connection. The advisor sees no file and no hostname.
2. **Hiera:** the production Hiera data, or a decision to compile without it.
   - **With it:** Salatiel places it in the environment's data directory themselves.
     - Its keys are converted for the rename by convert_consumers.py with a new quiet mode that prints counts and file
       names only. Today the tool prints every changed line, which would show values.
     - If production uses hiera-eyaml, the decryption keys stay with Salatiel, and encrypted values compile as
       stand-ins.
   - **Without it:** every lookup without a default fails. The node statements, the facts and the module are then
     tested, and Hiera is not.
3. **Hashman's generated user files** (the `_pwd_hash`/`_ssh_key`/`_cname` variables, under hashman::dbdir on the
   production master) are user data. Recommended: not copied. A generated stand-in defines each referenced name with a
   placeholder; the names are taken from the node files by the existing filter. Salatiel decides.
4. **The production master's module list:** `puppet module list`, names and versions only. It identifies the modules
   meaningful_puppet and the node files use beyond infra_populi's. Each needs a version that runs on OpenVox 8, chosen
   under the module rules.
5. **Current clones** of puppet-nodes and meaningful_puppet in ~/work: Salatiel confirms or pulls them.
6. **Two decisions:**
   - May machine names appear in the results, or must they be labels with the map kept by Salatiel?
   - May the node files' own values stay on the lab master for the run's length (they are removed at its end)?

## 5. Code findings surfaced by the documentation check (for HQ; none is fixed)
- **F1: rsyslog's TLS source versus the documented node installer.**
  - Local change #23 (HQ 2026-11-24 resume ruling 2) makes rsyslog_base copy the node's CA, certificate and key from
    /etc/puppetlabs/puppet/ssl whenever the agent is AIO and no `ssldir_override` is set (rsyslog_base.pp:36-42).
  - Both installers the wiki documents write `ssldir=/var/lib/puppet/ssl` and `vardir=/var/lib/puppet` into the
    agent's puppet.conf. That is infra_populi's util/install-puppet-node.sh:238-242, and the baseline's server
    (:245-246) and desktop (:179-180) scripts.
  - So on a node installed by the documented procedure, the node's certificate is in /var/lib/puppet/ssl. After #23 the
    class copies from a directory that does not hold it. Before #23 (the baseline), the default was right for those
    nodes.
  - The lab node uses the default ssldir (spec/behaviour/checks/rsyslog_base.yml:30), so no run covered this.
  - 36 production statements set rsyslog_client's target; 1 sets ssldir_override.
  - Whether production nodes were installed with the script cannot be read here. The agent's `puppet config print
    ssldir` on one node answers it.
  - Cutover row 10 now contradicts #23 as well.
  - Not a fix proposal yet; more than one design (e.g. the agent's ssldir as a custom fact; the installer's settings
    changed for OpenVox; #23 reverted to the baseline's default).
- **F2: production's MySQL node and the two MySQL classes.**
  - The one production statement that declares `mysql_server` passes `root_pw`, `rw_user`, `rw_hash` and
    `custom_mariadb_configs`. This is the cf477c6 API, which upstream 874f854 renamed `mariadb_server` (HQ 2026-10-27
    ruling 4).
  - It passes none of today's mysql_server's required `ssl_chain`, `ssl_key`, `ssl_cert`, `base_dir`.
  - At the cutover that statement fails to compile unless it declares `infra_populi::mariadb_server`. Neither
    convert_consumers.py nor the cutover list says so.
  - Cutover row 21 (an 8.0 → 8.4 upgrade) describes a node production does not have. Its declaration counts 0 for
    `version`, `ssl_*` and `base_dir`.
  - Suggested: a cutover row and a conversion rule, `mysql_server` → `mariadb_server` where the old API is used.
  - The node's MariaDB data and its move to 26.04 then fall under row 22.
- **F3: #46 and a custom MariaDB datadir.**
  - #46's exec initialises /var/lib/mysql and is ordered `before => Mysql_datadir['/var/lib/mysql']`
    (mariadb_server.pp:185-188).
  - A node that moves `datadir` through `custom_mysqld_configs` (the MySQL page's own example, L117) has no such
    resource, and its init targets the wrong directory. By reading, a compile failure on Debian. Not compiled here.
  - Production does not set `custom_mysqld_configs` (0; an accepted gap). A documented limit, or a one-line fix (the
    datadir from the merged options) under policy B with a check: HQ's choice.
- **F4: node_base_desktop's `ssh_port`.**
  - It goes to ssh_secure (node_base_desktop.pp:49) but not to firewall_secure (:57-60), whose SSH rules stay on 22
    (firewall_secure.pp:11, 85-98).
  - Any other port locks SSH out behind the INPUT drop policy. node_base passes it to both (node_base.pp:62, 104).
  - The defect is the same at cf477c6. No production statement sets it on node_base_desktop (0).
  - A documented limit or a fix with a check: HQ's choice.
- **F5: util/ and node-examples/ were never migrated** (the class loop covers manifests, templates and files).
  - util/install-puppet-node.sh is the pre-migration import, older than the baseline's. It installs Puppet 5, and
    util/install-puppet-node-desktop.sh is missing.
  - node-examples/ were renamed but not migrated:
    - puppet.pp:6 includes `infra_populi::mcollective_master` (no such class);
    - every example uses `action =>`;
    - db/mysql/*.pp use the old mysql_server API (F2).
  - Orphans nothing renders: files/mcollective/, templates/mcollective/, templates/hashman/plugins/1/hashman-mco.sh.erb.
  - metadata.json's `source`, `project_page` and `issues_url` point at ghomem/puppet_infrastructure.
  - The installers are the scripts every procedure page depends on. Migrating them (OpenVox 8, the desktop variant, a
    decision on F1's ssldir) belongs before the node page is written.

## 6. What HQ is asked
1. **Rulings on F1-F5:**
   - F1 and F2 before the cutover;
   - F3 and F4: a limit or a fix;
   - F5: whether util/ and node-examples/ join the migration as their own step.
2. **The wiki's shape:** the page verdicts of section 1, the new pages, and generated pages (the class table, the Hiera
   reference) instead of hand-kept ones.
3. **The scripts of section 2:** which to write, and in which order. Suggested order:
   1. the node installers (F5);
   2. the master installer;
   3. the rsyslog check;
   4. the CA script, after a lab test of OpenVox 8's CA mechanics.
4. **The two rsyslog class options** (manage the firewall port; declare the AppArmor exception).
5. **The compile plan of section 4:** go or not, and the decisions in its last list.
6. **MCO and the LXD demo:** retire, or rewrite.
