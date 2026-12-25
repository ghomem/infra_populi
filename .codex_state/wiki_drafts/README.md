# Wiki drafts for HQ (HQ 2026-12-25 (2))
Copies of each batch's pages as committed in the local wiki (~/work/infra_populi.wiki, not pushed), so HQ can load them
for Salatiel's review. Removed once the pages are in the wiki. Each batch's short report is below. Common to every
batch so far:
- **Drafting only.** No lab was used for the drafts. Every claim was checked against the code at the time (file:line).
  "What you see" lines come from reviewed Phase 3 sets, committed results, rehearsal records, or the code's own
  messages.
- **Not yet done** (HQ: after C and before D, in lab time): compile every Puppet example on the lab master (apply once
  where it matches no reviewed run), and run every bash block as written. Until then no page of batches 1-4 is called
  done. Every bash block passes `bash -n`.

## Batch 1 (wiki 9c6d849; Hashman web page corrected after C, ffde06d)
Pages: User management with hashman; Hashman web configuration; Launching agent runs from the puppet master using SSH
(old name kept: the Node page links to it); Moving from puppet_infrastructure to infra_populi (new).
- **Checked:** pp_auth.py's commands and log format, interface.py, user_base.pp, ssh_secure.pp, user_sudoer.pp;
  hashman_web.pp, ssl_base.pp's file names, the installer's enable_class, master_fixtures.sh's PKI recipe;
  firewall_secure.pp, install-puppet-node.sh, interface.py's unexpirepw; convert_consumers.py's messages, the rename
  table and cutover rows 7, 9, 11, 12, 18, 25-27, 29.
- **Run as written in C (lab):** the Hashman web page's test-certificate block, follow-up 1 and the title check (after
  its fix). The other 42 bash blocks are not run yet.
- **Puppet examples:**
  - The hashman_web include and its letsencrypt and logo variants match reviewed runs.
  - The user_sudoer line, the non-sudo `infra_populi::user` line and the remote-command sudoers rule each need one
    apply.
- **Shipped:** util/run-puppet-agent.sh, with tests (32b69744).
- **Script note:**
  - User management: 6 blocks to add a user; an onboard wrapper would remove 2.
  - Hashman web: 4-5 blocks; a certificate helper would remove the 13 test-CA commands.
  - Launching agent runs: 5 setup blocks; a `--setup` mode would remove 2.
  - Moving: 12 blocks; a script gains little, since the steps depend on the class.
- **Unverified:**
  - convert_consumers.py lives in the engine's directory, and the page uses that path.
  - A non-sudo user's `ssh_in` group needs one apply.
  - Hashman export/import between an old and a new Hashman has never been run.
  - Moving a machine that still has a Puppet 5 agent has no tested procedure.
  - The VPN instance paths come from the baseline only.

## Batch 2 (wiki 1e1d5ef)
Pages: Home; Why this module; Feature list; Classes (generated); Hiera reference (generated); Ubuntu 26.04.
- **Generated pages:**
  - `.codex_state/tools/wiki_pages.py classes` and `hiera`, with tests (32b69744).
  - Classes.md was regenerated after the approval report was refreshed (c422227b), with no difference.
- **Checked:**
  - The installers' headers (supported releases).
  - node_base's includes; the Puppetfile and the behaviour suite.
  - The 26.04 page: cutover rows 16, 17, 21 and 22, and the rust-coreutils note.
- **Not run:** the 3 bash blocks on the Ubuntu 26.04 page.
- **Puppet examples:** none.
- **Script note:** no procedures.
- **Open:**
  - The Hiera page's "required" is the code's view; some keys are read on one branch only (the legend does not say so
    yet).
  - The 26.04 page's empty 61-apt.rules comes from the lab baselines, not from an operator's machine.

## Batch 3 (wiki 3f63b4f)
Pages: NGINX Static server; NGINX Frontend; SSL for NGINX (with the merged example); Let's Encrypt certificates;
Docker container behind NGINX Frontend.
- **Checked:** the five classes' and defines' parameters and `fail()` texts; ssl_base's file names and modes; the
  reviewed checks' outputs; documentation item 5 (the 26.04 second run).
- **Puppet examples:**
  - Five match reviewed runs: nginx_static default, nginx_frontend default, nginx_frontend_domain default,
    nginx_static_domain default, letsencrypt_base default.
  - Five need one apply: the second static domain, the merged SSL example, the frontend with a Let's Encrypt
    certificate, the docker composition, and the registry token with docker_network.
  - letsencrypt_certificate cannot be applied in the lab: issuance is still a stand-in (cutover row 8).
- **Not run:** all 28 bash blocks.
- **Script note:**
  - 5 blocks per class page. A helper that adds a block to a node statement would remove the editor step.
  - SSL: a certificate-install helper would remove 4 commands.
  - Let's Encrypt: 7 blocks, mostly once.
- **Unverified:**
  - Puppet's own error texts.
  - `-partial_chain` in the SSL check.
  - `certbot delete` after removing a declaration.
  - Certificate issuance itself.

## Batch 4 (wiki fb6226e)
Pages: Basic secure configuration; Internal Caching Nameserver Declaration; MariaDB Server; MySQL Server; OpenVPN
Server; Synchronization of local and remote directories; Desktop Configuration with Puppet; User management with
hashman and encrypted homes; Security Updates.
- **Checked:**
  - Each class's parameters and messages, and the reviewed checks' outputs.
  - Cutover rows 21, 22 and 23 and the mysql_native_password note.
  - OpenVPN items 3 and 6 and rows 1 and 9; row 16 for desktops; documentation item 4.
  - The ecryptfs re-wrap in setpw (dbutils.py.erb:634-664). The old page's claim that a reset breaks the home is
    wrong; the page now says what the code does.
- **Puppet examples:**
  - Matching reviewed runs: caching_nameserver and its addon; the MariaDB class with users; mysql_server on 24.04
    (`version '8.0'`) and on 26.04 (no version); mysql_db; network_vpn; the desktop's log_target example; the
    user_desktop line's shape.
  - Every other example needs one apply.
- **Not run:** all 57 bash blocks.
- **Script note:**
  - MariaDB: a hash helper would replace step 6.
  - MySQL: a certificate helper would replace step 2.
  - OpenVPN: a CA script would remove 12 commands, and a client-config generator step 6.
  - Sync: a backups-user setup would remove 3 blocks.
  - Encrypted homes: 12 blocks; a helper could merge 2 of them.
  - The others: none.
- **Found, for HQ:**
  1. **The Node page with `BASE=node_base_desktop` writes a class that cannot compile.** `log_target` is required, and
     the master's template has no key for it, so a desktop's first agent run fails. The Desktop page says to set it
     first; the Node page does not.
  2. **OpenVPN:** documentation row 6 says clients drop compression, but network_vpn cannot pass `compression`, so the
     server keeps comp-lzo. The page shows the reviewed client configuration.
  3. **filesystem_apt (code findings, nothing changed):**
     - with `relevant_updates_method => 0`, the nightly cron still calls apt-check-updates.sh, which is not installed;
     - the default surface list names libssl1.1, so on 24.04 and 26.04 the surface update never updates OpenSSL's
       library.
  4. **Keys readable by any user (in the code; the pages say so):** the MariaDB server key is 0644 (a reviewed check),
     and the OpenVPN server.key is 0644.
