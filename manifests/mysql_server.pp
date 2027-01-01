# @summary A MySQL server with its data under base_dir, listening on all addresses and accepting TLS connections only.
#
# Declares mysql::server (mysql-server or mysql-server-<version>, default accounts removed) and mysql::client, copies
# the TLS chain, certificate and key from extra_files/ssl to /etc/mysql/ssl and gives AppArmor a local rule for those
# paths. Opens no firewall port. Not with mariadb_server.
#
# Module dependencies: puppetlabs-mysql.
class infra_populi::mysql_server (
  $root_pw,
  $ssl_chain,
  $ssl_key,
  $ssl_cert,
  $base_dir,
  $version = undef,
) {

  $ssl_dir        = '/etc/mysql/ssl'
  $ssl_chain_file = "${ssl_dir}/${ssl_chain}"
  $ssl_key_file   = "${ssl_dir}/${ssl_key}"
  $ssl_cert_file  = "${ssl_dir}/${ssl_cert}"
  $data_dir       = "${base_dir}/mysql"
  $config_file    = '/etc/mysql/mysql.conf.d/zz-infra-populi.cnf'
  # Without $version, the release's own server package, mysql-server (Ubuntu
  # 26.04 has MySQL 8.4 under that name and no mysql-server-<version>); with it, mysql-server-${version} as before.
  $server_package = $version ? {
    undef   => 'mysql-server',
    default => "mysql-server-${version}",
  }
  # MySQL 8.4 (Ubuntu after 24.04) loads mysql_native_password only when
  # asked, and puppetlabs-mysql sets root's password, as node declarations give theirs, as native hashes; accounts of a
  # node upgraded from 8.0 keep them too. MySQL 8.0 does not know the option, so only after 24.04.
  # To be removed once every account uses caching_sha2_password.
  $native_password_plugin = $facts['os']['name'] == 'Ubuntu' and versioncmp($facts['os']['release']['major'], '24.04') > 0

  # Ubuntu confines mysqld with AppArmor. Put the exception in place before
  # the package is installed so its post-installation profile reload includes it.
  file { '/etc/apparmor.d/local':
    ensure => directory,
    owner  => 'root',
    group  => 'root',
    mode   => '0755',
  }

  file { '/etc/apparmor.d/local/usr.sbin.mysqld':
    ensure  => file,
    owner   => 'root',
    group   => 'root',
    mode    => '0644',
    content => epp('infra_populi/mysql/apparmor-local.epp', {
      'data_dir'       => $data_dir,
      'ssl_chain_file' => $ssl_chain_file,
      'ssl_key_file'   => $ssl_key_file,
      'ssl_cert_file'  => $ssl_cert_file,
    }),
    require => File['/etc/apparmor.d/local'],
  }

  # Let the Ubuntu package install and initialize its default environment
  # before enabling the custom datadir configuration. puppetlabs-mysql will
  # initialize $data_dir after the package is installed.
  class { '::mysql::server':
    package_name            => $server_package,
    package_ensure          => 'present',
    service_name            => 'mysql',
    root_password           => $root_pw,
    remove_default_accounts => true,
    manage_config_file      => false,
    restart                 => false,
    override_options        => {
      'mysqld' => {
        'datadir' => $data_dir,
      },
    },
  }

  class { '::mysql::client': package_name => 'mysql-client', }

  File['/etc/apparmor.d/local/usr.sbin.mysqld']
    -> Package['mysql-server']

  file { $ssl_dir:
    ensure  => directory,
    owner   => 'root',
    group   => 'mysql',
    mode    => '0750',
    require => Package['mysql-server'],
  }

  file { $ssl_chain_file:
    ensure  => file,
    source  => "puppet:///extra_files/ssl/${ssl_chain}",
    owner   => 'root',
    group   => 'mysql',
    mode    => '0644',
    require => File[$ssl_dir],
  }

  file { $ssl_cert_file:
    ensure  => file,
    source  => "puppet:///extra_files/ssl/${ssl_cert}",
    owner   => 'root',
    group   => 'mysql',
    mode    => '0644',
    require => File[$ssl_dir],
  }

  # show_diff false, so an agent run that replaces the key prints no content diff of it and its report carries none
  file { $ssl_key_file:
    ensure    => file,
    show_diff => false,
    source    => "puppet:///extra_files/ssl/${ssl_key}",
    owner     => 'root',
    group     => 'mysql',
    mode      => '0640',
    require   => File[$ssl_dir],
  }

  exec { 'reload mysql apparmor profile':
    command     => '/usr/sbin/apparmor_parser -r /etc/apparmor.d/usr.sbin.mysqld',
    refreshonly => true,
    subscribe   => File['/etc/apparmor.d/local/usr.sbin.mysqld'],
    require     => Package['mysql-server'],
    onlyif      => '/usr/bin/test -f /etc/apparmor.d/usr.sbin.mysqld',
  }

  # Apply our runtime settings only after puppetlabs-mysql has initialized
  # the custom data directory.
  file { $config_file:
    ensure  => file,
    owner   => 'root',
    group   => 'root',
    mode    => '0644',
    content => epp('infra_populi/mysql/server.cnf.epp', {
      'data_dir'       => $data_dir,
      'ssl_chain_file' => $ssl_chain_file,
      'ssl_key_file'   => $ssl_key_file,
      'ssl_cert_file'  => $ssl_cert_file,
      'native_password_plugin' => $native_password_plugin,
    }),
    require => [
      Mysql_datadir[$data_dir],
      File[$ssl_chain_file],
      File[$ssl_cert_file],
      File[$ssl_key_file],
      Exec['reload mysql apparmor profile'],
    ],
    notify => Service['mysqld'],
  }

  File[$config_file] -> Service['mysqld']
}
