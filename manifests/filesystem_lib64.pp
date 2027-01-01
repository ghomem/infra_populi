# @summary Makes nagios plugins installed under /usr/lib/nagios reachable by their /usr/lib64/nagios path.
#
# Creates /usr/lib64 and the link /usr/lib64/nagios to /usr/lib/nagios, so a plugin called by its /usr/lib64/nagios
# path runs the one installed under /usr/lib/nagios.
#
# Module dependencies: none.
class infra_populi::filesystem_lib64 {

  file { '/usr/lib64/':
    ensure => 'directory',
    owner  => 'root',
    group  => 'root',
  }

  file { '/usr/lib64/nagios/':
    ensure  => 'link',
    target  => '/usr/lib/nagios',
    require => File['/usr/lib64/']
  }

}
