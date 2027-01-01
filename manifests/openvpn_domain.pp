# @summary Joins the node to a domain with Samba and winbind, limiting domain logins to the listed groups.
#
# Installs Samba, winbind and Kerberos packages, writes the Samba, Kerberos, NSS and winbind PAM settings (membership of
# the listed groups required) and the PAM service openvpn, and joins the domain while join_user does not resolve.
# Needs an apt-based system.
#
# Module dependencies: none.
class infra_populi::openvpn_domain (
  String $join_user,
  String $join_password,
  String $domain_hostname,
  String $domain_netbios_name,
  String $domain_tld,
  String $winbind_separator,
  Array[String] $groups,
){

  $hostname           = $facts['networking']['hostname']
  # Ubuntu after 24.04 has no ntpdate; ntpsec-ntpdate replaces it and installs the same command
  $ntpdate_pkg        = ($facts['os']['name'] == 'Ubuntu' and versioncmp($facts['os']['release']['major'], '24.04') > 0) ? {
    true    => 'ntpsec-ntpdate',
    default => 'ntpdate',
  }
  $dependencies       = ['samba','winbind','krb5-user','libnss-winbind','libpam-winbind','cifs-utils',$ntpdate_pkg]
  $domain_script_path = '/root'

  $prefixed_groups        = $groups.map | $group | { "${domain_netbios_name}${winbind_separator}${group}" }
  $comma_separated_groups = join($prefixed_groups, ',')

  package { $dependencies:
    ensure => 'installed',
    provider => 'apt',
  }

  file { '/etc/samba/smb.conf':
    ensure  => 'file',
    mode    => '0644',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/openvpn/smb.conf.erb'),
    require => Package[$dependencies],
  }

  file { '/etc/security/pam_winbind.conf':
    ensure  => 'file',
    mode    => '0644',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/openvpn/pam_winbind.conf.erb'),
    require => Package[$dependencies],
  }

  file { '/etc/krb5.conf':
    ensure  => 'file',
    mode    => '0644',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/openvpn/krb5.conf.erb'),
    require => Package[$dependencies],
  }

  file { '/etc/nsswitch.conf':
    ensure  => 'file',
    mode    => '0644',
    owner   => 'root',
    group   => 'root',
    source  => 'puppet:///modules/infra_populi/openvpn/nsswitch.conf',
    require => Package[$dependencies],
  }

  file { '/etc/pam.d/openvpn':
    ensure  => 'file',
    mode    => '0644',
    owner   => 'root',
    group   => 'root',
    source  => 'puppet:///modules/infra_populi/openvpn/openvpn_pam',
    require => Package[$dependencies],
  }

  file { '/etc/pam.d':
    ensure  => 'directory',
    mode    => '0644',
    owner   => 'root',
    group   => 'root',
    require => File['/etc/pam.d/openvpn'],
  }

  file { "${domain_script_path}/join-domain.sh":
    ensure  => 'file',
    mode    => '0774',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/openvpn/join-domain.sh.erb'),
    require => Package[$dependencies],
  }

  # This script is only executed if the node has not yet joined a domain
  # To check this we verify the presence of the join domain user and only execute the script if it is not present
  exec { 'join domain':
    command => "${domain_script_path}/join-domain.sh",
    unless  => "id ${join_user}@${domain_netbios_name}.${domain_tld}",
    path    => '/usr/bin:/usr/sbin',
    require => File['/etc/samba/smb.conf','/etc/krb5.conf','/etc/pam.d/openvpn',"${domain_script_path}/join-domain.sh",'/etc/nsswitch.conf','/etc/security/pam_winbind.conf'],
  }
}

