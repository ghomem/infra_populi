# Desktop Configuration with Puppet

You end up with an Ubuntu (GNOME) or Kubuntu (KDE) desktop managed by Puppet: SSH by key only, the firewall, its logs
sent to your log server, a screen lock after 5 minutes, relevant security updates every night, and an agent that runs
on its own.

## You need

- [ ] A master built with [[Puppet Master Configuration]], and a terminal on it (your account, with sudo).
- [ ] A log server ([[Rsyslog Centralized Logging]]): every desktop sends its logs there, and the class needs its name.
- [ ] A desktop with Ubuntu 24.04 or 26.04 (or Kubuntu), a user with sudo on it, and internet over HTTPS.

## 1. On the master: declare the desktop

Do step 1 of [[Node Configuration]] with `BASE=node_base_desktop`. Keep that terminal: its values are set.

## 2. On the master: give the desktop its log server

```bash
sudo -u deployment nano "/home/deployment/nodes/$PROJECT/$NODENAME.pp"
```

Replace the line `include infra_populi::node_base_desktop` with these lines, with your log server's name and address:

```puppet
  class { 'infra_populi::node_base_desktop':
    log_target              => 'logs.example.com',
    log_target_ip           => '192.0.2.10',
    manage_gnome_screenlock => true,
  }
```

On Kubuntu, leave `manage_gnome_screenlock` out: the KDE screen lock is set per user (see *Users*).

Save and close the editor. **Do this before step 3:** without `log_target`, the desktop's first agent run fails.

## 3. Register the desktop

Do steps 2 to 5 of [[Node Configuration]], with the desktop's command of step 2 (`--desktop`). Right after the
reboot of step 4 the agent service makes its own run (about a minute): if step 5 shows `Run of Puppet configuration
client already in progress; skipping`, wait a minute and run it again.

## 4. On the desktop: check

```bash
systemctl is-enabled puppet; systemctl is-active puppet
grep -oE '^\*\.\*[[:space:]]+@@[^ ;]+' /etc/rsyslog.d/40-forward.conf | sed -E 's/[[:space:]]+/ /'
for k in /org/gnome/desktop/session/idle-delay /org/gnome/desktop/screensaver/lock-enabled /org/gnome/desktop/screensaver/lock-delay; do
  DCONF_PROFILE=user /usr/bin/dconf read "$k"
done
```

You see `enabled` and `active` (the agent runs on its own), then `*.* @@logs.example.com:6514`, then, on GNOME,
`uint32 300`, `true` and `uint32 0`: the session locks after 300 seconds idle, at once. On Kubuntu, which has no
dconf, the last three lines are `/usr/bin/dconf: No such file or directory`.

## Users

Declare the desktop's users in its node statement or in `passwd_common`:

- with an encrypted home: [[User management with hashman and encrypted homes]];
- otherwise: [[User management with hashman]], with `infra_populi::user_desktop` (or `infra_populi::user_desktop_sudoer`
  for sudo) in place of `infra_populi::user`.

Each `user_desktop` user also gets the KDE screen lock (5 minutes, no grace), applied by an agent run while the user is
logged in. For a local user that no `user_desktop` declares, add `screenlock_users => ['user1'],` to the class of step 2.
Never list there a user that `user_desktop` declares: the compile fails with `Duplicate declaration`.

## Keep in mind

- The class removes `unattended-upgrades`, `cloud-init` and `supervisor`. Instead, a cron job installs the relevant
  security updates every night at 02:00 (see [[Security Updates]]).
- GNOME's dconf profile, `/etc/dconf/profile/user`, is the class's: other dconf settings of the machine's own go in
  `/etc/dconf/db/local.d/`.
- **Ubuntu 26.04 laptops:** an agent run at the moment the charger is plugged in can fail on apt's lock
  (`E: Unable to acquire the dpkg frontend lock`). The next run, 30 minutes later, completes it.

## If a step stops

- **`expects a value for parameter 'log_target'`:** the node statement still has `include
  infra_populi::node_base_desktop`; do step 2, then run the agent on the desktop (`sudo puppet agent -t`).
- **The logs do not reach the log server:** see *If a step stops* in [[Rsyslog Centralized Logging]].

## Parameters

`infra_populi::node_base_desktop` (class)

| parameter | default | what it does |
|---|---|---|
| `log_target` | required | the log server's name |
| `log_target_ip` | none | its address, when the desktop cannot resolve the name |
| `log_port` | `6514` | its TLS port |
| `log_check_names` | `false` | `true`: the log server's certificate name is checked |
| `manage_gnome_screenlock` | `false` | `true`: the GNOME screen lock for every user |
| `screenlock_users` | `[]` | local users who get the KDE screen lock |
| `screenlock_timeout_minutes`, `screenlock_grace_seconds` | `5`, `0` | idle minutes before the lock; seconds before a password is needed |
| `password_authentication`, `ssh_allow_root_login`, `ssh_port` | `false`, `false`, `22` | SSH, as on servers ([[Basic secure configuration]]) |
| `firewall_strict_purge`, `firewall_ignore_patterns` | `true`, `[]` | the firewall, as on servers |
| `apt_surface_list` | `[]` | the packages of the surface update; empty: the desktop list |
| `customize_syslog_mode`, `syslog_mode` | `false`, `'u=rw,g=r,o='` | `true`: that mode on /var/log/syslog |
