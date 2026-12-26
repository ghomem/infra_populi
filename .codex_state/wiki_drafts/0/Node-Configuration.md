# Node Configuration

You end up with a new machine that is a node of your Puppet master: an OpenVox 8 agent, a signed certificate and its
first agent run done.

## You need

- [ ] A master built with [[Puppet Master Configuration]].
- [ ] A new machine: Ubuntu 24.04 or 26.04 (server or desktop) or RHEL 9 (server), with internet over HTTPS.
- [ ] The new machine resolves the master's name (e.g. `puppet.example.com`) and reaches it on TCP port 8140.
- [ ] Two terminals: one on the master (your account, with sudo), one on the new machine (a user with sudo).
- [ ] A name for the new machine. **If it will join a Samba/AD domain: 15 characters at most** (the join refuses longer
      names).

## 1. On the master: declare the node

**For a desktop, start from [[Desktop Configuration with Puppet]] instead:** `node_base_desktop` needs its log server
(`log_target` has no default), and without it the desktop's first agent run fails. That page sends you back here.

Edit the values, then paste them in the master's terminal:

```bash
NODENAME=node1        # the new machine's name
PROJECT=project1      # any directory you group nodes by
BASE=node_base        # for a desktop: node_base_desktop (see Desktop Configuration with Puppet first)
```

Then paste:

```bash
F="/home/deployment/nodes/$PROJECT/$NODENAME.pp"
FOUND=$(sudo -u deployment grep -rlE "^[[:space:]]*node[[:space:]].*['\"]$NODENAME['\"]" /home/deployment/nodes)
if [ -z "$NODENAME" ]; then echo "NODENAME is empty: edit the values first"
elif [ -n "$FOUND" ] || sudo -u deployment test -e "$F"; then echo "$NODENAME is declared already, in: ${FOUND:-$F} (not overwritten)"; else
sudo -u deployment mkdir -p "/home/deployment/nodes/$PROJECT"
sudo -u deployment tee "$F" <<EOF
node '$NODENAME' {
  include infra_populi::$BASE
  include passwd_common
}
EOF
fi
```

You see the node statement, with your node's name. If you see `is declared already, in: ... (not overwritten)` instead,
a node statement with that name exists somewhere in `/home/deployment/nodes`: check that file, or choose another name.
(Two statements for one name stop every compile on the master, for every node, until one of them is removed:
measured, each agent run then fails with `Node 'NAME' is already defined (file: ...); cannot redefine (file: ...)`.)

## 2. On the new machine: run the installer

Edit the values, then paste them in the new machine's terminal:

```bash
NODENAME=node1                 # the same name as in step 1
DOMAIN=example.com             # your operations domain
MASTER=puppet.example.com      # the master's full name
```

Then paste:

```bash
curl -fsSL https://raw.githubusercontent.com/ghomem/infra_populi/main/util/install-puppet-node.sh \
  | sudo bash -s -- "$NODENAME" "$DOMAIN" "$MASTER"
```

On a **desktop**, paste this instead (an Ubuntu desktop has no `curl`):

```bash
wget -qO- https://raw.githubusercontent.com/ghomem/infra_populi/main/util/install-puppet-node.sh \
  | sudo bash -s -- --desktop "$NODENAME" "$DOMAIN" "$MASTER"
```

Long steps print `... still working (N min; ...)` every minute. Leave it running until it shows
`Waiting for the master to sign. Keep this running. On the master, run:  sudo puppetserver ca sign --certname node1`.

## 3. On the master: sign

```bash
sudo puppetserver ca sign --certname "$NODENAME"
```

You see `Successfully signed ...`. In the new machine's terminal the installer goes on and ends with
`Done: node1 is a node of puppet.example.com. Reboot it, then check that 'sudo puppet agent -t' finishes cleanly.`

## 4. On the new machine: reboot

```bash
sudo reboot
```

The connection closes. Log in again when the machine is back.

## 5. On the new machine: check

```bash
sudo puppet agent -t
```

A clean run ends with `Notice: Applied catalog in ... seconds` and has no `Error:` line. The line
`Exec[apt_update]/returns: executed successfully (corrective)` comes on every run; it is not a problem.

A server's agent does not run on its own: its runs are started from the master (see
[[Launching agent runs from the puppet master using SSH]]). A desktop's agent runs on its own.

The node's certificates are in `/var/lib/puppet/ssl`, not in `/etc/puppetlabs`.

## If a step stops

- **"cannot resolve the master's name"** or **"does not answer on port 8140":** fix the name or the port (see *You
  need*), then paste the command block of step 2 again. Running it again is safe.
- **The installer was stopped while it waited** (Ctrl-C, a closed session): do step 3, then paste the command block of
  step 2 again. It keeps the request it already sent and goes on.
- **apt is busy:** the installer waits up to 15 minutes for other apt runs. If it gives up, see what holds apt, let it
  finish, then paste the command block of step 2 again:

  ```bash
  sudo fuser -v /var/lib/dpkg/lock-frontend
  ```

- **The first agent run reported errors:** fix their cause on the master (usually the node statement or Hiera), then
  do step 5.
- **A new terminal:** paste that terminal's values block (step 1 or step 2) again first.
- Everything the installer did is in `/var/log/install-puppet-node.log` on the new machine.

## Options

In step 2, before `"$NODENAME"`:

- `--agent-version 8.24.2`: that agent version instead of the newest.
- `--debug`: every command's output on the screen.

After `"$MASTER"`, a number sets how often, in seconds, the installer checks for the signature (default 10).

## Remove a node

On the master, paste the values block of step 1 (with the node's name and project), then:

```bash
sudo puppetserver ca clean --certname "$NODENAME"
sudo -u deployment rm "/home/deployment/nodes/$PROJECT/$NODENAME.pp"
```

The machine keeps everything Puppet configured on it (packages, files, services, firewall rules); it only stops being
managed. To register the machine again, start from step 1.
