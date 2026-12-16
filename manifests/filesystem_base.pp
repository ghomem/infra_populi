# Puppet 8 migration: release-0.9.10 manifest validated unchanged, plus one local change (policy B; rules/local_changes.md #49): on Ubuntu 24.04 and later the locale setting goes to /etc/locale.conf, the target of systemd's link /etc/default/locale, so it survives the boot.
# Module dependencies: none (uses Puppet built-in file resources and lookup()).
### Purpose ########
# This class provides basic filesystem definitions for all non-desktop machines
class infra_populi::filesystem_base (
  # Notice rsyslog may set different permissions when creating the syslog file
  # but then they will be changed by puppet
  Boolean $customize_syslog_mode = false,
  String $syslog_mode            = 'u=rw,g=r,o=',
){

  $localdir = lookup('filesystem::localdir')
  $bindir   = lookup('filesystem::bindir')
  $etcdir   = lookup('filesystem::etcdir')
  $backdir  = lookup('filesystem::backdir')
  $pkgsdir  = lookup('filesystem::pkgsdir')

  $basedirs = [ $localdir, $bindir, $etcdir, $backdir, $pkgsdir ]

  # local dir for custom scripts
  file { [ $basedirs ]:
  ensure => directory,
  owner  => root,
  group  => root,
  mode   => '0644'
  }

  # fix locale errors with ssh sessions
  # Local change #49 (HQ 2026-12-15 (5) item 4): on Ubuntu 24.04 and later systemd's tmpfiles rule (debian.conf,
  # `L+ /etc/default/locale - - - - ../locale.conf`) makes this path a link to /etc/locale.conf at every boot. There the
  # setting goes to /etc/locale.conf and the path stays that link, so the setting survives the boot (Puppet cannot write
  # through a link: it replaces the link with a file, even with links => follow). Earlier releases are left as they are.
  if $facts['os']['name'] == 'Ubuntu' and versioncmp($facts['os']['release']['full'], '24.04') >= 0 {
    file { '/etc/locale.conf':
      source => 'puppet:///modules/infra_populi/locale/locale',
      owner  => root,
      group  => root,
      mode   => '0644',
    }
    file { '/etc/default/locale':
      ensure => link,
      target => '../locale.conf',
    }
  } else {
    file { '/etc/default/locale':
    source => 'puppet:///modules/infra_populi/locale/locale',
    owner  => root,
    group  => root,
    mode   => '0644'
    }
  }

  case $facts['os']['family'] {
    # on CentOS and similar RedHat systems we want mypython to link to python3 on '/usr/bin/python3'
    'RedHat': {
      $mypython_target = '/usr/bin/python3'
      $syslog_filepath = '/var/log/messages'
      $syslog_owner    = 'root'
      $syslog_group    = 'root'
    }
    default:  {
      $mypython_target = '/usr/bin/python3'
      $syslog_filepath = '/var/log/syslog'
      $syslog_owner    = 'syslog'
      $syslog_group    = 'adm'
    }
  }

  file {"${bindir}/mypython":
    ensure => link,
    target => $mypython_target,
    mode   => 'u=rwx,g=rx,o=rw',
  }

  if ($customize_syslog_mode) {
    file { $syslog_filepath:
      ensure => 'present',
      owner  => $syslog_owner,
      group  => $syslog_group,
      mode   => $syslog_mode,
    }
  }

}
