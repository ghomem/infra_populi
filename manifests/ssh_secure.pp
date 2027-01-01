# @summary Manages the SSH server with hardened settings.
#
# Configures sshd through ssh::server: restricted key exchange, ciphers and MACs, no password or root login by default,
# client keepalive and, on sshd 9.2 or later, idle timeouts. Installs the module's moduli file and the group ssh_in.
# Only sudo (wheel on RedHat), naemon, ssh_in and Hiera <clientcert>::ssh::othergroups groups may log in over SSH.
#
# Module dependencies: saz-ssh.
class infra_populi::ssh_secure (
  Integer $client_alive_interval   = 14400, 
  Boolean $password_authentication = false, 
  Boolean $root_login              = false, 
  Integer $port                    = 22, 
  Array[String] $host_keys         = ['/etc/ssh/ssh_host_ed25519_key','/etc/ssh/ssh_host_ecdsa_key','/etc/ssh/ssh_host_rsa_key'],
  String $kex_algorithm            = 'diffie-hellman-group-exchange-sha256',
  String $ciphers                  = 'aes256-gcm@openssh.com,aes128-gcm@openssh.com,aes256-ctr,aes192-ctr,aes128-ctr',
  String $macs                     = 'hmac-sha2-512-etm@openssh.com,hmac-sha2-256-etm@openssh.com,hmac-sha2-512,hmac-sha2-256',
) {

  case $facts['os']['family'] {
      'RedHat': {
        $ssh_service = 'sshd'
        $admin_group = 'wheel'
      }
      default: {
        $ssh_service = 'ssh'
        $admin_group = 'sudo'
      }
  }

  # our own modified moduli file
  file { '/etc/ssh/moduli' :
  owner  => root,
  group  => root,
  mode   => '0644',
  source => 'puppet:///modules/infra_populi/ssh/moduli',
  notify => Service[ $ssh_service ]
  }

  # this group is used for non-sudoers that need ssh in
  group {'ssh_in':
    ensure => present,
  }
  # and gets concatenated with any other group from the node
  # https://bitbucket.org/asolidodev/puppet_infrastructure/issues/20
  $othergroups = join([lookup ( "${clientcert}::ssh::othergroups", String, 'first', '' ), ' ssh_in'])

  if ( $password_authentication == false) {
    $my_password_authentication = 'no'
  } else {
    $my_password_authentication = 'yes'
  }

  if ( $root_login == false) {
    $my_root_login = 'no'
  } else {
    $my_root_login = 'yes'
  }

  # Current OpenSSH ends no idle session with ClientAliveCountMax 0 ("disables connection termination", sshd_config(5)
  # on Ubuntu 24.04). OpenSSH 9.2 and later have sshd's own idle timeouts: set them from the same interval. An older
  # sshd (RHEL 9) has none, and the idle disconnect is not enforced there.
  $sshd_release = $facts['ssh_server_version_release']
  $idle_timeouts = ($sshd_release =~ String and versioncmp($sshd_release, '9.2') >= 0) ? {
    true    => { 'ChannelTimeout' => "session:*=${client_alive_interval}s", 'UnusedConnectionTimeout' => "${client_alive_interval}s" },
    default => {},
  }

  class { 'ssh::server':
    options => {
      'Protocol'                => '2' ,
      'HostKey'                 => $host_keys,
      'KexAlgorithms'           => $kex_algorithm,
      'Ciphers'                 => $ciphers,
      'MACs'                    => $macs,
      'HostbasedAuthentication' => 'no' ,
      'IgnoreRhosts'            => 'yes' ,
      'LoginGraceTime'          => '120' ,
      'LogLevel'                => 'INFO' ,
      'PasswordAuthentication'  => $my_password_authentication ,
      'PermitEmptyPasswords'    => 'no' ,
      'PermitRootLogin'         => $my_root_login ,
      'Port'                    => "${port}" ,
      'PrintLastLog'            => 'yes' ,
      'PubkeyAuthentication'    => 'yes' ,
      'StrictModes'             => 'yes' ,
      'SyslogFacility'          => 'AUTH' ,
      'TCPKeepAlive'            => 'yes' ,
      'ClientAliveCountMax'     => '0',
      'ClientAliveInterval'     => $client_alive_interval,
      'UsePrivilegeSeparation'  => 'yes' ,
      'X11DisplayOffset'        => '10' ,
      'AllowGroups'             => "${admin_group} naemon ${othergroups}" ,
    } + $idle_timeouts,
  }

}
