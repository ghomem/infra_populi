# User management with hashman and encrypted homes

You end up with a person who logs in to a desktop with their Hashman password, into a home directory encrypted with
ecryptfs, and whose password changes in Hashman keep opening that home.

For users without an encrypted home, see [[User management with hashman]].

## You need

- [ ] A master built with [[Puppet Master Configuration]], and a terminal on it (your account, with sudo).
- [ ] The desktop, registered with [[Desktop Configuration with Puppet]] (it installs ecryptfs-utils), and a terminal on
      it as a user with sudo.
- [ ] The person, to type their own password in step 6.

## 1. On the master: the values

Edit the values, then paste them in the master's terminal:

```bash
NEWUSER=user1                 # lowercase letters and digits, starting with a letter (at most 20)
EMAIL=user1@example.com       # their e-mail address
NAME="User One"               # their full name (letters and spaces)
COMPANY="Example Ltd"         # their company
NODENAME=desktop1             # the desktop's node name
PROJECT=project1              # the directory of its node statement
```

## 2. On the master: create the user in Hashman

```bash
sudo /opt/infra-populi/bin/pp_auth.sh useradd "$NEWUSER" "$EMAIL" "$NAME" "$COMPANY" SILENT
sudo /opt/infra-populi/bin/pp_auth.sh unlock "$NEWUSER" "new desktop user"
```

The first command shows `INFO user user1 created with initial password ...`: note that temporary password. Each
command shows `INFO action success for user user1`.

## 3. On the desktop: create the user with an encrypted home

Edit the value, then paste it in the desktop's terminal:

```bash
NEWUSER=user1                 # the same user name as on the master
```

Then paste, and at the password questions type the **temporary password of step 2**:

```bash
sudo adduser --encrypt-home "$NEWUSER"
```

## 4. On the desktop: read the home's two keys

```bash
sudo base64 -w 0 "/home/.ecryptfs/$NEWUSER/.ecryptfs/Private.sig"; echo
sudo base64 -w 0 "/home/.ecryptfs/$NEWUSER/.ecryptfs/wrapped-passphrase"; echo
```

You see two lines of base64: the signatures, then the wrapped passphrase. Copy them to the master's terminal in step 5.

## 5. On the master: give Hashman the two keys

Edit the values, then paste them in the master's terminal:

```bash
PPSIGS=...         # the first line of step 4
PPWRAPPED=...      # the second line of step 4
```

Then paste:

```bash
sudo /opt/infra-populi/bin/pp_auth.sh setecryptfs "$NEWUSER" "$PPSIGS" "$PPWRAPPED"
```

It shows `INFO action success for user user1`.

## 6. On the master: the person sets their password

With the person typing:

```bash
sudo bash /etc/puppetlabs/code/environments/production/modules/infra_populi/util/install-puppet-master.sh --set-password "$NEWUSER"
```

At `Current password` they type the temporary password of step 2, then their new one twice (letters, numbers and
symbols; no dictionary words). It ends with `user1's Hashman password is set.` Hashman re-wraps the home's passphrase
with the new password.

## 7. On the master: declare the user on the desktop

```bash
sudo /opt/infra-populi/bin/pp_auth.sh printinfo "$NEWUSER" | grep -E '^  infra_populi::user_desktop'
```

You see `INFO action success for user user1`, then two lines, `infra_populi::user_desktop { 'user1': ... ignorekey =>
true, myppsigs => ..., ... }` and the same with `user_desktop_sudoer` (for a user with sudo). Open the desktop's node statement:

```bash
sudo -u deployment nano "/home/deployment/nodes/$PROJECT/$NODENAME.pp"
```

Add one of the two lines inside the node's braces, before its last `}`. Save and close the editor.

## 8. On the desktop: run the agent

```bash
sudo puppet agent -t
```

It ends with `Notice: Applied catalog in ... seconds` and no `Error:` line. The person can now log in with their new
password; their home opens.

## Change the password later

The person changes it as in step 6, knowing their current password; then run the agent on the desktop (step 8).
Hashman refuses a change that does not give the current password (a `reset` without it):
`ERROR we have ecryptfs info but did not get the old password`. If the current password is lost, the home cannot be
opened again: start the user again (*If a step stops*) and restore their files from a backup.

## Keep in mind

- The user gets no SSH key on the desktop (`ignorekey => true`).
- Each compile of the desktop's catalog writes the user's two keys into the master's log (`notice` lines of
  `infra_populi::user_base`).

## If a step stops

- **`adduser` refuses `--encrypt-home`, or says ecryptfs is missing:** install `ecryptfs-utils` on the desktop
  (`sudo apt-get install ecryptfs-utils`) and do step 3 again.
- **Step 6 shows `Error: Unwrapping passphrase failed [-5]` and `ERROR action failure for user user1`, then asks
  `Current password` again:** step 3 was given another password than the temporary one. Press Ctrl-C (the password
  stays the temporary one) and start the desktop side again.
- **Start the desktop side again** (a wrong password in step 3, say): on the desktop, paste the values block of step 3,
  then:

  ```bash
  if [ -z "$NEWUSER" ]; then echo "NEWUSER is empty: paste the values block first"; else
  sudo puppet agent --disable "redoing $NEWUSER"
  sudo pkill -u "$NEWUSER"; sudo umount "/home/$NEWUSER" 2>/dev/null
  sudo deluser --remove-home "$NEWUSER"
  sudo rm -rf "/home/.ecryptfs/$NEWUSER"
  sudo puppet agent --enable
  fi
  ```

  Then, on the master, `sudo /opt/infra-populi/bin/pp_auth.sh unsetecryptfs "$NEWUSER"`, and do steps 3 to 8.
