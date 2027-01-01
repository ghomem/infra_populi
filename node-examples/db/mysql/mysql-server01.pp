node 'mysql-server01' {

  include infra_populi::node_base
  include passwd_common

  # version is optional: without it the class installs the release's own mysql-server (MySQL 8.0 on Ubuntu 24.04,
  # MySQL 8.4 on 26.04). Pass it only to pin a versioned package the release has, e.g. version => '8.0' on 24.04.
  $base_dir = '/mnt/mysql'

  $mysql_ip_whitelist = [
    '127.0.0.1',
  ]

  class { 'infra_populi::mysql_server':
    root_pw   => lookup('db::mysql::root_pw'),
    ssl_chain => 'example-chain.pem',
    ssl_key   => 'example-key.pem',
    ssl_cert  => 'example.pem',
    base_dir  => $base_dir,
  }

  infra_populi::mysql_db { 'example_db':
    db_name => 'example_db',
    rw_user => 'example_rw',
    rw_pass => lookup('db::mysql::example_rw_pass'),
    ro_user => 'example_ro',
    ro_pass => lookup('db::mysql::example_ro_pass'),
  }

  $mysql_ip_whitelist.each |$index, $ip| {
    firewall { "1${index}0 accept mysql from ${ip}":
      proto  => 'tcp',
      dport  => 3306,
      jump   => 'accept',
      source => $ip,
    }
  }
}
