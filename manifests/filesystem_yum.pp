# @summary Update helper scripts for RedHat-family (yum) machines.
#
# Installs yum-update-surface.sh and yum-update-dist.sh into <filesystem::localdir>/bin. Needs a File resource for
# <filesystem::localdir>/bin declared by another class.
#
# Module dependencies: none.
class infra_populi::filesystem_yum {

  $localdir = lookup('filesystem::localdir')

  # security surface updates
  file { "${localdir}/bin/yum-update-surface.sh":
  mode    => '0755',
  owner   => 'root',
  group   => 'root',
  source  => 'puppet:///modules/infra_populi/yum/yum-update-surface.sh',
  require => File[ "${localdir}/bin" ],
  }

  # full updates
  file { "${localdir}/bin/yum-update-dist.sh":
  mode    => '0755',
  owner   => 'root',
  group   => 'root',
  source  => 'puppet:///modules/infra_populi/yum/yum-update-dist.sh',
  require => File[ "${localdir}/bin" ],
  }

}
