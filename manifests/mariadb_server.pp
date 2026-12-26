# Puppet 8 migration: guard certificate generation; preserve /var/log/mysql via the module's resource; plus four local changes (policy B; rules/local_changes.md #46, #47, #50, #53): the class initialises its data directory as the mysql user when it holds no database (HQ 2026-12-14 (3) ruling 1), the directory the merged options give, so a moved datadir is followed (HQ 2026-12-15 (3) ruling 2). A data directory outside the paths Ubuntu's mariadbd AppArmor profile allows gets the profile's local rule (HQ 2026-12-15 (5) item 5). The server key is root:mysql 0640, readable by the server only (#53, HQ 2026-12-26 item 4).
# Module dependencies: puppetlabs-mysql 17.3.0; puppetlabs-stdlib 9.7.0.
# Expected run-2 events: Notify[Produced configs: *] — the baseline debug notify reports the generated configuration on every run.
# This class creates:
#
# 1. a working mariadb server
# 2. with a root@localhost user that can't access from the outside
# 3. and 2 other users that can access from any host
#
# The users that can access from any host are created with an ed25519 hash
# that can be generated on a Mariadb server with this command
#
# mysql -u SOMEUSER -p -e 'SELECT ed25519_password("reallyGoodPassword");'
#
# Those users can only connect using ssl (ex: --ssl flag on the command line)
#
# Notes:
#
# https://mariadb.com/kb/en/secure-connections-overview/
# https://mariadb.com/kb/en/authentication-plugin-ed25519/
# SELECT user,host,password,authentication_string,plugin FROM mysql.user;
#
# Supports Ubuntu >= 18.04. For Ubuntu 18.04 we need to run
#
# sudo mysql -u root -e 'UPDATE mysql.user SET plugin="" where user="root"; FLUSH PRIVILEGES;'
#
# before we can use the mysql root user without sudo.

class infra_populi::mariadb_server (
  $root_pw,
  $rw_user = undef,
  $rw_hash = undef,
  $ro_user = undef,
  $ro_hash = undef,
  $custom_mysqld_configs = {},
  $custom_mariadb_configs = {},
  Boolean $generate_certificates = true,
) {

  $ssl_dir      = '/etc/mysql/certificates/'
  $organization = lookup('db::organization')
  $cname        = lookup('db::cname')
  $email        = lookup('db::email')
  $bindir       = lookup('filesystem::bindir')

  $my_mariadb_options = {
    'plugin_load_add' => 'auth_ed25519',
  }

  $my_mysqld_options = {
    'ssl'                      => 'true',
    'ssl-cert'                 => "${ssl_dir}/server-cert.pem",
    'ssl-key'                  => "${ssl_dir}/server-key.pem",
    'ssl-ca'                   => "${ssl_dir}/ca.pem",
    'require_secure_transport' => 'ON',
    'bind-address'             => "0.0.0.0",
  }

  $temp_mysqld_options = $my_mysqld_options + $custom_mysqld_configs
  $temp_mariadb_options = $my_mariadb_options + $custom_mariadb_configs

  $full_override_options = {
    'mariadb' => $temp_mariadb_options,
    'mysqld'  => $temp_mysqld_options,
  }

  notify { "Produced configs: ${full_override_options}" : loglevel => 'debug' }

  $major_release = $facts['os']['release']['major']

  # needed for ed25519 auth client side
  if $major_release == '18.04' {
    $client_pkg_name = 'libmariadbclient18'
  }
  else {
    # 20.04 and 22.04
    $client_pkg_name = 'libmariadb3'
  }

  class {'::mysql::client':
    package_name    => $client_pkg_name,
    bindings_enable => false,
  }

  file { $ssl_dir:
    ensure => directory,
    owner  => root,
    group  => root,
    mode   => '0755'
  }

  if ( $generate_certificates ) {

    file { "$bindir/deploy_self_signed_certificates.sh":
      owner   => root,
      group   => root,
      mode    => '0755',
      content => template('infra_populi/mariadb/deploy_self_signed_certificates.sh.erb'),
      require => File[ $ssl_dir ]
    }

    exec { "generate the ssl certificates, sign them and deploy them at $ssl_dir":
      command => "$bindir/deploy_self_signed_certificates.sh",
      unless  => "/usr/bin/test -s ${ssl_dir}ca.pem -a -s ${ssl_dir}server-key.pem -a -s ${ssl_dir}server-cert.pem",
      require => File[ "$bindir/deploy_self_signed_certificates.sh" ]
    }

    # Local change #53: the server key readable by the server only (root:mysql 0640), also where the script deployed it
    # 0644 before; the mysql group comes with the server package
    file { "$ssl_dir/server-key.pem":
      owner   => root,
      group   => mysql,
      mode    => '0640',
      require => [ Exec["generate the ssl certificates, sign them and deploy them at $ssl_dir"], Package['mysql-server'] ],
    }

  }
  else {

      file { "$ssl_dir/server-cert.pem":
        source  => 'puppet:///extra_files/ssl/db/server-cert.pem',
        owner   => root,
        group   => root,
        mode    => '0644',
        require => File[ $ssl_dir ]
      }

      # Local change #53: root:mysql 0640, readable by the server only
      file { "$ssl_dir/server-key.pem":
        source  => 'puppet:///extra_files/ssl/db/server-key.pem',
        owner   => root,
        group   => mysql,
        mode    => '0640',
        require => [ File[ $ssl_dir ], Package['mysql-server'] ],
      }

      file { "$ssl_dir/ca.pem":
        source  => 'puppet:///extra_files/ssl/db/ca.pem',
        owner   => root,
        group   => root,
        mode    => '0644',
        require => File[ $ssl_dir ]
      }

  }

  # Prepare hashmap with the users to include in the database
  if ($rw_user and !$rw_hash) {
    fail("Error: Please provide a value for the 'rw_hash' variable, if it's not passed you won't be able to use the database with this user.")
  }
  if ($rw_user and $rw_hash) {
    $rw_user_map       = { "${rw_user}@%"     => { ensure => 'present', password_hash => $rw_hash, plugin => 'ed25519', tls_options => [ 'SSL' ], } }
    $rw_user_grant_map = { "${rw_user}@%/*.*" => { ensure => 'present', options => ['GRANT'], privileges => ['ALL'], table => '*.*', user => "${rw_user}@%", } }
  } else {
    $rw_user_map       = {}
    $rw_user_grant_map = {}
  }
  if ($ro_user and !$ro_hash) {
    fail("Error: Please provide a value for the 'ro_hash' variable, if it's not passed you won't be able to use the database with this user.")
  }
  if ($ro_user and $ro_hash) {
    $ro_user_map       = { "${ro_user}@%"     => { ensure => 'present', password_hash => $ro_hash, plugin => 'ed25519', tls_options => [ 'SSL' ], } }
    $ro_user_grant_map = { "${ro_user}@%/*.*" => { ensure => 'present', options => ['GRANT'], privileges => ['SELECT','SHOW VIEW'], table => '*.*', user => "${ro_user}@%", } }
  } else {
    $ro_user_map       = {}
    $ro_user_grant_map = {}
  }
  $db_users  = $rw_user_map       + $ro_user_map
  $db_grants = $rw_user_grant_map + $ro_user_grant_map

  # Provide the database server with the users described above
  class { '::mysql::server':
    package_name            => 'mariadb-server',
    root_password           => $root_pw,
    remove_default_accounts => true,
    restart                 => true,
    users                   => $db_users,
    grants                  => $db_grants,
    override_options        => $full_override_options,
  }

  File <| title == '/var/log/mysql' |> {
    mode    => '0755',
    require => Package['mysql-server'],
  }

  # Local change #46 (HQ 2026-12-13 (3) ruling 5, HQ 2026-12-14 (3) ruling 1): the data directory stays /var/lib/mysql.
  # MariaDB 11.8 (Ubuntu 26.04) refuses the module's root-run install-db there (AppArmor: no dac_override), after the
  # package's first start under the module's my.cnf has failed and left only InnoDB and Aria files. When the directory
  # holds no database (no subdirectory at all, other than lost+found), the class initialises it as the mysql user before
  # the module's resource, rewriting those files; a directory with a database is never touched (on 24.04 the package
  # initialises it itself, and the guard holds).
  # Local change #47 (HQ 2026-12-15 (3) ruling 2): the data directory is the one the merged options give
  # (custom_mysqld_configs may move it), as puppetlabs-mysql's installdb titles its Mysql_datadir; the exec runs after the
  # module has created that directory (managed_dirs).
  $datadir = $mysql::server::_options['mysqld']['datadir']
  if $facts['os']['family'] == 'Debian' {
    exec { "mariadb_server initialises ${datadir} when it holds no database":
      command => "/bin/sh -c 'systemctl stop mariadb; /usr/sbin/runuser -u mysql -- /usr/bin/mariadb-install-db --datadir=${datadir} --user=mysql --auth-root-authentication-method=socket'",
      unless  => "/bin/sh -c 'find ${datadir} -mindepth 1 -maxdepth 1 -type d ! -name lost+found | grep -q .'",
      require => [Package['mysql-server'], Class['mysql::server::managed_dirs']],
      before  => Mysql_datadir[$datadir],
    }
  }

  # Local change #50 (HQ 2026-12-15 (5) item 5): Ubuntu confines mariadbd with AppArmor (enforcing on 26.04: its profile
  # allows data only under /var/lib/mysql and /var/lib/mariadb). A data directory elsewhere gets the profile's local rule,
  # as mysql_server does for mysqld, and the profile is reloaded before the directory is initialised and served. The
  # reload runs only where the package ships the profile.
  $apparmor_datadir = regsubst($datadir, '/+$', '')
  if $facts['os']['family'] == 'Debian' and $apparmor_datadir !~ /^\/var\/lib\/(mysql|mariadb)(\/|$)/ {
    file { '/etc/apparmor.d/local/mariadbd':
      ensure  => file,
      owner   => 'root',
      group   => 'root',
      mode    => '0644',
      content => epp('infra_populi/mariadb/apparmor-local.epp', { 'data_dir' => $apparmor_datadir }),
    }

    exec { 'reload mariadb apparmor profile':
      command     => '/usr/sbin/apparmor_parser -r /etc/apparmor.d/mariadbd',
      refreshonly => true,
      subscribe   => File['/etc/apparmor.d/local/mariadbd'],
      require     => Package['mysql-server'],
      onlyif      => '/usr/bin/test -f /etc/apparmor.d/mariadbd',
      before      => [Exec["mariadb_server initialises ${datadir} when it holds no database"], Class['mysql::server::service']],
    }
  }
}
