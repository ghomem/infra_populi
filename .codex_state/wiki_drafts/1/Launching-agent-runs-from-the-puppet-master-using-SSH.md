# Launching agent runs from the puppet master using SSH

You end up with one command on the master that runs the Puppet agent on a node and shows its output. A server's agent
does not run on its own (the node installer leaves its service off), so this is how a change reaches it.

## You need

- [ ] A master built with [[Puppet Master Configuration]], and nodes registered with [[Node Configuration]].
- [ ] The master resolves each node's full name (`node1.example.com`) and reaches it by SSH.
- [ ] In `/etc/puppetlabs/code/environments/production/data/common.yaml`, `sudo::config_file_replace: false` and
      `sudo::purge: false` (the installer writes both). **Without them, the sudo module of step 3 replaces `/etc/sudoers`
      and empties `/etc/sudoers.d` on every machine.**
- [ ] On a node declared with `ssh_strict => true`: the master's address in `firewall::whitelist` or in the node's
      `ssh_acl`. Otherwise its firewall drops the master's SSH.

## Set up (once)

### 1. On the master: the values

Edit the values, then paste them in the master's terminal:

```bash
RUNUSER=remcmd                 # the account that runs the agents (lowercase letters and digits)
EMAIL=ops@example.com          # an address for Hashman's record of it
COMPANY="Example Ltd"          # your company
DOMAIN=example.com             # your operations domain: a node is NAME.example.com
```

### 2. On the master: its key and its Hashman entry

```bash
sudo ssh-keygen -q -t rsa -b 4096 -N '' -C "$RUNUSER@$(hostname -f)" -f "/root/$RUNUSER.id_rsa"
sudo /opt/infra-populi/bin/pp_auth.sh useradd "$RUNUSER" "$EMAIL" "Remote Command" "$COMPANY" SILENT
sudo /opt/infra-populi/bin/pp_auth.sh setpubkey "$RUNUSER" "$(sudo awk '{print $2}' "/root/$RUNUSER.id_rsa.pub")"
sudo /opt/infra-populi/bin/pp_auth.sh unlock "$RUNUSER" "agent runs from the master"
sudo /opt/infra-populi/bin/pp_auth.sh unexpire "$RUNUSER"
```

Each Hashman command ends with `INFO action success for user remcmd`. The temporary password `useradd` shows is not
needed: this account logs in with its key only.

### 3. On the master: declare the account on every machine

```bash
echo "  infra_populi::user_sudoer { '$RUNUSER': myname => \$::${RUNUSER}_cname, myhash => \$::${RUNUSER}_pwd_hash, mykey => \$::${RUNUSER}_ssh_key, }"
echo "  sudo::conf { '$RUNUSER': priority => 10, content => '$RUNUSER ALL=(ALL:ALL) NOPASSWD: ALL', }"
```

It prints two lines. Add both inside `class passwd_common { ... }`, before its last `}`:

```bash
sudo -u deployment nano /home/deployment/nodes/passwd/generic.pp
```

(With a nodes repository, make the change there and pull it on the master.)

### 4. On the master: create the account here and give it the key

```bash
sudo puppet agent -t
sudo install -d -o "$RUNUSER" -g "$RUNUSER" -m 0700 "/home/$RUNUSER/.ssh"
sudo install -o "$RUNUSER" -g "$RUNUSER" -m 0600 "/root/$RUNUSER.id_rsa" "/home/$RUNUSER/.ssh/id_rsa"
sudo rm "/root/$RUNUSER.id_rsa" "/root/$RUNUSER.id_rsa.pub"
```

The agent run ends with `Notice: Applied catalog in ... seconds` and no `Error:` line.

### 5. On each server node, once: get the account

Each node gets the account at its next agent run. A server's agent does not run on its own, so run it once on each:

```bash
sudo puppet agent -t
```

## Run the agent on a node

On the master, after the values block of step 1, edit the value, then paste it:

```bash
NODENAME=node1                 # the node's name, as registered
```

Then paste:

```bash
sudo bash /etc/puppetlabs/code/environments/production/modules/infra_populi/util/run-puppet-agent.sh --user "$RUNUSER" --domain "$DOMAIN" "$NODENAME"
```

You see the node's agent run, then `node1: the agent run finished, no changes (exit 0).` or
`node1: the agent run finished, changes applied (exit 2).` Both are a success. The first connection to a node records
its host key; later connections check it.

## If a step stops

- **`No signed certificate for 'node1' on this master`:** the name is not the one the node was registered with; the
  message lists the signed names.
- **`SSH to remcmd@node1.example.com failed (exit 255)`:** the node has not run its agent since step 3 (step 5), the
  master does not resolve or reach the name, or the node's firewall drops the master (*You need*).
- **`the agent run reported failures (exit 4)`** (or 6): read its `Error:` lines, fix the cause on the master, run it
  again.
- **A new terminal:** paste the values block of step 1 again first.

## Options

- `--port 2222`: the nodes' SSH port, when it is not 22.
- A node registered with a full name (with dots) is reached by that name; `--domain` is then not needed.
