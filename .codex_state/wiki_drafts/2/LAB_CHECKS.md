# Batch 2: lab checks (HQ 2026-12-25 (3) item 1), 2026-12-26 00:15-00:31 UTC
| page | examples | blocks run | failed as written | page fixes | held |
|---|---|---|---|---|---|
| Home | none | 0 | none | none | none |
| Why this module | none | 0 | none | none | none |
| Feature list | none | 0 | none | none | none |
| Classes (generated) | none | 0 | none | none | none |
| Hiera reference (generated) | none | 0 | none | none | none |
| Ubuntu 26.04 | none | 3 of 3, on p8lab-inst2604 (26.04.1 server) | none | none | none |

- **Links:** 26 of the 27 linked pages exist. The one that does not is `[[Regenerate the Puppet CA]]` on Home, which is batch 5's page and not written yet.
- **Ubuntu 26.04, block 1** (`fuser`): no output, rc 1, matching the page's "once this shows nothing".
- **Block 2** (`touch /etc/udev/rules.d/61-apt.rules`): rc 0. `udevadm verify` calls the file a mask of the packaged rule. Measured beyond the block:
  - before the mask, apt-daily.service ran at boot (00:20:37) without its timer;
  - after the mask and a reboot, the journal had no apt-daily.service entries, with AC online=1. The VM's adapter is named `AC`.
- **Block 3** (`loginctl show-user USER -p State --value`): `active` for the logged-in user. An account with no session gets `Failed to get user: ...`, rc 1.
- **Lines this server does not exercise:** the dpkg-lock collision itself; "every plug-in of the charger" (there is no charger); `who` showing user IDs (that needs a terminal or desktop session; the source is the measurement on p8lab-kubuntu2604).

## Batch 1 re-run: Launching agent runs from the puppet master using SSH (00:23-00:31 UTC, master at 9058e746)
- **All 8 blocks ran with the corrected copy, and none failed.** No further fix.
- **The run block:** the first time it printed `Warning: Permanently added 'node1.example.com' (ED25519) ...`, then `node1: the agent run finished, changes applied (exit 2).`, rc 0.
- **Diagnostic runs** (not page blocks):
  - an unregistered name gives `No signed certificate for 'node9' ... The signed nodes: node1 puppet`, rc 1;
  - a port the firewall drops gives `... SSH to remcmd@node1.example.com failed (exit 255)` after 133 s, because the script sets no SSH ConnectTimeout. The page is not wrong.
- **Lab arrangements:** `192.168.56.36 node1.example.com node1` in the master's /etc/hosts; step 3's editor step done without an editor.
