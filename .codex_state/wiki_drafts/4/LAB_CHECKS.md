# Batch 4, part 1: lab checks (HQ 2026-12-25 (3) item 1), 2026-12-26 01:05-01:46 UTC
MariaDB Server, OpenVPN Server and Security Updates come after items 4-9 of HQ 2026-12-26.
Each page ran on a fresh restore; encrypted homes ran on the Desktop page's end state. Logs are in logs/.

| page | examples | blocks run | failed as written | page fixes |
|---|---|---|---|---|
| Basic secure configuration | ssh_strict + ssh_acl + firewall_addon_web: applied; without ssh_strict, per-address rules: applied | 4 of 4 | none | 2 |
| Internal Caching Nameserver | class + addon (lab network 192.168.56.0/24, enp0s8): applied; node-alone include: applied | 4 of 4 | none | 0 |
| MySQL Server | 24.04 form + firewall: applied; mysql_db: applied; 26.04 form: compiled only with the master's 26.04 facts (MySQL not installed on the master) | 7 of 7 | step 2 `ls "$D"`: `Permission denied` on extra_files/ssl | 2 |
| Synchronization | passwd_backups on node1: applied; backup server statement (sync + backup_rsnapshot) on the master: applied | 8 of 8 | step 6: `rsync: [Receiver] Failed to exec ssh: Permission denied (13)` (rc 12) | 2 |
| Desktop Configuration | Kubuntu form on desk1 (the lab's kubuntu kind): applied; GNOME form: compiled only | 2 of 2, plus the Node page's steps 1-5 | Node step 5 right after the reboot: `Run of Puppet configuration client already in progress; skipping`; step 4 on Kubuntu: `/usr/bin/dconf: No such file or directory` | 2 |
| User management with hashman and encrypted homes | the user_desktop line: applied (user1, user2) | 12 of 12, including the start-again block | none | 3 |

**Page fixes (old -> new):**
- **Basic:**
  - step 4 also prints `/etc/ssh/sshd_config line 33: Deprecated option UsePrivilegeSeparation` (written by
    ssh_secure.pp:88);
  - `filesystem_security => false` stops the restriction, but an already restricted command keeps root:sudo 0750 until
    its mode is given back.
- **MySQL:**
  - step 2 `ls "$D"` -> `sudo ls "$D"` (re-run: the three file names);
  - a client without TLS: mysql_db's users (REQUIRE SSL) get `ERROR 1045 (28000)`, and only accounts without REQUIRE
    SSL get `ERROR 3159`. The page says both.
- **Synchronization:**
  - "ends with `INFO action success`" -> "shows";
  - step 6 gives /usr/bin/ssh back root:root 0755 before the copy (`sudo chown root:root /usr/bin/ssh; sudo chmod 0755
    /usr/bin/ssh`), because node_base's earlier runs left it root:sudo 0750 and `filesystem_security => false` only stops
    managing it (node_base.pp:134). Re-run: clean. **For HQ:** the alternative is a class change (false gives the modes
    back); not made.
- **Desktop:**
  - step 3: right after the reboot the agent service makes its own run (about 52 s after boot), so step 5 may print
    `already in progress; skipping`: wait, run again;
  - step 4: on Kubuntu the last three lines are `/usr/bin/dconf: No such file or directory`.
- **Encrypted homes:**
  - steps 2 and 5 "ends with" -> "shows";
  - step 7 also shows `INFO action success for user user1` before the two lines;
  - "If a step stops" gains step 6's failure symptom (`Error: Unwrapping passphrase failed [-5]`): press Ctrl-C (the
    password stays the temporary one, measured; Ctrl-C itself not tried) and start the desktop side again.

**Measured beyond the blocks:**
- An encrypted home mounts at login and unmounts at logout.
- `reset` without the old password is refused (`ERROR we have ecryptfs info but did not get the old password`).
- The rsnapshot Restore path is `daily.0/node1/home/backups/in/node1.example.com/F`.
- Two duplicate declarations, as the pages say.
- The nameserver's REFUSED shown with a /32 variant.

**HELD:** the Node page with BASE=node_base_desktop was not exercised on its own; the Desktop page's order was followed.

**Lab notes:**
- The first agent run after a restore once met the master still starting (`Connection refused` at pluginsync); the
  second run was clean.
- `revert_node.sh --node kubuntu` started p8lab-cache2 itself (`cache_started: true`): the cache auto-start again.
- The installer's stale-lock handling (#52 and A.1) moved aside a lock that the agent's own pty driver had left.

## Part 2: MariaDB Server, Security Updates, OpenVPN Server, VPN tests 7-9 (2026-12-26 07:07-07:33 UTC)
- Snapshots: master P8LAB_INST2604_PAGES_v3 (main at 87f48783), node1 P8LAB_INST2404_PAGES_v1 (bin/restore3.sh).
- Restores: one fresh restore per page. The OpenVPN page and tests 7-9 shared one restore, and a final restore at
  07:33 left both machines running.
- Logs are in logs2/. Throwaway database passwords and the step-6 hashes are in secret2/ (0700); they never reached a
  log.

| page | examples | blocks run | failed as written | page fixes |
|---|---|---|---|---|
| MariaDB Server | root_pw in common.yaml, `include`, the class with app1/report1 and their hashes, the firewall line: applied; own-certificate form (`generate_certificates => false` + 3 lab test files): applied; missing rw_hash: compiled only (the error is a compile error) | 8 of 8 | none | 0 |
| Security Updates | node-prefixed Hiera key + `relevant_updates_no_kernel => true`: applied; `relevant_updates_method => 0`: applied, then compiled to list its resources | 4 of 5; the RHEL block was not run (no RHEL machine in this lab) | "To see that list": `cat: /var/lib/apt-check-updates/list: No such file or directory` (rc 1) | 4 |
| OpenVPN Server | step 3 applied with the suite's stand-in (below); reboot of step 4 done | 7 of 7 | none | 0 (tests 7-9 are reported, not written into the page) |

### MariaDB Server (07:07-07:12)
- **Steps 1-9:** as written. The values block used PROJECT=pages (the lab's), and the editor steps were done
  non-interactively with the page's lines.
  - Step 4: `Notice: Applied catalog in 47.94 seconds`, no Error.
  - Step 5: `1`, `tls=connected plain=refused`.
  - Step 6, under a pty driver, once per user: the prompt, then one 43-character line (the hash; masked in the logs).
  - Step 9: `Applied catalog`, then `app1@%`.
  - Also checked:
    - report1 the same way: `report1@%`;
    - a wrong password: `ERROR 1045 (28000): Access denied for user 'app1'@'localhost' (using password: YES)`, as
      "If a step stops" says;
    - the grants: app1 ALL ... REQUIRE SSL WITH GRANT OPTION; report1 SELECT, SHOW VIEW ... REQUIRE SSL.
- **Keep in mind, as written:**
  - server-key.pem is `root:mysql 640` with the generated certificate. The mysql user can read it; nobody cannot.
  - In the own-certificate form it is again `root:mysql 640`, the server presents the given certificate (subject
    `CN = node1.example.com`, issuer `CN = P8 lab test DB CA`, TLSv1.3 after a restart), and `tls=connected`.
  - The data directory is `/var/lib/mysql/` (24.04; 26.04 not exercised here).
- **If a step stops:** with rw_hash left out, the compile shows `Error: Please provide a value for the 'rw_hash' variable,
  ...`, as the page says.
- **For HQ (code, not page): the own key's content goes into the run's output and the master's stored report.**
  - The first run after switching to `generate_certificates => false` printed a content diff for
    `File[/etc/mysql/certificates//server-key.pem]` (`--- /etc/mysql/certificates/server-key.pem ...`).
  - Counted, not read: 2 lines naming `PRIVATE KEY` in that run's output, and 2 in the master's stored report
    (`reports = store`, reports/node1/202612260712.yaml).
  - The cause: the key's file resource (mariadb_server.pp, the `else` branch) has a `source` and no `show_diff => false`,
    and `puppet agent -t` shows diffs.
  - The same pattern may apply to other key files served from extra_files (not checked).

### Security Updates (07:13-07:20)
- **Lab arrangement:** node1's snapshot predates #55, and its surface script still listed libssl1.1. One agent run
  first gave it this master's scripts (`content changed` on apt-update-surface.sh; the list now names `libssl3t64`), as
  a node registered against main at 87f48783 has them.
- **Surface update:** rc 0, one line per package, e.g. `package libssl3t64 3.0.13-0ubuntu3.18 has no update available
  (or was already updated)`, `package vim updated to version 2:9.1.0016-1ubuntu7.22`, `package multitail not
  installed`. A package that was updated also printed needrestart's six lines (`Running kernel seems to be
  up-to-date.`, `No services need to be restarted.`, ...).
- **The list:** fails as written on a node whose nightly job has not run yet:
  `cat: /var/lib/apt-check-updates/list: No such file or directory`.
  - `apt-update-relevant.sh` then prints the same cat error and exits 0, doing nothing.
  - `apt-check-updates.sh High`: rc 0 in 17 s (measured; the page said "several minutes"), and wrote the list.
  - Re-run: `cat` shows `passwd`, `login`; the relevant update prints needrestart's lines, then `package passwd updated
    to version 1:4.13+dfsg1-4ubuntu3.4`, `package login ... has no update available ...`.
- **Choose what counts:**
  - `node1::filesystem_apt::prio_threshold: 'Medium'` in common.yaml: `command changed '...apt-check-updates.sh High' to
    '...apt-check-updates.sh Medium'`. The prefix is the certname (`$clientcert`), which is node1 here.
  - `relevant_updates_no_kernel => true`: `NO_KERNEL="1"` in apt-check-updates.sh.
  - root's crontab: `0 0 * * * ... apt-check-updates.sh` (00:00).
- **Keep in mind:**
  - **Default surface list:** `libssl3t64` on 24.04, as written.
  - **`relevant_updates_method => 0` on a machine that had the job:** `Cron[apt_check_updates]/ensure: removed`, and
    root's crontab is empty. The second run: no change.
  - **What stays:** apt-check-updates.sh and get-relevant-updates-list (no longer managed, not removed).
  - **apt-update-relevant.sh is still installed and managed with method 0.** The compiled catalog holds
    `File[/opt/infra-populi/bin/apt-update-relevant.sh]` and `File[/var/lib/apt-check-updates]`, and no
    apt-check-updates.sh. The page's "installs no relevant-updates scripts" was wrong.
- **Not checked:** the RHEL block and the RHEL lines (no RHEL machine here). The desktops' 02:00 job was read from
  code only (node_base_desktop.pp: cron hour '02', minute '00').
- **Page fixes (old -> new):**
  1. After the surface-update line list, added: "A package that is updated also shows needrestart's lines before its own
     (`Running kernel seems to be up-to-date.`, `No services need to be restarted.`, ...)."
  2. "To see that list:" -> "To see that list (it is there after the first night, or once you make it now, below):"
     (re-run after making it: the two package names).
  3. "To make the list again now (it takes several minutes):" -> "To make the list now (it downloads Ubuntu's OVAL data
     first):". The estimate was wrong; 17 s measured.
  4. The method-0 line -> "installs no nightly job and none of the scripts that make the list (`apt-check-updates.sh`);
     a machine that had the job loses it at its next agent run, and keeps the scripts it had."

### OpenVPN Server (07:23-07:32)
**Lab arrangements**, all from the behaviour suite. node1 has no spare interface, and the master is the VPN client:
- **Step 3: the suite's stand-in instead of `$facts['networking']['primary']`.** The node fixture p8test_dhcp_primary's
  two resources come first. Then `network_dhcp { iface => 'p8test0' }` and network_vpn with `wan_iface => 'p8test0'` and
  fixtures/params/network_vpn.json's network (198.51.100.1/.0/.255, pool .101-.200). The page's firewall line is
  unchanged.
- **Hiera for the stand-in.** master_fixtures.sh's two keys, `infra_populi::openvpn_server::local_interface: 'p8test0'`
  and `infra_populi::openvpn_server::local: '203.0.113.50'`, went into common.yaml.
  - network_vpn passes neither, and node1's `networking.ip` is the NAT's 10.0.2.15. Without the keys the server would
    listen there.
  - `local_interface` must name a declared Network_config.
- **Before applying, the compiled catalog was checked.** Network_config: p8test0 (dhcp), lo, lo:0 and br0 (static
  198.51.100.1, bridge_ports lo:0). Nothing for enp0s8 and no default route.
  - After the run: enp0s8 and both default routes unchanged.
- **Step 4's reboot:** the suite's boot unit p8test-primary.service (network_vpn.yml) was installed first, so the
  stand-in is there at boot.
- **The VPN account:** the suite's p8vpnuser, made with useradd and chpasswd and its fixture password.
- **The client machine (the master):**
  - `apt-get install openvpn` (2.7.0-1ubuntu1.4);
  - `~/ca.crt` copied from `~/openvpn-ca/ca.crt`;
  - `ip route replace 203.0.113.50/32 via 192.168.56.36`;
  - step 6's VPNNAME = 203.0.113.50 (no DNS name for the gateway here). Step 1 kept vpn.example.com for the
    certificates.

**Results:**
- **Step 2:** `ca.crt dh2048.pem server.crt server.key` (dhparam took about 30 s, inside 07:23:57-07:24:36).
- **Step 4:** `Notice: Applied catalog in 81.08 seconds`, no Error. Node1 booted at 07:27:40.
- **Step 5:** `enabled`, `active`, `203.0.113.50:1194`.
- **Keep in mind:**
  - server.key is `root:root 600`;
  - the server's OpenVPN is 2.6.19;
  - it listens on the one address only (here the Hiera `local`, not `networking.ip`; see above).
- **Step 6:** asks `Enter Auth Username:` and `Enter Auth Password:` (2.7 adds `(press TAB for no echo)`), then
  `Initialization Sequence Completed`. 20 pings to 198.51.100.1 with 0% loss; Ctrl-C disconnects (exit 0).
  - The 2.7.0 client also prints `DEPRECATED OPTION: "--allow-compression yes" has been removed. We will use "asym"
    mode instead.`
- **If a step stops:** a wrong password gives `AUTH: Received control message: AUTH_FAILED`, as the page says.
- **Lab side effect (not a page defect):** the page's client accepts the pushed `redirect-gateway`. Because the lab
  reaches 203.0.113.50 by a /32 route instead of the default gateway, the client's exit added `default via
  192.168.56.36 dev enp0s8` and deleted the /32 route on the master.
  - Both were put back by hand (logs2/vpn_route_fix.log). Tests 8-9 used the suite's client configs, which filter
    redirect-gateway.
- **Not tested:** client isolation (it needs two simultaneous clients; the suite checks it).
- **HELD / for HQ:** the page's line "With OpenVPN 2.6 the server receives compressed data but sends uncompressed data"
  holds for 2.6 clients only.
  - With the 26.04 client (2.7.0), neither direction is compressed: step 6 measured 1141 / 1237 bytes per packet.
  - Not edited (tests 7-9 below).

### VPN tests 7-9 (2026-12-26, HQ; no code change)
**The setup:**
- **Gateway:** node1 (Ubuntu 24.04, OpenVPN 2.6.19), network_vpn as in the OpenVPN page with the stand-in above.
- **Client:** the master (Ubuntu 26.04, OpenVPN 2.7.0). No 2.6 client was available in this lab, so "today's clients"
  are represented by a 2.7.0 client with `comp-lzo`.
- **The key:** in `/etc/puppetlabs/code/environments/production/data/common.yaml`. The OpenVPN page has no Hiera key of
  its own; that is the file the batch's pages use for theirs (MariaDB's root_pw).
- **The measure:** the suite's (20 pings, 1200-byte zero payload, to the server side's address 198.51.100.1, from the
  client), counted on the client's UDP 1194 to and from 203.0.113.50.
  - client OUTPUT = what the server receives; client INPUT = what the server sends;
  - under 600 bytes per packet = compressed;
  - the suite counts on the node; the counts are the same flows.
- **Tests 8-9 client configs:** the suite's verbatim (the network_vpn.yml client: comp-lzo + allow-compression yes;
  the openvpn_server.yml nocomp client: no compression line), ca from the master.

| test | setup | command | result (verbatim) |
|---|---|---|---|
| 7 without the key | no compression key; compile node1 | `sudo /opt/puppetlabs/bin/puppet catalog compile node1 --environment production --render-as json` | `Class[Infra_populi::Openvpn_server] compression='comp-lzo'`; `Openvpn::Server[infra_populi] compression='comp-lzo' local='203.0.113.50'`; the catalog holds the file's content: `File[/etc/openvpn/server/infra_populi.conf] rendered lines: ['comp-lzo', 'local 203.0.113.50', 'cipher AES-256-CBC', 'data-ciphers AES-256-GCM:AES-128-GCM:CHACHA20-POLY1305:AES-256-CBC']` |
| 7 with the key | `infra_populi::openvpn_server::compression: 'compress migrate'` in common.yaml; compile node1 | the same | **passes**: `Class[Infra_populi::Openvpn_server] compression='compress migrate'`; `Openvpn::Server[infra_populi] compression='compress migrate'`; rendered lines `['compress migrate', 'local 203.0.113.50', ...]`. Automatic parameter lookup reaches openvpn_server through network_vpn's resource-style declaration |
| 8 (server) | the key again; `sudo puppet agent -t` on node1 | agent run | `-comp-lzo` / `+compress migrate`; `Service[openvpn-server@infra_populi]: Triggered 'refresh' from 1 event`; `Applied catalog in 10.02 seconds`; the server's start-up has no compression warning (with comp-lzo it logs `Note: '--allow-compression' is not set to 'no', disabling data channel offload.` and `Consider using the '--compress migrate' option.`) |
| 8a | server `compress migrate`; client with `comp-lzo` + `allow-compression yes` | `sudo openvpn --config /run/p8vpn/client.conf`; `ping -c 20 -i 0.2 -s 1200 -p 00 -W 2 198.51.100.1` | client: `PUSH_REPLY,...,compress stub-v2,...`, `Initialization Sequence Completed`, `Data Channel: cipher 'AES-256-GCM', peer-id: 0, compression: 'stubv2'`; `20 packets transmitted, 20 received, 0% packet loss`; server receives: uncompressed (1186 bytes per packet; 22 packets, 26096 bytes); server sends: uncompressed (1186 bytes per packet; 22 packets, 26096 bytes). Server log: `peer info: IV_LZO=1`, `peer info: IV_COMP_STUBv2=1`, `Note: 'compress migrate' detected remote peer with compression enabled.`, `SENT CONTROL [p8vpnuser]: 'PUSH_REPLY,...,compress stub-v2,...'`, `Data Channel: cipher 'AES-256-GCM', peer-id: 0` |
| 8b | server `compress migrate`; client without any compression line | `sudo openvpn --config /run/p8vpnnc/client.conf`; the same ping | client: `PUSH_REPLY,...` (no compress option), `Initialization Sequence Completed`, `Data Channel: cipher 'AES-256-GCM', peer-id: 1`; `20 packets transmitted, 20 received, 0% packet loss`; server receives: uncompressed (1140 bytes per packet; 23 packets, 26238 bytes); server sends: uncompressed (1236 bytes per packet; 21 packets, 25974 bytes). Server log: `peer info: IV_LZO_STUB=1`, `IV_COMP_STUB=1`, `IV_COMP_STUBv2=1`, PUSH_REPLY without compress, `Data Channel: cipher 'AES-256-GCM', peer-id: 0` |
| 9 | key removed; `sudo puppet agent -t` on node1 (`-compress migrate` / `+comp-lzo`, refresh, `Applied catalog in 7.71 seconds`); client without any compression line | `sudo openvpn --config /run/p8vpnnc/client.conf`; the same ping | **connects, but no traffic passes**: client `Initialization Sequence Completed`, `Data Channel: cipher 'AES-256-GCM', peer-id: 0`; `20 packets transmitted, 0 received, +14 errors, 100% packet loss`; counters: server receives 96 bytes per packet (23 packets, 2218 bytes), server sends 123 bytes per packet (3 packets, 369 bytes): the 1228-byte pings never entered the tunnel (no ARP answer for 198.51.100.1), so these are small packets, not compression. Server log: `peer info: IV_LZO_STUB=1`, PUSH_REPLY without compress, `Data Channel: cipher 'AES-256-GCM', peer-id: 0, compression: 'lzo'`, then 29 `Bad LZO decompression header byte: 51` / `... 255` lines from 07:31:44 to 07:32:07 |
| reference (the page's step 6) | server `comp-lzo` (default); the page's client (`comp-lzo` + `allow-compression yes`) | `sudo openvpn --config ~/vpn.conf`; the same ping | `Initialization Sequence Completed`, `Data Channel: cipher 'AES-256-GCM', peer-id: 0, compression: 'lzo'`; 0% loss; server receives: uncompressed (1141 bytes per packet); server sends: uncompressed (1237 bytes per packet). Server log: `peer info: IV_LZO=1`, `Data Channel: ... compression: 'lzo'` |

**What the measurements say (for row 6 and the page's text; nothing edited):**
- **7 passes:** the Hiera key reaches a network_vpn gateway's server config.
- **With `compress migrate`, both clients connect and pass traffic:** a comp-lzo client (it is pushed `compress
  stub-v2`) and a client without compression. Nothing is compressed either way.
- **The server keeping `comp-lzo` while a client drops it (row 6 as written today) does not work:** the client connects,
  then every packet fails with `Bad LZO decompression header byte` on the server, and 100% of the pings are lost (test
  9, 2.6.19 server, 2.7.0 client).
- **A 2.7 client with `comp-lzo` compresses nothing either:** `allow-compression yes` is "removed", turned into "asym".
