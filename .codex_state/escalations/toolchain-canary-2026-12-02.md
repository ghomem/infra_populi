# Toolchain canary: node_base's review FAILed on purpose, so the run stopped for HQ (2026-12-02)

**Status: STOPPED** (HQ 2026-12-01 rulings on the 26.04 plan, ruling 7: "A canary failure stops at once").
- **Not started:** canary sets 2-4 (ssh_secure, hashman_base, rsyslog_client), the four 26.04 nodes, and the 26.04
  compile.
- **The lab:** down (`lab_power.sh down`).
- **The master:** stays on the new toolchain. There is no automatic rollback: the master is never restored, and
  P8MASTER_BASELINE_GREEN_v13 is the snapshot from before the change.

## What ran, in order
1. **Mirror (ruling 2):** Canonical's archive answered again at 21:58Z on 2026-12-01.
   - `archive.ubuntu.com` and `security.ubuntu.com` now resolve to 104.20.28.246 and 172.66.152.176
     (`Server: cloudflare`), both answering 200.
   - noble-updates' InRelease has a good signature from "Ubuntu Archive Automatic Signing Key (2018)", and is dated
     after the kernel.org mirror's copy.
   - Nothing was changed.
2. **Master snapshot:** P8MASTER_BASELINE_GREEN_v13 (ed636328-d6c7-4774-a19e-d6be226414b5), offline, 41.9 s.
3. **Toolchain (ruling 1):** still the newest on 2026-12-01T22:26Z. The openvox8 repo is dated 2026-11-20, with server
   8.18.0 and agent 8.34.0 for ubuntu24.04 and ubuntu26.04, and agent 8.34.0 for el9.
   - **On the master:** openvox-server 8.11.0 → 8.18.0, openvox-agent 8.24.2 → 8.34.0, and openjdk-21-jre-headless
     21.0.13.1 newly installed. The install took 169 s, and puppetserver was running again 15 s after its restart.
   - **Two repairs on the master:**
     - The apt lists held a corrupt file, noble-security multiverse Translation-en ("section with no Package:
       header"). I removed it and refreshed apt (11.9 MB in 11 s).
     - `/etc/default/puppetserver` was kept (`--force-confold`), with the lab's 1g heap; the package's version
       (2g heap) is beside it as `.dpkg-dist`.
   - **Checks:**
     - `puppet module list`: its digest is unchanged (998a56d17bb4, 28 modules, as recorded with v13). The two
       missing-dependency warnings it prints (puppetlabs-powershell, puppetlabs-reboot) were there before.
     - Types regenerated (`puppet generate types --force`); running again 14 s after the restart.
   - Existing nodes keep their agents.
4. **Canary:**
   - **Standing composites:** all as expected (`composite_compile.py`, 38.5 s).
   - **Compile-only of the 90 classes, before and after the change, with the node's facts:**
     - Debian: 90 of 90 OK both times (513 s, then 9 min).
     - RedHat rewrite: 89 of 90 both times. The exception, both times, is `sysmon_puppet_cert_status`.
     - Every class's printed output is identical before and after: 0 of 180 differ.
   - **`--defaults` (a report):** 48 pass, 35 need parameters, and 7 fail on the classes' own refusals:
     - user, user_base, user_desktop, user_desktop_sudoer, user_kde_lock_screen and linux_policies_user, on
       user_base.pp:23's empty-database refusal;
     - filesystem_sec, on its empty title.

     I took no `--defaults` report before the change, so this one cannot be compared.
   - **node_base Phase 3:**

     | run | outcome | base, rhel, prod |
     |---|---|---|
     | author 20261201T225747Z | ALL_PASS, 1227.1 s | all pass |
     | reviewer 20261201T234713Z | ALL_PASS, 1242.7 s | all pass |

     **Review 20261202T000840Z: FAIL, on `purpose` only.** reviewer_run, author_run, reproduced, derived_from and
     nodes_fresh are ok; findings: none.

## What failed
The review names a gap in the set, not a behaviour.
- `manifests/node_base.pp:125-126`: on RedHat, the restricted group comes from Hiera's
  `filesystem::restricted_group_rhel` (`wheel` in the lab master's data).
- No outcomes row covers it:
  - the tools row is scoped to Ubuntu ("the network tools are restricted to the group Hiera names for Ubuntu", from
    123-133);
  - the RedHat row's `from` (61-76, 110-111, 135-147) leaves out 125-126.
- The rhel variant already applies filesystem_sec on rhel9, so the lab can probe it (e.g. `stat` of /usr/bin/wget:
  root:wheel 750).

I checked the lines myself. The set has not changed since it moved into the public suite (af8befc3, 2026-11-26), so
earlier reviews passed this gap. It is not caused by the toolchain change: all three runs pass and reproduce under
8.18.0 / 8.34.0.

## Why this stops the run
- The plan's canary criterion (escalations/ubuntu-2604-plan.md, section 2) was: "each must read PASS".
- node_base now reads review-failed, and ruling 7 says a canary failure stops at once.
- By CLAUDE.md's run rule, an authoring FAIL alone would not stop a batch; HQ's ruling for this run is stricter.

## Options for HQ
1. **(Recommended)** Treat the FAIL as an authoring correction, independent of the toolchain, and continue.
   - Round 1 for node_base, a production class with a cap of 3: an outcome row for the RedHat restricted group, and a
     probe in the rhel variant (root:wheel 750 on the listed tools that are installed).
   - Author run, then reviewer.
   - Then canary sets 2-4 and the rest of ruling 7.
2. Correct node_base as in 1, but also re-check every set's purpose rows against both branches of its OS-family
   conditionals before continuing. Earlier passing reviews missed this one.
3. Roll the toolchain back first. Not recommended: nothing points at the toolchain. A rollback would reinstall 8.11.0
   and 8.24.2 on the master, which is never restored from a snapshot.

## Second stop, 2026-12-02 (after HQ's 2026-12-02 rulings)
**Status: STOPPED again** (HQ 2026-12-02 ruling 7: "the rest of ruling 7 … Same stop").
- **Done since the rulings:**
  - **node_base, round 1:** its RedHat row and check probe the effect: nobody is refused curl (rc 1), and with wheel
    it runs (rc 0).
    - One authoring error first: setpriv keeps its capabilities until the exec, so it was replaced by runuser.
    - Author 20261202T145331Z ALL_PASS; reviewer 20261202T160038Z ALL_PASS; review 20261202T161938Z **PASS**.
  - **The tools of rulings 3 and 4** (a3ff2bac, full suite 1048 passed).
  - **The sweep for HQ:** escalations/os-branch-sweep-2026-12-02.md.
  - **Canary sets 2-4,** on openvox-server 8.18.0 / agent 8.34.0:

    | class | author | reviewer | review |
    |---|---|---|---|
    | ssh_secure | 20261202T162836Z ALL_PASS | 20261202T170429Z ALL_PASS | 20261202T171528Z **PASS** |
    | hashman_base | 20261202T163801Z ALL_PASS | 20261202T172415Z ALL_PASS | 20261202T172927Z **PASS** |
    | rsyslog_client | 20261202T164238Z ALL_PASS | 20261202T173815Z ALL_PASS | 20261202T175157Z **FAIL, purpose only** |

- **What failed:** rsyslog_client's coverage, not a behaviour. Both runs pass and reproduce.
  - Its `options` variant renders check_names (`$ActionSendStreamDriverAuthMode x509/name` with the permitted peer;
    manifest :7, template :15-17, 38-41) and the port. The variant has no peer (peer.runs: base, failover, rhel), so
    nothing shows forwarding work under name checking, a wrong name refused, or lines arriving on the given port.
  - The outcome row claims "the peer name enforced"; no uncovered row states the gap.
  - Production uses both: node_base_desktop passes check_names, and production nodes set the port.
  - The existing ubuntu2 peer, with a listener on the variant's port, would lift it.
  - I checked the set myself: this is so.
- **It is a false PASS of the coverage judgement (2026-11-19 definition).** The set was approved on 2026-11-30 (round 2,
  4a1b8579) with this untested.
  - The OS-branch sweep could not catch it: it is a parameter arm, not an OS branch.
  - It is the second such false PASS today.
- **Not started:** the four 26.04 nodes and the 26.04 compile. The bring-up script is drafted outside the repository.

### Options for HQ
1. **(Recommended)** rsyslog_client correction round 3, the last before the cap of 3 for a production class: the
   options variant gets the ubuntu2 peer with a listener on its port, a check that a line arrives under name checking,
   and a mismatch control (a permitted peer the peer's certificate does not name) that must be refused. Then the author
   run, the reviewer, and the rest of ruling 7.
2. Option 1, and before continuing, extend the sweep to parameter arms the variants render but no peer or probe
   exercises (the same class of gap, now twice).
3. Continue the 26.04 builds with rsyslog_client escalated (the run rule's per-class escalation), against ruling 7's
   stop. Not my call.
