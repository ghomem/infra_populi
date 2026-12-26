# Basic secure configuration

You end up with a server node whose SSH and firewall are set the way you choose: SSH open to everyone with rate limits
(the default), or only to the addresses you list, plus any web ports you open.

Every node statement that [[Node Configuration]] writes already has `include infra_populi::node_base`, with the
defaults: SSH by key only, no root login, the firewall dropping everything but ICMP and SSH, SSH rate-limited per address.
This page changes those defaults.

## You need

- [ ] A node registered with [[Node Configuration]], and a terminal on the master (your account, with sudo).
- [ ] **The address you administer from.** If you restrict SSH and that address is not in the list, the next agent run
      locks you out of the node. The master's answers put addresses in `firewall_whitelist`; those are always let in.

## 1. On the master: the values

Edit the values, then paste them in the master's terminal:

```bash
NODENAME=node1        # the node's name
PROJECT=project1      # the directory of its node statement (Node Configuration, step 1)
```

## 2. On the master: change node_base in the node statement

```bash
sudo -u deployment nano "/home/deployment/nodes/$PROJECT/$NODENAME.pp"
```

Replace the line `include infra_populi::node_base` with these lines, with your addresses:

```puppet
  class { 'infra_populi::node_base':
    ssh_strict => true,
    ssh_acl    => ['203.0.113.7', '198.51.100.0/24'],
  }
```

`ssh_strict => true` lets in only the addresses of `ssh_acl` and of the master's `firewall_whitelist`; everyone else's
SSH connections are dropped. Leave `ssh_strict` out to keep SSH open to everyone, rate-limited, with the listed
addresses exempt from the limits.

To open the web ports to everyone, also add, after the `}`:

```puppet
  include infra_populi::firewall_addon_web
```

To open them only to some addresses, add instead (one pair of lines per address):

```puppet
  firewall { '1000 accept http 192.0.2.10':  proto => 'tcp', dport => 80,  source => '192.0.2.10', jump => 'accept' }
  firewall { '1001 accept https 192.0.2.10': proto => 'tcp', dport => 443, source => '192.0.2.10', jump => 'accept' }
```

Save and close the editor.

## 3. On the node: run the agent

```bash
sudo puppet agent -t
```

It ends with `Notice: Applied catalog in ... seconds` and no `Error:` line.

## 4. On the node: check

```bash
sudo iptables -S | grep -E '^-P INPUT '
sudo iptables -S INPUT | grep -c '110 SSH' | sed 's/^/rate-limit rules: /'
sudo sshd -T | grep -E '^passwordauthentication '
sudo sshd -T | grep -E '^permitrootlogin '
```

You see `-P INPUT DROP`, then `rate-limit rules: 0` with `ssh_strict => true` (`rate-limit rules: 1` without it), then
`passwordauthentication no` and `permitrootlogin no`. Before each of the last two, `sshd -T` prints
`/etc/ssh/sshd_config line 33: Deprecated option UsePrivilegeSeparation`: the class writes that option, and sshd
ignores it.

## Keep in mind

- SSH lets in only members of the groups `sudo` (`wheel` on RHEL), `naemon` and `ssh_in`. A user without sudo needs
  `ssh_in` (see [[User management with hashman]]).
- An idle SSH session is closed after 4 hours (`client_alive_interval` of `infra_populi::ssh_secure`).
- The node offers one SSH key exchange, `diffie-hellman-group-exchange-sha256`. A recent OpenSSH client says so on
  every connection: `WARNING: connection is not using a post-quantum key exchange algorithm.` It still connects.
- Without `ssh_strict`, one address may hold 8 SSH connections at a time and open 14 new ones a minute; beyond that
  its new connections are dropped. All addresses together are limited too (the rule's `20/min`). The addresses of
  `ssh_acl` and `firewall_whitelist` are exempt.
- The firewall removes every rule Puppet did not declare at each agent run (`firewall_strict_purge`). A service that adds
  its own rules (Docker) needs `firewall_strict_purge => false` with its rules' names in `firewall_ignore_patterns`.
- node_base removes the packages `cloud-init`, `supervisor` and `unattended-upgrades`, and restricts `wget`, `curl`,
  `ssh`, `scp` and the other commands of `filesystem::restricted_cmds` (Hiera) to the `sudo` group (`wheel` on RHEL).
  `filesystem_security => false` stops that restriction for the node, but a command it already restricted keeps its
  `root:sudo 0750` until you give it back its mode (e.g. `sudo chown root:root /usr/bin/ssh; sudo chmod 0755
  /usr/bin/ssh`).

## If a step stops

- **You are locked out after the agent run:** your address was not in `ssh_acl` or `firewall_whitelist`. Log in on the
  node's console (your provider's), add the address in the node statement, and run the agent there.
- **`Duplicate declaration`:** the node statement declares node_base twice (the old `include` line is still there).
  Keep only the `class { ... }` block.

## Parameters

`infra_populi::node_base` (class). Its other parameters are passed through to the classes it declares.

| parameter | default | what it does |
|---|---|---|
| `ssh_strict` | `false` | `true`: SSH only from `ssh_acl` and `firewall_whitelist`; `false`: from everyone, rate-limited |
| `ssh_acl` | `[]` | addresses or networks always let in by SSH, with the master's `firewall_whitelist` |
| `ssh_port` | `22` | sshd's port, and the firewall's SSH rules follow it |
| `password_authentication` | `false` | `true`: SSH also accepts passwords |
| `ssh_allow_root_login` | `false` | `true`: root may log in by SSH |
| `host_keys`, `kex_algorithm`, `ciphers`, `macs` | the ed25519, ecdsa and rsa host keys; `diffie-hellman-group-exchange-sha256`; AES-GCM and AES-CTR; SHA-2 MACs | sshd's algorithms |
| `firewall_strict_purge` | `true` | `false`: rules Puppet did not declare are kept, if their name matches `firewall_ignore_patterns` |
| `firewall_ignore_patterns` | `[]` | names of rules to keep (with `firewall_strict_purge => false`) |
| `firewall_secure_extra` | `false` | `true`: the extended firewall (`anti_ddos`, `ip_filter`, `country_whitelist`, `ip_whitelist`, `ip_blacklist`, `service_list`, `internal_forward`, ...) in place of the basic one |
| `filesystem_security` | `true` | `false`: the commands of `filesystem::restricted_cmds` are not restricted |
| `nameservers` | `[]` | DNS servers written to `/etc/resolv.conf`; empty: the resolver is left alone |
| `custom_ntp`, `ntp_servers` | `false`, `[]` | `true` with a list: these NTP servers instead of Hiera's `ntp::servers` |
| `run_puppet_on_boot` | `false` | `true`: an agent run at every boot |
| `apt_surface_list`, `relevant_updates_method`, `relevant_updates_no_kernel` | `[]`, `2`, `false` | the security update scripts: see [[Security Updates]] |
| `customize_syslog_mode`, `syslog_mode` | `false`, `'u=rw,g=r,o='` | `true`: that mode on /var/log/syslog |
| `server_ppa` | `'none'` | not used by the class |
