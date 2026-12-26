# MariaDB Server

You end up with a MariaDB server on a node: root logs in only on the node itself, and up to two users (one read/write,
one read-only) log in from any host, with ed25519 passwords and only over TLS.

For Oracle MySQL, see [[MySQL Server]].

## You need

- [ ] A node registered with [[Node Configuration]] (Ubuntu 24.04 or 26.04), and a terminal on the master (your
      account, with sudo) and on the node.
- [ ] A root password for the database.
- [ ] The certificate the class makes for the server takes its subject from the master's Hiera (`db::organization`,
      `db::cname`, `db::email`), which the master installer writes.

## 1. On the master: the values

Edit the values, then paste them in the master's terminal:

```bash
NODENAME=node1        # the node's name
PROJECT=project1      # the directory of its node statement (Node Configuration, step 1)
```

## 2. On the master: the root password, in Hiera

```bash
sudo nano /etc/puppetlabs/code/environments/production/data/common.yaml
```

Add this line at the end, with your password:

```yaml
infra_populi::mariadb_server::root_pw: 'a-strong-root-password'
```

Save and close the editor. The password stays in this file (root and Puppet only), not in a node statement.

## 3. On the master: add the server to the node statement

```bash
sudo -u deployment nano "/home/deployment/nodes/$PROJECT/$NODENAME.pp"
```

Add this line inside the node's braces, before its last `}`:

```puppet
  include infra_populi::mariadb_server
```

Save and close the editor. The database port, TCP 3306, stays closed in the node's firewall until you open it (step 8).

## 4. On the node: run the agent

```bash
sudo puppet agent -t
```

It ends with `Notice: Applied catalog in ... seconds` and no `Error:` line.

## 5. On the node: check

```bash
sudo -H mysql -NB -e 'SELECT @@version' | grep -c MariaDB
tls=$(sudo -H mysql --protocol=TCP -h 127.0.0.1 --ssl -NB -e 'SELECT 1' >/dev/null 2>&1 && echo connected || echo refused)
plain=$(sudo -H mysql --protocol=TCP -h 127.0.0.1 --skip-ssl -NB -e 'SELECT 1' >/dev/null 2>&1 && echo connected || echo refused)
echo "tls=$tls plain=$plain"
```

You see `1`, then `tls=connected plain=refused`: a connection without TLS is refused.

## Add the users

### 6. On the node: make each user's password hash

The class takes ed25519 hashes, not passwords. Paste this once for each user; it asks for the password without showing
it, and prints the hash:

```bash
read -rs -p "The user's password (not shown): " PW; echo
sudo -H mysql -NB -e "CREATE USER 'hashtmp'@'localhost' IDENTIFIED VIA ed25519 USING PASSWORD('$PW'); SELECT authentication_string FROM mysql.user WHERE user = 'hashtmp'; DROP USER 'hashtmp'@'localhost';"
unset PW
```

You see one line: the hash. The password may not contain `'`.

### 7. On the master: declare the users

```bash
sudo -u deployment nano "/home/deployment/nodes/$PROJECT/$NODENAME.pp"
```

Replace the line `include infra_populi::mariadb_server` with these lines, with your user names and the hashes of step 6:

```puppet
  class { 'infra_populi::mariadb_server':
    rw_user => 'app1',
    rw_hash => 'HASH-OF-STEP-6',
    ro_user => 'report1',
    ro_hash => 'HASH-OF-STEP-6',
  }
```

`rw_user` gets every privilege on every database; `ro_user` gets SELECT and SHOW VIEW. Either may be left out.

### 8. On the master: open the port to the clients

In the same node statement, add, with your clients' network:

```puppet
  firewall { '300 accept mysql': proto => 'tcp', dport => 3306, source => '192.0.2.0/24', jump => 'accept' }
```

Save and close the editor.

### 9. On the node: run the agent and check

```bash
sudo puppet agent -t
mysql --protocol=TCP -h 127.0.0.1 --ssl -u app1 -p -NB -e 'SELECT CURRENT_USER()'
```

After the agent run, the second command asks for app1's password and shows `app1@%`.

## Keep in mind

- Clients connect with TLS (`--ssl`, or their driver's equivalent). The server's certificate is self-signed unless you
  give your own (`generate_certificates => false`, with the three files in
  `/etc/puppetlabs/puppet/extra_files/ssl/db/` on the master: `server-cert.pem`, `server-key.pem`, `ca.pem`).
- The server's key, `/etc/mysql/certificates/server-key.pem`, is readable by the server only (`root:mysql`, mode 0640),
  also when you give your own.
- The data stay in `/var/lib/mysql` on every release, also on Ubuntu 26.04, whose package would use
  `/var/lib/mariadb`. Backups and scripts on the node must use `/var/lib/mysql`.
- A node statement that declares `infra_populi::mysql_server` with `root_pw`, `rw_user`, `rw_hash`, ... is a MariaDB
  server of the old module: declare `infra_populi::mariadb_server` instead, with the same parameters (see
  [[Moving from puppet_infrastructure to infra_populi]]).
- `infra_populi::mysql_db` (databases) is for [[MySQL Server]] only; it does not work with MariaDB.

## If a step stops

- **`Error: Please provide a value for the 'rw_hash' variable ...`** (or `ro_hash`): a user is declared without its
  hash.
- **`ERROR 1045` at step 9:** the password is not the one hashed in step 6.

## Parameters

`infra_populi::mariadb_server` (class)

| parameter | default | what it does |
|---|---|---|
| `root_pw` | required | the database root password (root@localhost only) |
| `rw_user`, `rw_hash` | none | a user for any host with every privilege, and its ed25519 hash |
| `ro_user`, `ro_hash` | none | a user for any host with SELECT and SHOW VIEW, and its ed25519 hash |
| `custom_mysqld_configs` | `{}` | extra `[mysqld]` options, e.g. `{ 'datadir' => '/srv/mysql' }` (the class initialises a moved data directory, and on Ubuntu gives it AppArmor access) |
| `custom_mariadb_configs` | `{}` | extra `[mariadb]` options |
| `generate_certificates` | `true` | `false`: the server's TLS files come from the master's `extra_files/ssl/db/` instead |
