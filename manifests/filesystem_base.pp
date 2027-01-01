# @summary The base directories, locale and python link of a machine.
#
# Creates the directories of the Hiera keys filesystem::localdir, bindir, etcdir, backdir and pkgsdir, sets the
# en_US.UTF-8 locale, links <bindir>/mypython to python3, and with customize_syslog_mode sets the syslog file's owner
# and mode. Does not go with infra_populi::filesystem_base_desktop (same directories).
#
# Module dependencies: none.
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
  # On Ubuntu 24.04 and later systemd's tmpfiles rule (debian.conf,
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
