# HQ 2026-12-24 (2): E's results, and the stop for HQ

Written 2026-12-25 when E ended. Together with the C/D report (hq-2026-12-25-cd-report.md), this closes the order of work
of HQ 2026-12-24. Every time and number below is measured.

## 1. Outcome
**Every set E named now passes, on every platform that runs it.** That is the 19 RHEL sets not run before, plus
extra_packages_el, docker_container and caching_nameserver. rsyslog_client's RHEL variant ran and was reviewed in C.
- No Phase 1 FAIL.
- No new behaviour finding. The known one was reproduced: packages_base's dnf-automatic timers (Phase 5 backlog row
  17).
- No set left "not run: link".

The full pass, as recorded:

| leg | result |
|---|---|
| 26.04 reviews | 88 of 88 PASS (2026-12-24). Re-reviewed today on 26.04, because their text changed: nginx_frontend, nginx_frontend_domain, postfix_smtp_node, docker_container, caching_nameserver. All PASS. |
| 24.04, sets without RHEL runs | 63 of 63 PASS: 62 before, plus docker_container today |
| sets with RHEL runs | 22 of 22 PASS: caching_nameserver, extra_packages_el, the 19 others today, and rsyslog_client in C |

## 2. Per set (reviewer `<class> --phase3`, 24.04 with rhel9; 26.04 where the set's text changed)
| set | 24.04 review | notes |
|---|---|---|
| filesystem_base | PASS 20261225T044301Z | |
| filesystem_sec | PASS 20261225T044940Z | |
| filesystem_yum | PASS 20261225T050256Z | RHEL only |
| hello_world_flask | PASS 20261225T051143Z | |
| hello_world_flask_common | PASS 20261225T051904Z | |
| nginx_base | PASS 20261225T052951Z | |
| nginx_frontend | PASS 20261225T081612Z; 26.04 PASS 20261225T080218Z | 3 correction rounds (the cap), below |
| nginx_frontend_domain | PASS 20261225T092004Z; 26.04 PASS 20261225T093151Z | 1 correction round, below |
| node_base | PASS 20261225T094826Z | |
| packages_base | PASS 20261225T100949Z | the known finding reproduced (backlog row 17) |
| postfix_smtp_node | PASS 20261225T105545Z; 26.04 PASS 20261225T110603Z | 1 correction round, below |
| rsyslog_base | PASS 20261225T111309Z | |
| ssh_secure | PASS 20261225T112047Z | |
| ssl_base | PASS 20261225T113016Z | |
| ssl_nginx | PASS 20261225T113657Z | |
| ssl_nginx_domain | PASS 20261225T114441Z | |
| ssl_postfix | PASS 20261225T115217Z | |
| sysmon_base | PASS 20261225T120449Z | |
| user_sudoer | PASS 20261225T121209Z | |
| extra_packages_el | PASS 20261225T122539Z | was "not run: link" (the revert's makecache hit 5400 s) |
| docker_container | PASS 20261225T131017Z; 26.04 PASS 20261225T132801Z | was "not run: link"; apply.agent_timeout 3600 (95b60e1a) |
| caching_nameserver | PASS 20261225T134807Z; 26.04 PASS 20261225T135202Z | the open finding, section 4 |

## 3. Correction rounds (every one a gap in the checks; no class misbehaved)
| set | round | review that failed | what was missing | fix |
|---|---|---|---|---|
| nginx_frontend | 1 | 20261225T054123Z (coverage) | proxy_send_timeout only rendered: its open row said it could not elapse, but the class's own ad-hoc location config can raise the body limit. Also, no check cited the default OS arm's lines | d7fdb261: a 48 MB POST to a backend that never reads it ends 504 after 122 s; the Ubuntu key path and handshake |
| nginx_frontend | 2 | 20261225T062458Z (purpose) | TLS 1.2's cipher list, the server's order and the DH group were untested | edb4f608: the sibling set's two handshake checks, on www and on the default server |
| nginx_frontend | 3 (cap) | 26.04 20261225T072018Z | dynamic DNS proxied to an IP literal, so nothing was resolved | cb2a1b58: the backend given by name, moved between two addresses; after valid=10s the second answers |
| nginx_frontend_domain | 1 | 20261225T083619Z | the same dynamic-DNS gap | 5887c255: the same fix; the default arm cited |
| postfix_smtp_node | 1 | 20261225T101758Z | the RedHat arm was shown only as state | 0627237e: the rhel run gets the peer, and a message from rhel9 is relayed, authenticated (a one-name DNS answerer pins the relayhost, since RHEL has no resolver stub that reads /etc/hosts). An authoring correction to my own new check, 4232d1df (a journal cursor, then --since), was made before the re-review. |

**A procedural FAIL of mine:** postfix_smtp_node's 26.04 review 20261225T105926Z failed "reproduced". I had not re-run the
26.04 author run after changing the set. The author run was then done (105943Z), and the review passed.

nginx_frontend reached the cap of three rounds for a production class and passed on its third. Each round fixed a
different gap, which a different reviewer found. Every check of the class itself passed throughout.

## 4. caching_nameserver: the open finding
- **The change** (2e3076f2): both cold checks write named's journal since the flush to stderr. The expectations are
  unchanged.
- **Author runs:** 24.04 20261225T132817Z, ALL_PASS. The cold check got `www.debian.org NOERROR`, `www.kernel.org
  NOERROR`; rhel9 got NOERROR with 3 and 2 answers. On 26.04, 20261225T133625Z was ALL_PASS.
- **Reviews:** 24.04 PASS 20261225T134807Z; 26.04 PASS 20261225T135202Z.
- **named's journal since the flush:** only the flush lines, and on RHEL the priming query. No resolver errors.
- **Reading:** on a stable link the check passes at the first attempt, as on 2026-12-09 and 2026-12-18. That points to
  reading 1 of escalations/caching_nameserver.behaviour.md: the lossy uplink of 2026-12-23, not an incomplete local
  change #9.
- **Proposal:** close the finding as environment. The journal diagnostic stays in the check for any future failure.

## 5. Tools and lab
- **revert_node.sh starts the cache VM** (d6ad68f5, HQ 2026-12-24 (2) 1). p8lab-cache2 was running throughout E: it was
  up from before the change, and `VBoxManage list runningvms` showed it at every check. So no real run has exercised the
  start path yet; it is covered by the tests only. The runs do not keep REVERT_METRICS, so `cache_started` is not on
  record either; the proposal to keep it stands.
- **B in use (kept metadata).** Every RHEL revert in E finished inside its run.
  - Whole review runs with rhel9: filesystem_base 04:36-04:43 UTC, extra_packages_el about 7 min.
  - The revert's own share is not recorded; the REVERT_METRICS proposal of the C/D report stands.
- **docker_container's limit.** The agent-run limit of 3600 s was recorded in each run's record (apply.agent_timeout_s).
  The whole author runs took 845.5 s (24.04) and 891.0 s (26.04).
- **The lab:** the master, p8lab-cache2, and the nodes each run needed. Powered down at this stop (lab_power.sh down).

## 6. Open for HQ
- The C/D report's items: the stale Hashman lock on the rehearsal master and the --set-password message; the page
  defects; the REVERT_METRICS proposal.
- **Not yet scheduled by HQ's order:** HQ 2026-12-24 (2) 2's installer changes (git's prompts right after the answers;
  the release from an answers key) and the accepted-after-E items (the six set texts, filesystem_base as
  rsyslog_client's base).
- caching_nameserver: close the finding as environment (section 4)?
- The six FOR SALATIEL questions stay open.
