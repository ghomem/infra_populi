# The 26.04 pass after its first ten (HQ 2026-12-09 (2) ruling 6): escalations, in the order they came — for HQ

The pass continues through these; each is escalated here in full and listed in the end report.

## 1. filesystem_apt, the pre-24.04 arm (waits on HQ 2026-12-09 (2) ruling 3)
- **The item:** manifests/filesystem_apt.pp:127-130, the `else` arm of local change #29: libopenscap8 for Ubuntu releases
  before 24.04, kept for re-pointed production nodes that may still be on 22.04 (HQ 2026-12-02 (2) ruling 5).
- **The state:**
  - On 26.04 it is "not run on this platform", and the 26.04 review passed (20261210T025033Z).
  - On the default platform no lab kind runs it: os_branches lists rhel9, from RedHat facts, but no lab kind is Ubuntu
    before 24.04, and node_base declares filesystem_apt only on Debian. So the default-platform review FAILs on it
    (20261210T010920Z). Its other item (the desktop run's server_mode) is corrected (round 1).
- **What it needs:** the open row naming the arm, lifted by a planned 22.04 kind. That entry is what ruling 3 decides
  from the production counts (prod_os_counts.sh, prepared for Salatiel).
  - The rhel9 listing would also go away with a platform-scope record for filesystem_apt (Debian-only: it installs apt
    scripts; node_base declares it on Debian only). That is a ruling, as for the four classes of HQ 2026-12-04 ruling 4.
- **Recommended:**
  - Rule filesystem_apt Debian-only (rules/platform_scope.yml).
  - Add the 22.04 entry if the counts show 22.04 nodes.
  - Then one default-platform run and review of the set.
- **Ruled:** HQ 2026-12-12 ruling 5 added the planned ubuntu2204 kind and its open row (24.04 review PASS
  20261213T075008Z, 26.04 PASS 20261213T065547Z); HQ 2026-12-13 (3) ruling 1 recorded filesystem_apt as Debian-only
  in rules/platform_scope.yml. HQ 2026-12-13 (2): no 22.04 pass; the planned kind stays unbuilt.


## 2. The 24.04 node's sudoers names /opt/puppetlabs/bin; nothing records why
- **Found** in sysmon_base's 26.04 run (20261210T034658Z). The class's Puppet check (nagios-puppet.sh) ran `puppet`
  through PATH and found none: CRITICAL exit 127 in three checks.
- **Measured on 2026-12-10:**
  - Under sudo, PATH is the secure_path. On P8NODE_BASELINE_GREEN_v6 (classic sudo 1.9.15p5), /etc/sudoers names
    /opt/puppetlabs/bin. The file was last changed 2026-01-12, and the node also has /etc/sudoers.d/codex-puppet-node.
  - On p8lab-ubuntu2604 (sudo-rs 0.2.13, sudo-common's /etc/sudoers as shipped) it does not. Stock Ubuntu's secure_path
    names it in neither release.
  - No record (nodes.yml, DESIGN_DECISIONS, the escalations) says who edited the 24.04 node's sudoers or why. So every
    24.04 run of a script that finds the agent through sudo's PATH passed on a lab edit, not on Ubuntu as shipped.
- **Done:** sysmon_base's script now adds /opt/puppetlabs/bin itself (local change #31, policy B). That is the class's
  own fix, needed on any Ubuntu node with a stock sudoers.
- **For HQ:**
  - Should the lab edit be recorded in nodes.yml as a fact of the 24.04 baseline, or removed in a new baseline? Removing
    it would show which other 24.04 results depended on it.
  - Add a cutover check: on a production node, which PATH does the monitoring server's invocation of the Puppet check
    get (sudo's secure_path, or another)?
- **Recommended:**
  - Record it now.
  - Remove it in the next 24.04 baseline refresh, and re-run the sets that call the agent: sysmon_base, puppet_boot_run,
    puppet_commush, puppet_backup.
- **Ruled (HQ 2026-12-13 (3) ruling 2):** recorded in nodes.yml with the static resolv.conf; cutover row 19 (the PATH
  the monitoring server's call gets). The leads, measured 2026-12-13: the sudoers file is not saz-sudo's template but
  the sudo package's own with one hand edit (dated 2026-01-12); the resolv.conf is saz-resolv_conf's template, written
  by dns_client's harness runs on 2026-02-17. The list of other differences from a stock 24.04 cloud image goes to HQ;
  no re-runs before HQ decides from it.

## 3. Red Hat's services unreachable from the uplink (2026-12-10 from 04:37Z): the default platform's rhel runs wait
- `revert_node.sh --node rhel9` failed twice: "Could not clear the content overrides". On the node, subscription-manager
  logs 503 from subscription.rhsm.redhat.com, and `curl -4` to it and to cdn.redhat.com times out (000).
- From the laptop the same two hosts answer 000, and once with "self-signed certificate in certificate chain".
  www.google.com and forge.puppet.com answer 200. So it is this uplink's path to Red Hat, not the lab.
- **Effect:** every 24.04/RHEL 9 run with a rhel variant ends ENVIRONMENT_FAILED (sysmon_base's after-run
  20261210T043702Z, whose base run is not judged for that reason). The 26.04 pass does not use rhel9 and continues.
  - The default-platform re-runs owed by sets corrected in the pass are listed in the end report and run when Red Hat
    is reachable: sysmon_base, then each later one.

## 4. openvpn_domain on 26.04: the lab node's hostname is too long for a NetBIOS name
- **Found** in openvpn_domain's 26.04 after-run for local change #32 (20261210T075011Z, APPLY_FAILED) and its harness run
  on p8lab-ubuntu2604 with the dc up. The join script's `net join` refused the node:
  - "Our netbios name can be at most 15 chars long, "P8LAB-UBUNTU2604" is 16 chars long"
  - "Failed to join domain: The format of the specified computer name is invalid"
- The 24.04 node is `puppet8node` (11 characters), and its runs join (24.04 after-run 20261210T075514Z, ALL_PASS).
- **Not 26.04:** Samba 4.23.6 enforces the same limit as 24.04's. The class takes the NetBIOS name from the hostname and
  has no parameter for it. A production host with a name over 15 characters fails the same way on any release.
- **Lab hostnames over 15 characters:** puppetserver (18), ubuntu2604 (16), kubuntu2604 (17), puppetserver2604 (22).
  - Sets that join a domain on the 26.04 kinds meet it: openvpn_domain, and node_base_domain_desktop if it joins.
  - Local change #32's own effect does apply on 26.04: Package[ntpsec-ntpdate] created, /usr/sbin/ntpdate present.
- **Options:**
  1. A 26.04 server kind with a hostname of 15 characters or fewer: a new lab node, or a renamed one. That changes a
     node's identity, so it is Salatiel's decision.
  2. A lab-only Samba setting `netbios name = <15 chars>` written into smb.conf by the test. That stands in for the class
     and is not recommended.
  3. Record openvpn_domain's 26.04 state as blocked by the lab hostname, and add a cutover row: production hosts that
     join a domain need names of 15 characters or fewer.
- **Recommended:**
  - 3 now: the cutover row is true on any release.
  - 1 when the lab next builds a 26.04 node.
- **Ruled (HQ 2026-12-13 (3) ruling 3):** option 1 now (Salatiel's standing rule: no class stays blocked for lack of a
  lab node), a 26.04 server node with a hostname of 15 characters or fewer, and option 3's cutover row (row 20).
- **Built (2026-12-14):**
  - **The tools:** a platform may map a kind for one class only (3634b8e4).
  - **Kind `ubuntu2604s`, VM p8lab-u2604s, 192.168.56.35:** a clone of p8lab-ubuntu2604 at
    P8LAB_UBUNTU2604_BASELINE_v2. A clone, not a rename, so p8lab-ubuntu2604's 26.04 evidence stays valid. The source
    was unchanged and powered off throughout.
  - **Reaching the clone:**
    - The cloud image's netplan matches each NIC by MAC, and VirtualBox gave the clone new MACs, so it booted with no
      host-only address.
    - It was given the source's MACs for one boot and verified at the source's address (first_contact.py --static: the
      source's pinned key and the clone's NIC2).
    - Over that session it was re-identified (drafts/reidentify.sh): new host keys, pinned under the alias and matched
      by a keyscan at .35; hostname p8lab-u2604s (12 characters); machine-id; certname; the agent ssldir removed;
      netplan pointed at its own MACs and .35.
    - Then its own MACs were set back.
  - **Certificate:** signed after the request's fingerprint matched on both machines (6834564c...0bf5).
  - **The rest:** the node file installed (master_node_file.sh), an agent run rc 0, and the services as in the source
    baseline. Baseline P8LAB_U2604S_BASELINE_v1; one revert verified it.
  - **The map:** platforms.ubuntu2604.classes.openvpn_domain maps `ubuntu` to it.

## 5. mysql_server on 26.04 needs a per-platform parameter value; mysql_db is blocked by it
- **Found** in mysql_server's 26.04 run (20261210T093326Z, APPLY_FAILED). In the harness run on p8lab-ubuntu2604, apt
  refused `mysql-server-8.0`: "Package 'mysql-server-8.0' has no installation candidate".
- **The class works as designed.** `$version` is a required parameter, and the server package is
  `mysql-server-${version}` (manifests/mysql_server.pp:50). On 26.04 the archive has mysql-server 8.4.13 and no 8.0, so a
  26.04 node passes `version => '8.4'`. The lab's params fixture for the set says 8.0, and so do three of its checks'
  expectations (the package name and the running version).
- **Missing: a lab capability.** The runner has one params fixture per set and varies a run by node kind and fixture
  only. So the same set cannot run with 8.0 on 24.04 and 8.4 on 26.04.
- **mysql_db** declares mysql_server in its catalog (spec/behaviour/checks/mysql_db.yml:177). It is listed as blocked by
  this item (HQ 2026-12-09 (2) ruling 6) and not run on 26.04.
- **Options:**
  1. A per-platform params overlay in the runner (`<class>.<platform>.yaml` beside the fixture, overriding named keys).
     The checks then take the expected version from the fixture, not their text. A tool change with tests.
  2. A 26.04-only variant: variants are per set, not per platform, so on 24.04 it would fail. Not workable as is.
  3. Record mysql_server and mysql_db as not run on 26.04, with an open row, until production moves a MySQL node to
     26.04.
- **Recommended:** 1. It also serves any class whose parameters name a release-specific package; mysql_server is the
  first found.
- **Ruled (HQ 2026-12-13 (3) ruling 4):** option 1, the per-platform params overlay, with tests, keyed so the public
  suite can use it; cutover row 21 (version 8.4 on 26.04, an 8.0 to 8.4 upgrade of the data).
- **Back to HQ (2026-12-14): my statement "a 26.04 node passes `version => '8.4'`" was wrong. It was not measured, and
  no value of `$version` installs MySQL on 26.04.** The overlay is built and tested (024ff67b, ef89530c); its first
  runs showed this.
  - mysql_server's and mysql_db's 26.04 author runs with the overlay (20261213T234645Z, 20261213T235917Z) are
    APPLY_FAILED: `apt-get ... install mysql-server-8.4` returned 100. Their 24.04 runs with the same sets
    (20261213T235223Z, 20261214T000524Z) are ALL_PASS.
  - Measured with apt-cache on reverted nodes (2026-12-14):
    - **26.04 (p8lab-ubuntu2604):** no package is named `mysql-server-<version>` ("Unable to locate package
      mysql-server-8.4"). `mysql-server` is the server itself (8.4.13.1-0ubuntu0.26.04.1; Replaces mysql-server-8.0
      << 8.4), with `mysql-server-core`.
    - **24.04 (puppet8node):** `mysql-server` is a metapackage that depends on `mysql-server-8.0` (8.0.46-0ubuntu0.24.04.6),
      the package the class installs.
  - So the class, `package_name => "mysql-server-${version}"` (manifests/mysql_server.pp:50), cannot install on 26.04
    whatever a node passes. Making it install there changes the class, and there is more than one reasonable way:
    1. `$version` becomes optional (default undef). With no version, the package is `mysql-server`, the release's own
       server. A node that passes a version is unchanged, so 24.04 is unchanged. A 26.04 node's statement drops
       `version`. This is an interface change (additive).
    2. The package is `mysql-server` on every release. On 24.04 the metapackage brings in the same mysql-server-8.0,
       plus the metapackage. `$version` then no longer selects anything, which removes functionality while the
       parameter stays.
    3. The class picks the name by release: `mysql-server` on Ubuntu after 24.04, `mysql-server-${version}` before
       (the pattern of #39). `$version` stays required and is ignored on 26.04.
    4. Record mysql_server and mysql_db as not run on 26.04, with an open row, until production moves a MySQL node
       there (option 3 of the item).
  - **Recommended:** 1. It keeps 24.04 byte for byte and makes the 26.04 node statement say what it installs. Under
    1, 2 or 3 the sets' package check would take the package name from the effective parameters, and the overlay
    `releases/ubuntu-26.04/mysql_server.json` would change from `{"version": "8.4"}` to one that drops the key. That
    is a small extension of the overlay, with a test.
  - Until HQ rules, the overlay stays as committed, cutover row 21 is marked under correction, and the class and the
    sets are unchanged.
- **Ruled (HQ 2026-12-14 ruling 3):** option 1. `$version` becomes optional: without it the class installs the
  unversioned package, and with it the behaviour is as today. The ruling asks for:
  - each other use of `$version`, if any (there is none);
  - a before-and-after on 26.04, with 24.04 unchanged;
  - the header and the documentation list updated;
  - cutover row 21 corrected: a MySQL node moved to 26.04 drops `version`, and the move is an 8.0 to 8.4 upgrade of
    its data.

  Local change #44; the overlay's null (the class is declared without version on 26.04).
- **Back to HQ again (2026-12-14): with #44 the package installs on 26.04, and the next step fails. MySQL 8.4 does not
  load the `mysql_native_password` plugin, which puppetlabs-mysql 17.3.0 uses for root's password.**
  - **#44 (8336258a):**
    - **24.04 is unchanged:** the harness is GREEN, and mysql_server's and mysql_db's after-runs (20261214T061940Z,
      20261214T063547Z) are ALL_PASS.
    - **On 26.04,** both after-runs (20261214T061245Z, 20261214T062743Z) installed `Package[mysql-server]`, then were
      APPLY_FAILED: `ALTER USER 'root'@'localhost' IDENTIFIED WITH mysql_native_password AS '<hash>'` returned
      `ERROR 1524 (HY000) ... Plugin 'mysql_native_password' is not loaded`, and the rest of the catalog was skipped.
  - **The module:** mysql::server::root_password declares `mysql_user { 'root@localhost': password_hash =>
    Deferred('mysql::password', ...) }`, a native hash, with no plugin parameter. The mysql_user provider accepts
    `caching_sha2_password` hashes, and mysql::db takes a `plugin` parameter (default mysql_native_password).
  - **Measured on p8lab-ubuntu2604 (2026-12-14, a reverted node, by hand), mysql-server 8.4.13.1-0ubuntu0.26.04.1:**
    - By default `mysql_native_password` is DISABLED (information_schema.PLUGINS), and the module's statement fails
      as above.
    - With `[mysqld] mysql_native_password=ON` and a restart, the plugin is ACTIVE and the same statement succeeds.
      The error log then warns that "'mysql_native_password' is deprecated and will be removed in a future release.
      Please use caching_sha2_password instead".
  - **The cutover too:** a production MySQL 8.0 node moved to 26.04 keeps its accounts and their native hashes when
    its data is upgraded to 8.4. Without the plugin those accounts cannot log in, whatever Puppet does.
  - **Options:**
    1. On Ubuntu after 24.04, the class's managed server config (templates/mysql/server.cnf.epp, which the class
       writes) adds `mysql_native_password = ON`. Accounts keep the native method they had on 8.0, and the module
       works unchanged. It is MySQL's deprecated path (a warning per use). MySQL documents the option from 8.4; it is
       not measured on 8.0, hence the release condition. 24.04 unchanged.
    2. Move the accounts to caching_sha2_password on 26.04: the class declares root@localhost itself with that plugin
       (the module's root_password cannot), and mysql_db passes `plugin => 'caching_sha2_password'` to mysql::db. This
       touches mysql_db and changes the accounts' authentication method; clients must support it (TLS or RSA key
       exchange). The cutover's upgraded accounts would still need option 1 or a rehash.
    3. Record mysql_server and mysql_db as not run on 26.04 until production moves a MySQL node (an open row).
  - **Recommended:** 1. It keeps 8.0's behaviour on 8.4 and covers the cutover's upgraded accounts. Moving to
    caching_sha2_password would be a Phase 5 backlog row. Cutover row 21 would gain: the plugin must be on before an
    upgraded node's accounts can log in.
  - **Until HQ rules,** #44 stays (its after-check on 26.04 is the package, which installed), its row's after cell
    says what passed and what did not, and nothing else changes.
- **Ruled (HQ 2026-12-14 (2) ruling 1):** option 1.
  - The class turns mysql_native_password on for Ubuntu after 24.04 only (8.0 does not know the option). That keeps
    today's behaviour and the password hashes in node declarations valid, and lets accounts from an 8.0 node log in
    after the move.
  - A before-and-after on 26.04, with 24.04 unchanged and a removal marker.
  - Phase 5 backlog row 20; cutover row 21 gains the plugin.
  - Then mysql_db and the mysql reviews.
  - Local change #45.

## 6. mariadb_server on 26.04: MariaDB 11.8's AppArmor profile stops puppetlabs-mysql initialising the data directory
- **Found** in mariadb_server's 26.04 run (20261210T094156Z, APPLY_FAILED) and a harness run on p8lab-ubuntu2604
  (mariadb-server 1:11.8.6-5ubuntu0.1).
- **The failure:** puppetlabs-mysql 17.3.0's Mysql_datadir[/var/lib/mysql] runs `/usr/bin/mysql_install_db --basedir=/usr
  --datadir=/var/lib/mysql --user=mysql` as root, and it exits 1.
  - mariadbd: "Can't change dir to '/var/lib/mysql/' (Errcode: 13 "Permission denied")", although the directory is
    mysql:mysql 0700.
  - The kernel log shows `apparmor="DENIED" ... profile="mariadbd" ... capname="dac_override"` and `dac_read_search`.
    The new enforced mariadbd profile allows /var/lib/mysql/** but not root's capability to override file permissions,
    which the root-run install needs.
  - Without system tables the service then fails ("Can't open and lock privilege tables"), and every mysql_* provider
    with it.
- **Also new in 11.8.6-5:** Debian and Ubuntu now use /var/lib/mariadb by default (50-server.cnf says so). The module's
  my.cnf still sets /var/lib/mysql.
- **Options:**
  1. On Ubuntu after 24.04, the class passes the package's own default, `datadir => /var/lib/mariadb`, which the package
     initialises itself, so the module's install-db finds it ready. A policy-B change to the class's override_options.
     Whether the module then leaves it alone is untested.
  2. The class prepares /var/lib/mysql itself, as the mysql user (mariadb-install-db run as mysql), before the module's
     resource. More code, the module unchanged.
  3. Wait for a puppetlabs-mysql release that runs install-db as the service user. The Forge has no 26.04-declared
     release (plan section 5).
- **Recommended:** 1, tried as a before/after on 26.04 and kept only if the 24.04 run is unchanged. It is more than one
  reasonable design, so it waits for HQ. The pass continues.
- **Ruled (HQ 2026-12-13 (3) ruling 5):** option 2, not 1: the data directory stays /var/lib/mysql on every release; the
  class initialises it as the mysql user before the module's resource, guarded to run only on an empty directory; back
  to HQ with the measurements if that cannot work. Cutover row 22.
- **Back to HQ (2026-12-13): the "empty directory" guard cannot work; measured on p8lab-ubuntu2604.**
  - Tried (local change #42, not recorded): after the module's declaration, on the Debian family, an exec that creates
    /var/lib/mysql (mysql:mysql 0700) and runs `runuser -u mysql -- mariadb-install-db --datadir=/var/lib/mysql
    --user=mysql --auth-root-authentication-method=socket`, `unless` the directory has any entry, before
    Mysql_datadir[/var/lib/mysql]. On a reverted node, by hand, that install into an empty directory exits 0 and the
    server starts on it.
  - In a harness run (2026-12-13 21:28) the exec never ran. puppetlabs-mysql 17.3.0 writes my.cnf (`datadir =
    /var/lib/mysql`) and creates /var/lib/mysql (mysql::server::managed_dirs, mysql 0700) before it installs the
    package. The package's postinst then starts mariadbd with that my.cnf, and the server writes its InnoDB files
    there (ibdata1, ib_logfile0, undo001-003, aria logs) but no system tables. So the directory is not empty when the
    exec's guard runs, the exec is skipped, and the module's Mysql_datadir (whose own test is the system tables'
    directory, `mysql/`) runs mysql_install_db as root: exit 1, AppArmor denying mariadbd dac_override and
    dac_read_search (21:29:02).
  - Measured on that same node: with the server stopped, `runuser -u mysql -- mariadb-install-db ...` into that
    directory (InnoDB files, no system tables) exits 0 with no mariadbd denial, writes mysql/, performance_schema and
    sys, and the server starts on it (`@@datadir` /var/lib/mysql/, 6 accounts).
  - **The working variant:** the same exec guarded `unless => test -d /var/lib/mysql/mysql` (the module's own test:
    the system tables are absent), stopping the server first if the package started it. That is a guard other than
    the one ruled, so it waits for HQ. 24.04 is unaffected either way (its package fills /var/lib/mysql, system tables
    included, before the module looks). The tried change is in the scratchpad diff, not in the tree.
- **Ruled (HQ 2026-12-14 (2) ruling 2):** the guard's purpose is that an existing database is never touched.
  - The working variant is approved if it initialises only when the system tables are absent and never removes or
    rewrites an existing file.
  - It needs a check that proves it: a data directory holding a database with a table, the class applied, the data
    intact.
  - If the variant does anything else, its text comes to HQ first.
- **Back to HQ (2026-12-14): the variant rewrites existing files, so its text comes first. Measured on p8lab-ubuntu2604.**
  - **The state:** a harness run of the unchanged class on 26.04 (it fails, as before, at the module's root-run
    install-db) leaves /var/lib/mysql with no system tables (`mysql/` absent), the server not running ("failed"), and
    8 files the package's first start wrote: aria_log.00000001, aria_log_control, ib_buffer_pool, ibdata1, ib_logfile0,
    undo001, undo002, undo003. They hold no database and no table.
  - **The variant by hand** (`systemctl stop mariadb`, then `runuser -u mysql -- mariadb-install-db
    --datadir=/var/lib/mysql --user=mysql --auth-root-authentication-method=socket`) exits 0. It adds mysql/,
    performance_schema/, sys/, test/ and mariadb_upgrade_info, and the server starts on it (`@@datadir` /var/lib/mysql/,
    6 accounts).
  - **The 8 pre-existing files: all 8 rewritten** (sha256 before and after differ for each), **none removed.** That
    is "rewrites an existing file", though none of them held a database.
  - **The variant's text (not applied):**

    ```puppet
    # Local change #42 (HQ 2026-12-13 (3) ruling 5, HQ 2026-12-14 (2) ruling 2): the data directory stays /var/lib/mysql;
    # MariaDB 11.8 (Ubuntu 26.04) refuses the module's root-run install-db there (AppArmor, no dac_override). When the
    # system tables are absent, the class initialises the directory itself as the mysql user. An existing database has
    # mysql/, so the guard leaves it alone.
    if $facts['os']['family'] == 'Debian' {
      exec { 'mariadb_server initialises /var/lib/mysql as the mysql user':
        command => "/bin/sh -c 'systemctl stop mariadb; /usr/sbin/runuser -u mysql -- /usr/bin/mariadb-install-db --datadir=/var/lib/mysql --user=mysql --auth-root-authentication-method=socket'",
        unless  => "/bin/sh -c '[ -d /var/lib/mysql/mysql ]'",
        require => Package['mysql-server'],
        before  => Mysql_datadir['/var/lib/mysql'],
      }
    }
    ```

    The guard is the shell's own `[`: on 26.04 /usr/bin/test is uutils, and `-d` is not among the tests the hazards
    list measured as GNU's.
  - **What it does to existing files:**
    - It never runs where `mysql/` exists, so an existing database (24.04's package-initialised directory, or a node
      upgraded in place) is not touched.
    - Where it runs, it rewrites the files the package's own first start wrote moments before in the same agent run,
      which hold no table.
    - There is no form of the variant that initialises the directory without writing those files: install-db writes
      the system tables into ibdata1 and the logs. Removing or moving them first would be a removal.
  - **The check HQ asks for, designed** (not written until the variant is ruled):
    - A variant run whose node fixture, before the class, installs MariaDB, initialises /var/lib/mysql as the mysql
      user, starts the server on it, and creates a database p8test_keep with a table and one row. It then records the
      sha256 of every file under /var/lib/mysql.
    - The class is applied.
    - The check reads the row back (`SELECT` returns it) and compares the recorded sha256 of p8test_keep's files and of
      mysql/'s: unchanged.
    - A negative control on the clean node: no p8test_keep.
  - **Until HQ rules:** the class is unchanged, and mariadb_server stays "no verdict" on 26.04 (APPLY_FAILED).
- **Ruled (HQ 2026-12-14 (3) ruling 1):** the purpose stands; the ruling's wording was too strict.
  - The class initialises the data directory only when it holds no database: no subdirectory at all, other than
    lost+found. In that state it may rewrite the files a failed first start left.
  - Two checks: with only the failed-start files, the class initialises and the server starts; with a database and a
    table present, the initialisation does not run and the data is intact.
  - Before-and-after on 26.04, 24.04 unchanged, then the reviews.
  - Measured first (2026-12-14): the failed-start state on 26.04 holds no subdirectory at any depth, only the 8 files.
  - Local change #46.

## 7. firewall_addon_hosting: rule 149 lets only TCP replies out, so a host on systemd-resolved's stub loses DNS
- **Found** in firewall_addon_hosting's 26.04 run (20261210T135335Z, FINDINGS: dns-still-resolves and ntp-still-answers).
  Measured on p8lab-ubuntu2604 with the class applied:
  - glibc name lookups fail (getent prints nothing). `resolvectl query` still answers, because it uses D-Bus and not the
    stub.
  - OUTPUT (policy DROP, the class's line 16) dropped the stub's UDP replies. Rule `149 OUTPUT ACCEPT RELATED ESTABLISHED`
    (line 17) has no proto, so puppetlabs-firewall's default makes it `tcp` (iptables -L shows `tcp ... state
    RELATED,ESTABLISHED`).
  - systemd-resolved's stub answers local clients from 127.0.0.53:53. That reply leaves through OUTPUT on lo with source
    port 53, so neither 149 (tcp) nor 150 (udp dport 53) accepts it. The NTP check fails with it: it cannot resolve
    ntp.ubuntu.com.
- **Why 24.04 passed:** the lab's 24.04 node has a static /etc/resolv.conf (1.1.1.1, 8.8.8.8), so lookups go out with
  dport 53 (rule 150) and the replies come in through INPUT. A stock Ubuntu install of either release uses the stub. The
  26.04 node does, as shipped.
- **Production:** the rule is the baseline's, and with older puppetlabs-firewall releases the default proto was tcp as
  well. So a production host that applies this class and resolves through the stub (node_base leaves resolv.conf alone
  by default) would lose DNS today. Measured since: no production node statement declares firewall_addon_hosting (fleet_variants.py, 0 statements), so no production host is affected today.
- **Options:**
  1. `proto => 'all'` on rule 149, as its name says (a policy-B change to a production firewall rule).
  2. A rule accepting UDP from source port 53 on lo.
  3. Leave it; add a cutover check that hosting nodes use a static resolv.conf.
- **Recommended:** 1, with a before/after on both releases. No production statement declares the class, but it changes the class's rule set, so it waits for HQ.
- **Ruled (HQ 2026-12-13 (3) ruling 6):** option 1, `proto => 'all'` on rule 149, before and after on both releases;
  then a sweep of every firewall rule in the module with no explicit proto whose purpose is not TCP-only.

## 8. nginx SSL servers on 26.04 converge in two agent runs (puppet-nginx's `nginx_version` fact), so the run-2 gate refuses them
- **Found** in nginx_frontend's 26.04 run (20261212T024143Z, APPLY_FAILED: "Run 2 still applied changes"). Reproduced
  on p8lab-ubuntu2604 with the harness:
  - Run 2 changes /etc/nginx/sites-available/default.conf and https_www.p8test.example.com.conf: it adds one line,
    `http2 off;`, after server_name, and nginx is reloaded.
  - puppet-nginx 8.4.0, init.pp:447: `String[1] $nginx_version = pick(fact('nginx_version'), '1.16.0')`.
    templates/server/server_ssl_settings.erb:4-5 render `http2 <%= @http2 %>;` only when that version is 1.25.1 or
    later. Run 1 compiles before nginx is installed, so the fact is absent and the module assumes 1.16.0. On run 2 the
    fact reports 1.28.3 (`nginx -v`: nginx/1.28.3 (Ubuntu)), and the line appears.
  - A third agent run changed nothing (rc 2, no resource notice; the plan's expected debug Notify only).
  - The two renderings behave the same: `http2 off` is nginx 1.28's default, and the listen lines are identical.
- **Why 24.04 passes:** its nginx is 1.24, below 1.25.1, so both runs render the same file.
- **Scope:** every class whose catalog has an SSL nginx::resource::server and installs nginx in the same run, on a
  release whose nginx is 1.25.1 or later. A node that already has nginx (every production frontend at cutover) gets
  the line on its first 26.04 run and stays converged. Classes found so far: nginx_frontend. Classes that fail only on
  this are listed below as blocked by it.
- **Options:**
  1. The gate allows run-2 changes that come only from a fact the first run's own packages create, on a named
     platform, with the third run clean. That is a tool change to gate v2, and the gate's meaning is HQ's.
  2. nginx_base passes `nginx_version` to `class { 'nginx': }` from a per-release value (1.28.3 on 26.04).
     That edits a shared class beyond the target, and the value must follow Ubuntu's nginx updates.
  3. Leave the classes not run on 26.04 and record the two-run convergence on the documentation list.
- **Recommended:** 1, scoped to the module fact with a third-run check. Two runs are how puppet-nginx is designed to
  converge on a fresh node; 2 adds a value that someone must maintain.
- **Ruled (HQ 2026-12-12 ruling 1):** accepted through ubuntu2604-only expected_run2_events, with a clean run 3. Done for
  nginx_frontend, nginx_frontend_domain and nginx_static_domain (plan, headers, sets; the gate change 88d1267c).
  hashman_web's run 2 has a second cause, so it went back to HQ as item 10.
- **Blocked by it on 26.04 (before the ruling):** nginx_frontend; nginx_static_domain (20261212T025655Z, APPLY_FAILED in the base and prod runs;
  reproduced: run 2's only diff is `+  http2 off;` in the static_https server).
  nginx_frontend_domain (20261212T041230Z, APPLY_FAILED in the base, prod and dyn runs, run 2 changing the
  https_www server's file only: the same define whose diff nginx_frontend's reproduction showed).
  hashman_web (20261212T062230Z, APPLY_FAILED: it declares nginx_frontend, and run 2 changes the default and https_www
  servers' files, as in nginx_frontend's reproduction).

## 9. mount_shares_desktop's set: past its correction cap, with the kdialog row judged two ways
- **Rounds used** (the class has prod 0 in the order file, so its cap is two, HQ batch-12 ruling 3):
  1. The first 26.04 review FAILED (checks/platforms/ubuntu2604/reviews/mount_shares_desktop/20261212T131146Z): coverage
     gap, the explorer default untested. Correction: the params fixture keeps explorer's
     default, and a dolphin stand-in on PATH records the file manager started on the mounts.
  2. The stand-in sat under /run, which is noexec ("Permission denied", measured on puppet8node). Correction: it moved to
     /usr/local/lib/p8test-shares/bin. Both platforms are ALL_PASS (20261212T134052Z on 26.04, 20261212T134711Z on 24.04).
- **Now:** the 26.04 review PASSED (20261212T135927Z). The 24.04 review FAILED (checks/reviews/mount_shares_desktop/
  20261212T140706Z), purpose gap. It reads the uncovered row "the password asked in a kdialog box when none is given" as
  testable: a kdialog stand-in that prints the password and records its arguments, run with $PASSWORD unset, would show
  get_password (shares.sh.erb:36-45, 124) and the mount with its answer, as the dolphin stand-in shows the explorer. It
  adds that the failure box (shares.sh.erb:129) and the unmount script's closing message (unmount-shares.sh.erb:15) are
  in no outcome row. The 26.04 reviewer accepted the same row as uncovered.
- **The fix I would make** (a third round, past the cap): a kdialog stand-in in /usr/local/lib/p8test-shares/bin that
  answers --password with the fixture's password and records every call; the mount check runs with PASSWORD unset and
  expects the password prompt for the user, the mount, and the explorer; the wrong-password check's stand-in answers a
  wrong password and records the --error box; the unmount check records the closing --msgbox. The uncovered row goes.
- **Asked:** a third round for this set, or the set to the approval report as it stands (26.04 PASS, 24.04 FAIL on that
  row). Production does not run this class (prod 0).
- **HQ 2026-12-12 ruling 3, round 3 run:** the kdialog stand-in (password prompt, error box, unmount message). Author runs
  ALL_PASS on both platforms (26.04 20261213T031801Z, 24.04 20261213T032519Z). The 24.04 review FAILED
  (checks/reviews/mount_shares_desktop/20261213T033635Z), purpose gap, on a new item: the mount script's "already
  mounted, will not remount" path (shares.sh.erb:100-110, check_mount at 22-34), which the lab can exercise by running
  the script twice; and two share-data variants the table does not list (a share's `domain`, lines 118-122, and an
  empty cifs_version falling back to 1.0, lines 4 and 55-57). The kdialog row is closed.
- **As ruled, the set goes to the approval report as it stands:** 26.04 author run ALL_PASS (its last 26.04 review,
  20261212T135927Z, PASS, predates round 3 and is now stale; no new 26.04 review was run, since the set will not
  change), 24.04 review FAIL on the gap above.

## 10. hashman_web on 26.04: gunicorn 25's control socket in the managed tree restarts hashman on every agent run
- **Found** while confirming item 8's cause for hashman_web (HQ 2026-12-12 ruling 1: "if the cause is anything other
  than the nginx version fact appearing after the first install, come back"). Harness run on p8lab-puppetserver2604,
  2026-12-12:
  - Run 2 changes the two SSL servers as item 8 describes (`+  http2 off;`, then nginx's refresh).
  - It also changes `File[/opt/infra-populi/hashman/httpserver/gunicorn.ctl]`: "mode changed '0600' to '0644'", and
    refreshes `Service[hashman]`.
  - A third agent run did the same again (rc 2, "mode changed '0600' to '0644' (corrective)", Service[hashman] refreshed),
    and the socket was recreated (`srw------- root root`, a new time).
- **Cause:**
  - 26.04 ships gunicorn 25.1.0 (python3-gunicorn 25.1.0-1). It opens a control socket, `--control-socket PATH`
    (default `gunicorn.ctl`, relative to the working directory), with `--control-socket-mode` 384 (0600).
  - hashman's unit runs gunicorn with `WorkingDirectory=/opt/infra-populi/hashman/httpserver`
    (templates/hashman/hashman.service.erb:7).
  - hashman_web manages that directory recursively: `source => 'puppet:///modules/infra_populi/hashman/httpserver'`,
    `recurse => true`, `mode => '0644'`, `notify => Service['hashman']` (manifests/hashman_web.pp:62-70).
  - So every agent run sets the socket to 0644 and restarts hashman, and gunicorn opens a new socket at 0600. It is not
    first-run convergence. On every 26.04 run hashman restarts and the run reports a change.
- **24.04:** gunicorn 20.1 has no control socket; the 24.04 set passes (review 20261212T070455Z).
- **Options:**
  1. hashman's unit gives gunicorn `--control-socket /run/hashman/gunicorn.ctl` (outside the managed tree, with a
     RuntimeDirectory), on Ubuntu after 24.04. A policy-B change to the unit template.
  2. The recursive file resource ignores the socket: `ignore => ['gunicorn.ctl']`. A policy-B change to the manifest, on
     every release (harmless on 24.04, where the file never exists).
  3. `--control-socket-mode` 420 (0644), so Puppet's mode matches. It changes the socket's permissions to suit the file
     resource: not recommended.
- **Ruled (HQ 2026-12-13 ruling 1):** option 2 approved as a policy-B fix, the one `ignore` line, with its before and
  after on 26.04 and 24.04 unchanged.
- **Recommended:** 2. It is one line, keeps gunicorn's defaults, and says what the file resource should not manage. 1 is
  equally sound and keeps the code tree free of runtime files; it needs a unit change and a new runtime directory.
- **Meanwhile:** hashman_web stays blocked on 26.04, now by this item (its item-8 part would be covered by ruling 1 like
  nginx_frontend's, which it declares).
