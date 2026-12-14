# Node fixture p8test_mariadb_existing_db: a MariaDB database already in /var/lib/mysql when mariadb_server applies, as on
# a node upgraded in place or set up before the class. MariaDB is installed; the directory is initialised as the mysql
# user where the package did not (the 26.04 package uses /var/lib/mariadb); a server started on it creates p8test_keep.t
# with one row and the account p8test_keepuser, and the table's checksum is kept in /root/p8test-keep.checksum. The
# server is stopped and the fixture's own config removed, so the class meets the directory with its database and
# nothing else. Applied before the module's classes.
# Lifted by: nothing to lift: a test arrangement (a database the class must leave alone), not a stand-in
file { '/root/p8test-existing-db.sh':
  ensure  => file,
  mode    => '0700',
  content => @(SCRIPT),
    #!/bin/sh
    set -e
    export DEBIAN_FRONTEND=noninteractive
    apt-get -q -y install mariadb-server >/dev/null
    systemctl stop mariadb
    install -d -o mysql -g mysql -m 0700 /var/lib/mysql
    if [ ! -d /var/lib/mysql/mysql ]; then
      runuser -u mysql -- mariadb-install-db --datadir=/var/lib/mysql --user=mysql --auth-root-authentication-method=socket >/dev/null
    fi
    printf '[mysqld]\ndatadir = /var/lib/mysql\n' > /etc/mysql/mariadb.conf.d/99-p8test-existing-db.cnf
    systemctl start mariadb
    mariadb -e "CREATE DATABASE p8test_keep; CREATE TABLE p8test_keep.t (v VARCHAR(32)) ENGINE=InnoDB; INSERT INTO p8test_keep.t VALUES ('p8test-kept-row'); CREATE USER p8test_keepuser@localhost IDENTIFIED BY 'p8test-keep'"
    mariadb -NBe 'CHECKSUM TABLE p8test_keep.t' > /root/p8test-keep.checksum
    systemctl stop mariadb
    rm -f /etc/mysql/mariadb.conf.d/99-p8test-existing-db.cnf
    | SCRIPT
}
-> exec { 'p8test existing MariaDB database in /var/lib/mysql':
  command => '/root/p8test-existing-db.sh',
  creates => '/root/p8test-keep.checksum',
  before  => Class['mysql::server'],
}
