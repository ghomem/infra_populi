# Fleet OS counts — production machines by release (counts only)

Recorded 2026-12-13 from HQ 2026-12-13 (2) ruling 1, which gives the production counts Salatiel read for HQ
2026-12-12 ruling 5. Counts only: no machine names, addresses or other identities were read or written here.

| release | machines seen in the last 30 days |
|---|---|
| Ubuntu 22.04 | 36 |
| Ubuntu 24.04 | 41 |
| Ubuntu 20.04 | 1 |
| Ubuntu 26.04 | 1 |
| RedHat (8.10, 9.3, 9.7) | 3 |
| **total** | **82** |

What it decided (HQ 2026-12-13 (2) ruling 2, Salatiel's decision): the target is Ubuntu 26.04. The 22.04 machines are
migrated to 26.04, as many as possible; there is no 22.04 pass and no RHEL 8 node. The planned 18.04 and 22.04 kinds of
`.codex_state/lab/nodes.yml` stay planned and not built, and the open rows they lift stand. RHEL is not a focus
(ruling 4): the RedHat machines exist, and the RHEL 9 lab node stays as it is.
