# Batch 5: Regenerate the Puppet CA (HQ 2026-12-25 (3) item 2), 2026-12-26
The page is new: the old one (Puppet 5, puppetlabs-certregen, `puppet cert`) has nothing that runs on OpenVox 8. It is
written from the CA test on the rehearsal pair (CA_TEST.md: master p8lab-inst2604, OpenVox server 8.19, OpenSSL 3.5.5;
node1 p8lab-inst2404, agent 8.34; never the lab master), then every block was run as written on fresh restores
(P8LAB_INST2604_PAGES_v3, P8LAB_INST2404_PAGES_v1). No script (HQ 2026-12-26 item 10: no new scripts; HQ (3) had said
"then the script and the page": the page carries the blocks instead).

| block | where | rc | page's lines |
|---|---|---|---|
| Part A, 08:22-08:25 UTC: renew before expiry | | | |
| 1 status | master | 0 | seen: Not After before Subject; both CA certificates and CRLs end 2041-12-21 |
| 2 values + renew | master | 0 | seen: error 20 / error 21 lines |
| 3 check | master | 0 | seen: two "same as ... apart from dates and signature", `verify OK`, OK per signed certificate |
| 3 install + restart | master | 0 | no output |
| 1 again | master | 0 | seen: both CA certificates and the root CRL end 2041-12-22; the intermediate's CRL keeps its date |
| 4 | node1 / master | 2 / 2 | seen: `Info: Refreshing CA certificate`, `Refreshed CA certificate` (rc 2: the lab's corrective apt_update) |
| Part B, 08:25-08:35 UTC: revive an expired CA | | | |
| (lab arrangement, not a page block) | master | 0 | the CA re-issued with -not_after 6 min ahead, fetched by both agents, expired 08:32:07 |
| node1's agent run after expiry | node1 | 1 | `Error: The certificate 'CN=Puppet Root CA: ...' has expired, verify time is synchronized`, as step 5 says |
| 2 values + renew | master | 0 | seen: error 20 / 21 and error 10 `certificate has expired` |
| 3 check, install | master | 0 / 0 | seen as in part A; node1 still fails after it (as step 5 says) |
| 5 master block | master | 0 | agent run without Error; `ca list --all` lists puppet and node1; the two sums |
| 5 node values + curl | node1 | 0 | sums equal to the master's |
| 5 node install + agent | node1 | 2 | no Error |

Failed as written: none. Page fix after the check: the master's own certificate lasts as long as the CA (2041), not 5
years (text only).
Observations, not failures: step 3 installs ca_crl.pem 0644 where the installer left 0640 (the CRL is public); the "CRL
issued by ... has expired" form of step 5's error was measured in the CA test (T4b), not in this check; the master's own
CRL copy follows ca_crl.pem at puppetserver's start, so step 5's master block does not install it.
Not measured: the renewal with Ubuntu 24.04's OpenSSL 3.0 (a 24.04 master), as the page's Keep in mind says.
