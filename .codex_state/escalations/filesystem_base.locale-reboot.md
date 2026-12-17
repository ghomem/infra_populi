# RESOLVED (HQ 2026-12-15 (5) item 4; local change #49) — filesystem_base: /etc/default/locale is rewritten after every boot on Ubuntu 24.04 and 26.04

**Resolved 2026-12-17:** HQ ruled a fix under policy B (item 4). The form without a release condition (`links => follow`)
did not pass: Puppet replaces the link with a file. Local change #49 is the fallback HQ named: on Ubuntu 24.04 and later
the setting goes to /etc/locale.conf and /etc/default/locale stays systemd's link. ALL_PASS across a real reboot on
24.04 and 26.04, reviews PASS (local_changes.md #49); documentation_list.md cutover row 24.

**For HQ.** Found by the node installer's foolproofing passes (HQ 2026-12-15 (3) item 6), the first lab runs to reboot a
node between agent runs. Not a regression of the migration: the resource is release-0.9.10's, unchanged
(filesystem_base.pp:28-34, baseline :27-31). filesystem_base is declared by 58 production node statements (through
node_base).

## What was measured (p8lab-inst2404, Ubuntu 24.04.5, installer-built, 2026-12-15; the same on p8lab-inst2604, 26.04.1)
- **After a boot:**
  - `/etc/default/locale -> ../locale.conf` (a link), and `/etc/locale.conf` holds `LANG=C.UTF-8`.
  - The rule is systemd's own, `/usr/lib/tmpfiles.d/debian.conf:15: L+ /etc/default/locale - - - - ../locale.conf`
    (package systemd). It replaces the path with that link at every boot.
- **The first agent run after the boot:**
  `File[/etc/default/locale]/ensure: defined content as '{sha256}26c9d6e9...' (corrective)`, exit 2. The file then
  holds the module's `LANG="en_US.UTF-8"` and `LC_ALL="en_US.UTF-8"`.
- **Effects:**
  - Between a boot and the next agent run, the system locale is C.UTF-8, not the module's en_US.UTF-8. On servers the
    agent service is stopped, so that lasts until the master starts a run.
  - Every first run after a boot reports a corrective change, which an operator (and the Node Configuration page's
    check) sees.
- **Why the lab never showed it:** no harness or behaviour run reboots a node between its agent runs.

## Options
1. **On releases where /etc/default/locale is systemd's tmpfiles link** (Ubuntu 24.04 and later), the class manages
   /etc/locale.conf, the link's target, with the same content and leaves the link alone. That keeps the module's locale
   across boots, with one resource changed per release. It is a policy-B change with a check: the locale after a
   reboot, before any agent run. **Recommended.**
2. **The class adds a tmpfiles override** (/etc/tmpfiles.d/debian.conf without the line, or an `/etc/tmpfiles.d` entry
   for the path) so that systemd no longer replaces the file. This changes systemd's boot behaviour for a file it owns.
3. **A documented limit:** the module's locale holds only after the first agent run following a boot. The Node
   Configuration page already names it as a known open item.
