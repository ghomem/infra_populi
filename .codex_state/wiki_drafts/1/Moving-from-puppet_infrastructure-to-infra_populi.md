# Moving from puppet_infrastructure to infra_populi

You end up with your node files and Hiera data converted to infra_populi's names and checked, ready for an
infra_populi master, and with the one-time steps each kind of machine needs when it moves.

infra_populi is puppet_infrastructure (release 0.9.10) migrated to OpenVox 8 and renamed. The classes keep their
parameters; what else changes is in steps 2 and 4.

## You need

- [ ] A computer with `python3` and `git`.
- [ ] A git checkout of your node files (the node statements, `passwd_common` and Hashman's user lines), and a copy of
      your Hiera data directory. Convert copies, never the files a running master uses.
- [ ] Your own modules that declare infra_populi classes, as checkouts too (they are converted the same way).
- [ ] Every other module your node files use in a release for Puppet 8. (One without, for example
      `npwalker-recursive_file_permissions`: replace its resources first.)

## 1. On your computer: the values

Edit the values, then paste them:

```bash
INFRA=~/infra_populi           # infra_populi's repository (cloned below)
NODES=~/nodes                  # your node files (a git checkout)
HIERA=~/hiera-data             # a copy of your Hiera data directory
```

Then paste:

```bash
[ -d "$INFRA/.git" ] || git clone https://github.com/ghomem/infra_populi.git "$INFRA"
CONVERT="$INFRA/util/convert_consumers.py"
python3 "$CONVERT" convert "$NODES" --dry-run
```

You see each line the conversion would change, then `would change N file(s) or name(s) under ...`.

## 2. On your computer: convert the node files

```bash
python3 "$CONVERT" convert "$NODES"
python3 "$CONVERT" check "$NODES"
git -C "$NODES" status --short
```

You see `changed N file(s) or name(s) under ...`, then `CONVERSION CHECK PASS: 0 leftover(s) under ...`, then the
changed files. Read the changes before you commit them:

```bash
git -C "$NODES" diff
```

Besides the names, the conversion changes:
- `firewall { ... action => ... }` to `jump =>` (firewall 8 has no `action`);
- a declaration of `mysql_server` with the 0.9.10 parameters (a MariaDB server) to `mariadb_server`: in infra_populi,
  `mysql_server` is another class (Oracle MySQL);
- a class named like a node statement gets `_config` added to its name (OpenVox 8 refuses the clash).

Then commit:

```bash
git -C "$NODES" add -A
git -C "$NODES" commit -m "Convert to infra_populi"
```

Do the same for each of your own modules (with its directory in place of `$NODES`).

## 3. On your computer: convert the Hiera data

```bash
python3 "$CONVERT" convert "$HIERA" --quiet
python3 "$CONVERT" check "$HIERA" --quiet
```

`--quiet` prints counts only, never a line: Hiera holds passwords. You see `changed N file(s) or name(s) under ...`,
then `CONVERSION CHECK PASS: 0 leftover(s) under ...`. **A key left under the old name is ignored without a warning**:
the class then takes its default.

Put the converted data on the new master as you put your Hiera data there.

## 4. On your computer: what the conversion does not change

```bash
grep -rln "nginx_proxy_smtp_auth_ppa" "$NODES"
```

You see nothing. A file it lists declares a class that infra_populi no longer has (it worked on Ubuntu 20.04 only):
remove the declaration. On those machines, remove the nginx PPA's apt source by hand.

Also check, outside this module:
- **Monitoring and report tools** that match class names: `puppet_infrastructure::` is now `infra_populi::` in every
  catalog, report and PuppetDB.
- **`filesystem::localdir`** in your Hiera: step 3 changed `/opt/puppet-infrastructure` to `/opt/infra-populi`. Set it
  back to `/opt/puppet-infrastructure` and nothing moves. If you keep the new one, the old directory with its data
  (backups) stays on each machine, and the new one starts empty: move what you need.
- **Hashman's users** live on the old master: move them one by one ([[User management with hashman]], *Move a user to
  another master*).
- **The old master's backups:** puppet_infrastructure's backup of /etc/puppetlabs (puppet_backup) reported success
  even when it wrote nothing. On the old master, list its `puppet::backdir` (usually
  `/opt/puppet-infrastructure/backup/puppet`) to see whether archives exist.

## 5. On each machine, when it moves

Give each machine the OpenVox 8 agent when it moves: with a Puppet 5 agent's facts some catalogs do not compile
(openvpn_server's, for one). [[Node Configuration]] installs it on Ubuntu 24.04 and 26.04 and RHEL 9.

Before its first agent run under the new master, by kind of machine:

**nginx servers** (nginx_base): nginx would read both the old and the new configuration file.

```bash
sudo rm -f /etc/nginx/conf.d/puppet_infrastructure.conf
```

**MySQL servers** (mysql_server, Oracle MySQL): the old file would win over the new one.

```bash
sudo rm -f /etc/mysql/mysql.conf.d/zz-puppet-infrastructure.cnf
```

**VPN gateways** (openvpn_server, network_vpn): the old instance holds the port the new one needs. Move one gateway
first, as a test.

```bash
sudo systemctl disable --now openvpn-server@puppet_infrastructure
sudo mkdir -p /root/old-openvpn && sudo mv /etc/openvpn/server/puppet_infrastructure* /root/old-openvpn/
```

**A machine still on Ubuntu 22.04 or 20.04:** infra_populi was not tested there. Its first run is a dry run; read every
change and every failure it reports before its first real run:

```bash
sudo puppet agent -t --noop
```

Then, on every machine:

```bash
sudo puppet agent -t
```

It ends with `Notice: Applied catalog in ... seconds` and no `Error:` line.

**Classes tested only against stand-ins:** check them on the first real machine of each: user_sysmon (a monitoring
server with Naemon and Thruk), user_samba (a Samba AD domain controller with Zentyal's user scripts),
letsencrypt_certificate (a real issuance, first against Let's Encrypt's staging service).

## If a step stops

- **`CONVERSION CHECK FAIL: N leftover(s)`:** the lines above it name each leftover. Change them by hand (or run
  `convert` again on that directory), then run `check` again.
- **`REFUSED: the target name is the old one`:** `$INFRA` is not infra_populi's repository.
- **The first agent run under the new master fails to compile:** its error names the file and line; the usual causes
  are a module without a Puppet 8 release, or an old-name key or declaration the check missed in a directory you did
  not convert.
