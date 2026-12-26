# User management with hashman

You end up with a person who has an account, with their SSH key, on the machines you choose, managed from Hashman on
the master; and the everyday changes: lock, password reset, move to another master, removal.

For users with encrypted home directories, see [[User management with hashman and encrypted homes]] instead.

## You need

- [ ] A master built with [[Puppet Master Configuration]], and a terminal on it (your account, with sudo).
- [ ] The person's SSH public key, the whole line. **It must be ssh-rsa: an ed25519 key does not work.**
- [ ] For anything that mails the person (a password link, a reset): Hashman's web interface
      ([[Hashman web configuration]]) and the mail relay (follow-up 2 of [[Puppet Master Configuration]]).

## Add a user

### 1. On the master: the values

Edit the values, then paste them in the master's terminal:

```bash
NEWUSER=user1                           # lowercase letters and digits, starting with a letter (at most 20)
EMAIL=user1@example.com                 # their e-mail address
NAME="User One"                         # their full name (letters and spaces)
COMPANY="Example Ltd"                   # their company
PUBKEY="ssh-rsa AAAAB3Nza... user1@example"   # their SSH public key, the whole line
```

### 2. On the master: create the user in Hashman

```bash
sudo /opt/infra-populi/bin/pp_auth.sh useradd "$NEWUSER" "$EMAIL" "$NAME" "$COMPANY" SILENT
sudo /opt/infra-populi/bin/pp_auth.sh setpubkey "$NEWUSER" "$(echo "$PUBKEY" | awk '{print $2}')"
sudo /opt/infra-populi/bin/pp_auth.sh unlock "$NEWUSER" "new user"
```

The first command shows `INFO user user1 created with initial password ...`: that is the temporary password. Each
command shows `INFO action success for user user1`.

### 3. The person sets their password

Until they do, Puppet gives their account no SSH key: the temporary password counts as locked.

**With Hashman's web interface and the mail relay**, on the master:

```bash
sudo /opt/infra-populi/bin/pp_auth.sh inform "$NEWUSER"
```

They get a mail with a new temporary password and the link to Hashman's page, where they choose their own.

**Without them**, on the master, with the person typing:

```bash
sudo bash /etc/puppetlabs/code/environments/production/modules/infra_populi/util/install-puppet-master.sh --set-password "$NEWUSER"
```

At `Current password` they type the temporary password of step 2, then their new one twice (letters, numbers and
symbols; no dictionary words). It ends with `user1's Hashman password is set.`

### 4. On the master: give them an account

Paste the line for the kind of account:

```bash
# with sudo:
echo "  infra_populi::user_sudoer { '$NEWUSER': myname => \$::${NEWUSER}_cname, myhash => \$::${NEWUSER}_pwd_hash, mykey => \$::${NEWUSER}_ssh_key, }"
```

```bash
# without sudo (ssh_in lets them log in by SSH):
echo "  infra_populi::user { '$NEWUSER': myname => \$::${NEWUSER}_cname, myhash => \$::${NEWUSER}_pwd_hash, mykey => \$::${NEWUSER}_ssh_key, mygrouplist => ['$NEWUSER', 'ssh_in'], }"
```

It prints one line. Add that line inside `class passwd_common { ... }`, before its last `}`, for an account on every
machine; or inside one node statement, for that machine only:

```bash
sudo -u deployment nano /home/deployment/nodes/passwd/generic.pp
```

(With a nodes repository, make the change there and pull it on the master.)

### 5. On the master: check

```bash
sudo puppet agent -t
```

It ends with `Notice: Applied catalog in ... seconds` and no `Error:` line. Every other machine creates the account at
its next agent run (a server's runs are started from the master: [[Launching agent runs from the puppet master using
SSH]]).

### 6. On your computer: the person logs in

Edit the values, then paste them:

```bash
NEWUSER=user1                  # the user
NODE=node1.example.com         # a machine where they have an account
```

Then paste:

```bash
ssh "$NEWUSER@$NODE"
```

They get a shell on the machine.

## Lock or unlock a user

On the master, edit the value, then paste it:

```bash
USERNAME=user1
```

To lock (no password, no SSH key on any machine, from each machine's next agent run):

```bash
sudo /opt/infra-populi/bin/pp_auth.sh lock "$USERNAME"
```

To unlock, with the same password as before (the text is the reason, kept in the log):

```bash
sudo /opt/infra-populi/bin/pp_auth.sh unlock "$USERNAME" "back from leave"
```

Each shows `INFO action success for user user1`.

## Make a user choose a new password

Needs Hashman's web interface and the mail relay. On the master, after the value block of *Lock or unlock a user*:

```bash
sudo /opt/infra-populi/bin/pp_auth.sh reset "$USERNAME"
```

They get a mail with a temporary password and the link to Hashman's page. Until they choose a new password their
account has no SSH key.

## Move a user to another master

On the old master, after the value block of *Lock or unlock a user* (on a puppet_infrastructure master the command is
`/opt/puppet-infrastructure/bin/pp_auth.sh`):

```bash
sudo /opt/infra-populi/bin/pp_auth.sh export "$USERNAME"
```

Under `Export data for username: user1` it prints one long line (letters, digits, `+`, `/` and `=`). On the new master,
edit the values, then paste them:

```bash
USERNAME=user1
USERDATA='...'                 # the long line export printed
```

Then paste:

```bash
sudo /opt/infra-populi/bin/pp_auth.sh import "$USERNAME" "$USERDATA"
sudo /opt/infra-populi/bin/pp_auth.sh unlock "$USERNAME" "imported"
```

The user keeps their password and SSH key. Then give them an account: step 4 of *Add a user*.

## Remove a user

On the master, after the value block of *Lock or unlock a user*:

1. Lock them (above) and let every machine where they have an account run its agent: the account stays on those
   machines, locked.
2. Remove their line from `passwd_common` and from any node statement.
3. Then remove them from Hashman:

   ```bash
   sudo /opt/infra-populi/bin/pp_auth.sh userdel "$USERNAME"
   ```

**Never remove a user from Hashman while a line still declares them:** every machine whose catalog has that line then
fails to compile.

## If a step stops

- **`ERROR action failure for user ...`:** the command did not change anything. Check the name (`pp_auth.sh
  listusers` shows every user) and the values, then paste the block again.
- **`ERROR could not acquire a lock`:** another Hashman command is running. Wait a minute, then paste the block again.
  If it still says so and no Hashman command is running, one that stopped left its lock behind (a reboot of the master
  also clears it). This moves the lock aside, only when no Hashman command runs; then paste the block again:

  ```bash
  pgrep -af 'pp_auth[.]py' || sudo mv /tmp/pp_auth.lock "/tmp/pp_auth.lock.stale-$(date -u +%Y%m%dT%H%M%SZ)"
  ```

  If a Hashman command is running, `pgrep` prints its process number and `pp_auth.py`, and nothing is moved.
- **No such file `/opt/infra-populi/bin/pp_auth.sh`:** your master's `filesystem::localdir` (in
  `/etc/puppetlabs/code/environments/production/data/common.yaml`) is another directory: use its `bin/pp_auth.sh`.
- **The person cannot log in by SSH:** their password is still the temporary one (step 3), their key is not ssh-rsa,
  or the machine has not run its agent since step 4.

## Options

- `sudo /opt/infra-populi/bin/pp_auth.sh listusers`: every user, locked or expired, with or without a key.
- `sudo /opt/infra-populi/bin/pp_auth.sh printinfo USER`: the user's details and the lines that declare them.
- In step 2, an e-mail address instead of `SILENT` mails the person (needs Hashman's web interface and the mail
  relay).
- `sudo /opt/infra-populi/bin/pp_auth.sh` alone lists every command.
