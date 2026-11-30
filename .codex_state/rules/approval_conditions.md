# Approval conditions — single source
Conditions HQ ruled to be recorded in the behaviour approval report: behaviour that holds only under a stated
condition, or that differs from the baseline and is accepted without a change. The approval report reads them from
here. Add an item only with its HQ source and the evidence. Advisor-only file.

| # | class | condition | evidence | source |
|---|---|---|---|---|
| 1 | openvpn_server (and network_vpn) | The server's data channel is compressed one way only on OpenVPN 2.6: it receives LZO, it sends uncompressed. Accepted with no change; clients should drop compression at the cutover (documentation_list.md item 3, cutover item 6). | checks/results/openvpn_server/20261119T160852Z-author.json and 20261119T161347Z-reviewer (the-data-channel-is-compressed-both-ways) | HQ batch-14 ruling 2 |
| 3 | ssh_secure | The idle disconnect (client_alive_interval) is enforced by sshd's own idle timeouts wherever sshd is 9.2 or later (local change #8): Ubuntu 24.04 (OpenSSH 9.6p1) and, since the lab's rhel9 baseline moved to RHEL 9.9, RHEL 9.9 (OpenSSH 9.9p1). On an older sshd it is not enforced: ClientAliveCountMax 0 ends no session there either, and no shell workaround is made. No lab node has an older sshd, so the set records that case as an open row. | checks/results/ssh_secure/20261119T170300Z-author.json (an-idle-session-is-ended-after-the-interval, Ubuntu 24.04, OpenSSH 9.6); RHEL 9.9: on-redhat-an-idle-session-is-ended-after-the-interval, checks/results/ssh_secure/20261130T120553Z-author.json and 20261130T181229Z-reviewer.json (variant rhel, P8LAB_RHEL9_BASELINE_v4), review checks/reviews/ssh_secure/20261130T182205Z.json; the older-sshd case: an uncovered row of the set (lifted_by `capability: a lab node with an sshd older than 9.2`) | HQ batch-14 ruling 3; reworded by HQ 2026-11-30 ruling 2 |

Removed: #2 (caching_nameserver on IPv4-only hosts) became a finding (HQ batch-15 ruling 6) and was fixed by local change #9 (Phase 1 PASS 20261120T000035Z, Phase 3 PASS 20261120T000624Z); the numbers are not reused.
