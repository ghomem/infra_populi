# Synchronization of local and remote directories

You end up with a backup server that copies a directory of other nodes every day, over SSH as a dedicated `backups`
user, and keeps daily snapshots of each copy.

## You need

- [ ] A master built with [[Puppet Master Configuration]], and a terminal on it (your account, with sudo).
- [ ] The backup server and the nodes to back up, registered with [[Node Configuration]].
- [ ] The directory to copy on each node (e.g. `/srv/data`), readable by the `backups` user.

## 1. On the master: the values

Edit the values, then paste them in the master's terminal:

```bash
SERVER=backup1        # the backup server's node name
SRVPROJECT=project1   # the directory of its node statement (Node Configuration, step 1)
```

## 2. On the master: the `backups` user in Hashman

This makes the user's SSH key (it must be RSA) and creates the user in Hashman:

```bash
W=$(mktemp -d)
ssh-keygen -q -t rsa -b 4096 -N '' -C backups -f "$W/backups_key"
sudo /opt/infra-populi/bin/pp_auth.sh useradd backups backups@example.com "Backups User" "Example Ltd" SILENT
sudo /opt/infra-populi/bin/pp_auth.sh setpubkey backups "$(awk '{print $2}' "$W/backups_key.pub")"
sudo /opt/infra-populi/bin/pp_auth.sh unlock backups "backups user"
D=/etc/puppetlabs/puppet/extra_files/backups/ssh
sudo install -d -o root -g puppet -m 0750 /etc/puppetlabs/puppet/extra_files/backups "$D"
sudo install -o root -g puppet -m 0640 "$W/backups_key" "$D/backups_key"
rm -rf "$W"
```

The first Hashman command shows `INFO user backups created with initial password ...`; each shows
`INFO action success for user backups`.

Then give the user a password of its own (nobody types it later, but until it has one, Puppet gives the account no SSH
key):

```bash
sudo bash /etc/puppetlabs/code/environments/production/modules/infra_populi/util/install-puppet-master.sh --set-password backups
```

At `Current password` type the initial password shown above, then a new one twice. It ends with
`backups's Hashman password is set.`

## 3. On the master: the classes that declare the user

```bash
sudo -u deployment tee /home/deployment/nodes/passwd/backups.pp <<'EOF'
# The backups user: on the nodes to back up (passwd_backups), and with its private key on the backup server
# (passwd_backups_srv).
class passwd_backups {
  infra_populi::user { 'backups': myname => $::backups_cname, myhash => $::backups_pwd_hash, mykey => $::backups_ssh_key, mygrouplist => ['backups', 'ssh_in'] }
}
class passwd_backups_srv {
  infra_populi::user { 'backups': myname => $::backups_cname, myhash => $::backups_pwd_hash, mykey => $::backups_ssh_key, mygrouplist => ['backups', 'ssh_in'] }
  file { '/home/backups/.ssh/id_rsa':
    mode    => '0600',
    owner   => 'backups',
    group   => 'backups',
    source  => 'puppet:///extra_files/backups/ssh/backups_key',
    require => Infra_populi::User['backups'],
  }
}
EOF
```

You see the file's lines.

## 4. On the master: each node to back up

For each node, edit the values, then paste them in the master's terminal:

```bash
NODENAME=node1        # a node to back up
PROJECT=project1      # the directory of its node statement
```

Then open its node statement:

```bash
sudo -u deployment nano "/home/deployment/nodes/$PROJECT/$NODENAME.pp"
```

Add this line inside the node's braces, before its last `}`, then save, close, and run the agent on that node
(`sudo puppet agent -t`):

```puppet
  include passwd_backups
```

## 5. On the master: the backup server

```bash
sudo -u deployment nano "/home/deployment/nodes/$SRVPROJECT/$SERVER.pp"
```

Replace the line `include infra_populi::node_base` with these lines, and add one `sync` and one `backup_rsnapshot` block
per node, with its name and directory:

```puppet
  class { 'infra_populi::node_base':
    filesystem_security => false,
  }
  include passwd_backups_srv
  include infra_populi::backup_rsnapshot_pre

  file { ['/home/backups/in', '/home/backups/snapshots']:
    ensure => directory,
    owner  => 'backups',
    group  => 'backups',
    mode   => '0750',
  }

  # node1.example.com:/srv/data -> /home/backups/in/node1.example.com, every day at 01:00
  infra_populi::sync { 'node1':
    localdir   => '/home/backups/in',
    remotedir  => '/srv/data',
    localuser  => 'backups',
    remoteuser => 'backups',
    hour       => '1',
    minute     => '0',
    hostlist   => 'node1.example.com:22',
  }
  # 30 daily snapshots of that copy, at 03:00
  infra_populi::backup_rsnapshot { 'node1':
    basedir => '/home/backups/in/node1.example.com',
    prefix  => 'node1',
    backdir => '/home/backups/snapshots/node1',
    user    => 'backups',
    hour    => '3',
    minute  => '0',
    ndays   => 30,
  }
```

- `filesystem_security => false`: the `backups` user is not in the `sudo` group, and node_base otherwise lets only that
  group run `ssh`.
- `hostlist` is one string of `name:port` pairs separated by spaces; each is copied into `localdir/name`.

Save and close the editor.

## 6. On the backup server: run the agent, then the first copy

```bash
sudo puppet agent -t
sudo chown root:root /usr/bin/ssh; sudo chmod 0755 /usr/bin/ssh
sudo -u backups /opt/infra-populi/bin/sync-node1.sh
sudo ls /home/backups/in/node1.example.com
```

The agent run ends with `Notice: Applied catalog in ... seconds` and no `Error:` line. The second line gives `ssh` back
to every user: node_base's earlier runs left it `root:sudo 0750`, and `filesystem_security => false` stops restricting
it without changing it back (without that line the copy fails with `rsync: [Receiver] Failed to exec ssh: Permission
denied (13)`). The copy prints rsync's file list; the last command shows the node's files.

## Restore

A file `F` of the node is in `/home/backups/snapshots/node1/daily.N/node1/home/backups/in/node1.example.com/F`
(`daily.0` is the newest): the snapshot nests the copied path under the prefix.

## Keep in mind

- The copy accepts the node's SSH host key whatever it is (`StrictHostKeyChecking no`): check that the names in
  `hostlist` are your nodes.
- A file deleted on the node is deleted from the copy at the next run; it stays in the snapshots for `ndays` days.
- A node not managed by Puppet: append the line `ssh-rsa <the key> backups` to `~/.ssh/authorized_keys` of the user the
  copy logs in as (the key: `sudo /opt/infra-populi/bin/pp_auth.sh printpubkey backups`), and let the backup server
  reach its SSH port.

## Parameters

`infra_populi::sync` (define; the title names the script `sync-<title>.sh`)

| parameter | default | what it does |
|---|---|---|
| `localdir` | required | where the copies go, one directory per host |
| `remotedir` | required | the directory copied from each host |
| `localuser`, `remoteuser` | required | the user that runs the copy here, and the one it logs in as |
| `hour`, `minute` | required | when it runs, every day |
| `hostlist` | required | `'name:port name:port ...'` |
| `suffix` | `''` | added to each host's directory name |
| `bwlimit_mbitps` | `0` | a bandwidth limit in Mbit/s; 0: none |

`infra_populi::backup_rsnapshot` (define; needs `infra_populi::backup_rsnapshot_pre` on the node)

| parameter | default | what it does |
|---|---|---|
| `basedir` | required | the directory snapshotted |
| `prefix` | required | the directory under each snapshot that holds it |
| `backdir` | required | where the snapshots go (`daily.0`, `daily.1`, ...) |
| `ndays` | required | how many daily snapshots are kept |
| `user` | `'root'` | the user that runs it |
| `hour`, `minute` | `'23'`, `'0'` | when it runs, every day |
