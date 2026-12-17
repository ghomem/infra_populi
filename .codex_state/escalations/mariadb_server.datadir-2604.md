# RESOLVED (HQ 2026-12-15 (5) item 5; local change #50) — mariadb_server: a moved data directory on Ubuntu 26.04 needs an AppArmor rule (HQ 2026-12-15 (3) ruling 2, F3)

**Resolved 2026-12-17:** HQ chose option 1 (item 5). Local change #50: for a data directory outside /var/lib/mysql and
/var/lib/mariadb the class writes /etc/apparmor.d/local/mariadbd and reloads the profile before the initialisation.
The datadir variant is ALL_PASS on 26.04 and 24.04 in the first round; reviews PASS (local_changes.md #50).

**For HQ.** Local change #47 (the initialisation follows the data directory the merged options give) is done. It
works on 24.04. On 26.04 a moved directory meets a second obstacle that the ruling did not cover, and lifting it has
more than one reasonable design (run rule, batch-12 ruling 5). Production moves no MariaDB data directory
(custom_mysqld_configs: 0 statements), so no production node is affected.

## What was measured
- **24.04:** the datadir variant (custom_mysqld_configs `datadir => '/srv/p8test-mariadb'`) is ALL_PASS after #47:
  - the system tables are in /srv/p8test-mariadb, owned by mysql;
  - `SELECT @@datadir` gives /srv/p8test-mariadb/;
  - the base run and the existing-db variant pass in the same run (results/mariadb_server/20261215T062900Z-author).
  - Before #47 the variant's catalog was refused (20261215T060037Z-author), as F3 said.
- **26.04:** the datadir variant is APPLY_FAILED
  (platforms/ubuntu2604/results/mariadb_server/20261215T063922Z-author). #47's exec now runs for the moved directory,
  and `mariadb-install-db` exits 1. The base run and the existing-db variant pass.
- **Why, measured on a fresh p8lab-ubuntu2604 (MariaDB 11.8.6, 2026-12-15):**
  - `runuser -u mysql -- mariadb-install-db --datadir=/srv/p8test-mariadb ...` fails with
    `Can't create test file '/srv/p8test-mariadb/....lower-test' (Errcode: 13 "Permission denied")` and
    `Can't create/write to file './ddl_recovery.log' (Errcode: 13 "Permission denied")`.
  - The directory is mysql:mysql 0700 (made by puppetlabs-mysql's managed_dirs), and `touch` into it as mysql works.
  - The denial is AppArmor's: the profile `mariadbd` is in enforce mode, and /etc/apparmor.d/mariadbd:110-113 allows
    data only under `/var/lib/mariadb/**` and `/var/lib/mysql/**` (rwk). The kernel log showed no DENIED line for
    mariadbd in that minute, only the profile load. The profile's path list is the evidence; the missing audit line
    is not explained.
  - On 24.04 the same variant runs, so the 24.04 packaging does not confine the data path this way.

## Options
1. **The class adds the AppArmor rule for a moved data directory** on Ubuntu after 24.04:
   - /etc/apparmor.d/local/mariadbd with `<datadir>/ r,` and `<datadir>/** rwk,`, then a profile reload
     (`apparmor_parser -r /etc/apparmor.d/mariadbd`), before the initialisation;
   - only when the data directory is not one the profile already allows.

   This is the pattern mysql_server already uses for MySQL (manifests/mysql_server.pp:34-54, 115-116: an
   /etc/apparmor.d/local/usr.sbin.mysqld from a template, then a reload). It is a policy-B change with a check: the
   datadir variant on 26.04. **Recommended:** the class owns the data directory's location, so it should make that
   location usable.
2. **A documented limit:** on 26.04 a moved data directory must lie under /var/lib/mysql or /var/lib/mariadb, or the
   node declares its own AppArmor exception (as rsyslog_apparmor_exception does for rsyslog). The datadir variant's
   26.04 run becomes an environment-limited check, recorded as such.

## Meanwhile
- #47 is recorded (1005da18), with a Phase 1 review and a Phase 3 review on 24.04.
- The set's 26.04 state shows the variant's APPLY_FAILED until HQ rules. No 26.04 review is run for it now, since it
  would fail on this point alone.
