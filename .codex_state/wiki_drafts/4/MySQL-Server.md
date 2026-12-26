# MySQL Server

You end up with an Oracle MySQL server on a node, from Ubuntu's packages: its data under a directory you choose, your
TLS certificate, root with a password, and clients allowed only over TLS; then databases with their users.

For MariaDB, see [[MariaDB Server]].

## You need

- [ ] A node registered with [[Node Configuration]] (Ubuntu 24.04 or 26.04), and a terminal on the master (your
      account, with sudo) and on the node.
- [ ] A root password for the database.
- [ ] A TLS certificate for the node's name, its key, and the CA chain that signed it, each in PEM format.

## 1. On the master: the values

Edit the values, then paste them in the master's terminal:

```bash
NODENAME=node1                          # the node's name
PROJECT=project1                        # the directory of its node statement (Node Configuration, step 1)
KEYFILE=~/db1.example.com.key           # the certificate's key
CERTFILE=~/db1.example.com.crt          # the certificate
CHAINFILE=~/chain.crt                   # the CA chain
```

## 2. On the master: put the certificate in place

```bash
D=/etc/puppetlabs/puppet/extra_files/ssl
sudo install -o root -g puppet -m 0640 "$KEYFILE" "$D/$NODENAME-mysql.key"
sudo install -o root -g puppet -m 0644 "$CERTFILE" "$D/$NODENAME-mysql.crt"
sudo install -o root -g puppet -m 0644 "$CHAINFILE" "$D/$NODENAME-mysql-chain.crt"
sudo ls "$D" | grep -- "$NODENAME-mysql"
```

You see the three file names.

## 3. On the master: the root password, in Hiera

```bash
sudo nano /etc/puppetlabs/code/environments/production/data/common.yaml
```

Add this line at the end, with your password:

```yaml
infra_populi::mysql_server::root_pw: 'a-strong-root-password'
```

Save and close the editor.

## 4. On the master: add the server to the node statement

```bash
sudo -u deployment nano "/home/deployment/nodes/$PROJECT/$NODENAME.pp"
```

Add these lines inside the node's braces, before its last `}`, with the node's name in the file names:

```puppet
  class { 'infra_populi::mysql_server':
    ssl_key   => 'node1-mysql.key',
    ssl_cert  => 'node1-mysql.crt',
    ssl_chain => 'node1-mysql-chain.crt',
    base_dir  => '/srv',
  }
  firewall { '300 accept mysql': proto => 'tcp', dport => 3306, source => '192.0.2.0/24', jump => 'accept' }
```

- The data go to `base_dir`/mysql (here `/srv/mysql`).
- **On Ubuntu 24.04 add `version => '8.0',`** (the package `mysql-server-8.0`). On 26.04 leave `version` out: the
  class installs `mysql-server`, MySQL 8.4.
- The firewall line opens TCP 3306 to your clients' network; the class leaves the port to you.

Save and close the editor.

## 5. On the node: run the agent

```bash
sudo puppet agent -t
```

It ends with `Notice: Applied catalog in ... seconds` and no `Error:` line.

## 6. On the node: check

```bash
dpkg-query -W -f '${Package} ${Status}\n' mysql-server mysql-server-8.0 2>/dev/null | grep ' ok installed'
systemctl is-active mysql
```

You see `mysql-server install ok installed` (on 24.04 `mysql-server-8.0 install ok installed`), then `active`.

## Databases and their users

Add, in the same node statement, one block per database:

```puppet
  infra_populi::mysql_db { 'app1':
    db_name => 'app1',
    rw_user => 'app1',
    rw_pass => 'a-strong-password',
    ro_user => 'report1',
    ro_pass => 'another-strong-password',
  }
```

Then run the agent on the node (step 5). The database is created in utf8mb3; `rw_user` gets every privilege on it,
`ro_user` (optional, with `ro_pass`) SELECT and SHOW VIEW. Both log in from any host, over TLS only. Check, on the node:

```bash
mysql --protocol=TCP -h 127.0.0.1 --ssl-mode=REQUIRED -u app1 -p -NB -e 'SELECT CURRENT_USER()'
```

It asks for app1's password and shows `app1@%`.

## Keep in mind

- **A node moved from Ubuntu 24.04 to 26.04** goes from MySQL 8.0 to 8.4, which upgrades the data in place: back them
  up first, and remove `version` from the declaration. Accounts with the older password type
  (`mysql_native_password`) keep logging in: the class turns that plugin on after 24.04.
- A client without TLS is refused: the users of `mysql_db` (which require TLS) get `ERROR 1045` (`Access denied`),
  any other account `ERROR 3159` (insecure transport). A client may verify the server with the CA chain of step 2
  (`--ssl-mode=VERIFY_CA --ssl-ca=...`).
- A node statement that declares `infra_populi::mysql_server` with `rw_user`, `rw_hash`, ... is a MariaDB server of the
  old module: see [[MariaDB Server]].

## If a step stops

- **`Could not find resource 'Class[Infra_populi::Mysql_server]'`:** an `infra_populi::mysql_db` is declared without
  the server class on the same node.
- **An error naming `puppet:///extra_files/ssl/...`:** a file name in the class does not match a file of step 2.
- **`Package 'mysql-server-8.0' has no installation candidate`:** the node is on 26.04; remove `version`.

## Parameters

`infra_populi::mysql_server` (class)

| parameter | default | what it does |
|---|---|---|
| `root_pw` | required | the database root password |
| `ssl_chain`, `ssl_cert`, `ssl_key` | required | file names in the master's `extra_files/ssl/`; copied to `/etc/mysql/ssl/` |
| `base_dir` | required | the data go to `<base_dir>/mysql` |
| `version` | none | `'8.0'`: the package `mysql-server-8.0` (24.04); none: `mysql-server` (26.04) |

`infra_populi::mysql_db` (define)

| parameter | default | what it does |
|---|---|---|
| `db_name` | required | the database |
| `rw_user`, `rw_pass` | required | a user for any host with every privilege on the database, and its password |
| `ro_user`, `ro_pass` | none | a user for any host with SELECT and SHOW VIEW, and its password (both or neither) |
