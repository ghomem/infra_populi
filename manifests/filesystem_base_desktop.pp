# @summary The base directories of a desktop machine.
#
# Creates the directories of the Hiera keys filesystem::localdir, bindir and etcdir, and with customize_syslog_mode
# sets /var/log/syslog to syslog:adm with $syslog_mode on every OS. Does not go with infra_populi::filesystem_base
# (same directories).
#
# Module dependencies: none.
class infra_populi::filesystem_base_desktop (
  # Notice rsyslog may set different permissions when creating the syslog file
  # but then they will be changed by puppet
  Boolean $customize_syslog_mode = false,
  String $syslog_mode            = 'u=rw,g=r,o=',
) {

  $localdir = lookup('filesystem::localdir')
  $bindir   = lookup('filesystem::bindir')
  $etcdir   = lookup('filesystem::etcdir')

  $basedirs = [ $localdir, $bindir, $etcdir ]

  # local dir for custom scripts
  file { [ $basedirs ]:
  ensure => directory,
  owner  => root,
  group  => root,
  mode   => '0644'
  }

  # Here we assume we are on an ubuntu node as that's what we use for desktops
  # (you'll need to refactor this if you want to use it in other distributions,
  # see filesystem_base.pp for an example)
  $syslog_filepath = '/var/log/syslog'
  $syslog_owner    = 'syslog'
  $syslog_group    = 'adm'
  if ($customize_syslog_mode) {
    file { $syslog_filepath:
      ensure => 'present',
      owner  => $syslog_owner,
      group  => $syslog_group,
      mode   => $syslog_mode,
    }
  }
}
