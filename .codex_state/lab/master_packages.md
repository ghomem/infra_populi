# The lab master's package changes (HQ 2026-12-02 (2) ruling 6)
Append-only. **From 2026-12-03 the master's packages change only in a recorded step with a snapshot:** a dated entry
here naming the snapshot taken before it (`snapshot_master.sh`, `.codex_state/lab/master_snapshots.jsonl`), what changed
(package, from, to, from apt's history.log) and why. Unattended upgrades are disabled on the master, as on the nodes,
so nothing else changes them.

## 2026-12-02 14:10:09Z-14:11:19Z — unattended-upgrades (not a recorded step; recorded afterwards, ruling 6)
- **What ran:** apt-daily-upgrade's unattended-upgrade, Ubuntu origins only, right after `lab_power.sh up` (14:08Z).
  It caught up on the upgrades the corrupt apt list had blocked since 2026-11-27.
- **Snapshot:** none was taken before it. P8MASTER_BASELINE_GREEN_v14 (2026-12-03) is the first snapshot that holds it.
- **Before it:** the canary's compile comparison and composites (2026-12-01). **After it:** the 2026-12-02 canary runs.
- **No OpenVox package** was among the 32; nothing was installed or removed.

| package | change | versions |
|---|---|---|
| krb5-locales:amd64 | upgrade | 1.20.1-6ubuntu2.7 → 1.20.1-6ubuntu2.12 |
| libgssapi-krb5-2:amd64 | upgrade | 1.20.1-6ubuntu2.7 → 1.20.1-6ubuntu2.12 |
| libkrb5support0:amd64 | upgrade | 1.20.1-6ubuntu2.7 → 1.20.1-6ubuntu2.12 |
| libkrb5-3:amd64 | upgrade | 1.20.1-6ubuntu2.7 → 1.20.1-6ubuntu2.12 |
| libk5crypto3:amd64 | upgrade | 1.20.1-6ubuntu2.7 → 1.20.1-6ubuntu2.12 |
| libicu74:amd64 | upgrade | 74.2-1ubuntu3.1 → 74.2-1ubuntu3.2 |
| rsyslog:amd64 | upgrade | 8.2312.0-3ubuntu9.4 → 8.2312.0-3ubuntu9.5 |
| python3.12:amd64 | upgrade | 3.12.3-1ubuntu0.17 → 3.12.3-1ubuntu0.18 |
| libpython3.12-minimal:amd64 | upgrade | 3.12.3-1ubuntu0.17 → 3.12.3-1ubuntu0.18 |
| libpython3.12t64:amd64 | upgrade | 3.12.3-1ubuntu0.17 → 3.12.3-1ubuntu0.18 |
| python3.12-minimal:amd64 | upgrade | 3.12.3-1ubuntu0.17 → 3.12.3-1ubuntu0.18 |
| libpython3.12-stdlib:amd64 | upgrade | 3.12.3-1ubuntu0.17 → 3.12.3-1ubuntu0.18 |
| libslang2:amd64 | upgrade | 2.3.3-3build2 → 2.3.3-3ubuntu0.1 |
| libtiff6:amd64 | upgrade | 4.5.1+git230720-4ubuntu2.5 → 4.5.1+git230720-4ubuntu2.6 |
| zip:amd64 | upgrade | 3.0-13ubuntu0.2 → 3.0-13ubuntu0.3 |
| libevent-core-2.1-7t64:amd64 | upgrade | 2.1.12-stable-9ubuntu2.2 → 2.1.12-stable-9ubuntu2.3 |
| rsync:amd64 | upgrade | 3.2.7-1ubuntu1.5 → 3.2.8-0ubuntu0.24.04.1 |
| libsasl2-modules:amd64 | upgrade | 2.1.28+dfsg1-5ubuntu3.1 → 2.1.28+dfsg1-5ubuntu3.2 |
| libsasl2-2:amd64 | upgrade | 2.1.28+dfsg1-5ubuntu3.1 → 2.1.28+dfsg1-5ubuntu3.2 |
| libsasl2-modules-db:amd64 | upgrade | 2.1.28+dfsg1-5ubuntu3.1 → 2.1.28+dfsg1-5ubuntu3.2 |
| libasound2t64:amd64 | upgrade | 1.2.11-1ubuntu0.3 → 1.2.11-1ubuntu0.5 |
| libasound2-data:amd64 | upgrade | 1.2.11-1ubuntu0.3 → 1.2.11-1ubuntu0.5 |
| git:amd64 | upgrade | 1:2.43.0-1ubuntu7.4 → 1:2.43.0-1ubuntu7.5 |
| git-man:amd64 | upgrade | 1:2.43.0-1ubuntu7.4 → 1:2.43.0-1ubuntu7.5 |
| jq:amd64 | upgrade | 1.7.1-3ubuntu0.24.04.2 → 1.7.1-3ubuntu0.24.04.3 |
| libjq1:amd64 | upgrade | 1.7.1-3ubuntu0.24.04.2 → 1.7.1-3ubuntu0.24.04.3 |
| libdw1t64:amd64 | upgrade | 0.190-1.1ubuntu0.1 → 0.190-1.1ubuntu0.2 |
| libelf1t64:amd64 | upgrade | 0.190-1.1ubuntu0.1 → 0.190-1.1ubuntu0.2 |
| libexpat1:amd64 | upgrade | 2.6.1-2ubuntu0.7 → 2.6.1-2ubuntu0.8 |
| python3-jwt:amd64 | upgrade | 2.7.0-1ubuntu0.5 → 2.7.0-1ubuntu0.6 |
| libpcap0.8t64:amd64 | upgrade | 1.10.4-4.1ubuntu3.1 → 1.10.4-4.1ubuntu3.2 |
| ca-certificates:amd64 | upgrade | 20260816ubuntu0.24.04.2 → 20261130ubuntu0.24.04.1 |

## 2026-12-03 00:23:44Z — python-babel-localedata reinstalled; unattended upgrades disabled (ruling 6)
- **Snapshot before it:** P8MASTER_BASELINE_GREEN_v14 (4e1d02b2-1ab0-49c6-a099-596cc88d2bb7).
- **Why:** two of the package's data files were zero-filled after the 2026-11-26 power cut and fsck
  (escalations/master-integrity-2026-12-03.md).
- **Reinstall:** `apt-get install --reinstall python-babel-localedata=2.10.3-3build1`, the same version, 2 s.
  - Afterwards `dpkg --verify python-babel-localedata` reports nothing.
  - `dpkg --verify` on the whole master reports 4 files, the lab's conffiles.
  - Babel loads zu and yue.
  - puppetserver stayed active, and 8140 answers `running`.
- **Disabled as on the nodes:** apt-daily.timer, apt-daily-upgrade.timer and unattended-upgrades.service
  (`systemctl disable --now`). All three now read disabled and inactive, as on puppet8node.
  /etc/apt/apt.conf.d/20auto-upgrades is unchanged, as on the nodes: with the timers off, nothing reads it.
