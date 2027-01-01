# @summary Defines one MySQL database with a read/write account and, optionally, a read-only one.
#
# Declares mysql::db for db_name with rw_user (all privileges) and, given both ro_user and ro_pass, ro_user (SELECT,
# SHOW VIEW), both for any host and TLS only. Requires infra_populi::mysql_server; opens no firewall port.
#
# Module dependencies: puppetlabs-mysql.
define infra_populi::mysql_db (
  String $db_name,
  String $rw_user,
  String $rw_pass,
  Optional[String] $ro_user = undef,
  Optional[String] $ro_pass = undef,
) {

  if ($ro_user and !$ro_pass) or ($ro_pass and !$ro_user) {
    fail('ro_user and ro_pass must either both be provided or both be omitted')
  }

  mysql::db { "${db_name}-rw":
    dbname      => $db_name,
    user        => $rw_user,
    password    => $rw_pass,
    charset     => 'utf8mb3',
    collate     => 'utf8mb3_general_ci',
    host        => '%',
    grant       => ['ALL'],
    tls_options => ['SSL'],
    require     => Class['infra_populi::mysql_server'],
  }

  if $ro_user and $ro_pass {
    mysql::db { "${db_name}-ro":
      dbname      => $db_name,
      user        => $ro_user,
      password    => $ro_pass,
      charset     => 'utf8mb3',
      collate     => 'utf8mb3_general_ci',
      host        => '%',
      grant       => ['SELECT', 'SHOW VIEW'],
      tls_options => ['SSL'],
      require     => Mysql::Db["${db_name}-rw"],
    }
  }
}
