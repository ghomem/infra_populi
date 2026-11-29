# Puppet 8 migration: release-0.9.10 manifest validated unchanged, plus a local change to a file it installs (policy B; rules/local_changes.md): #27: files/yum/yum-update-surface.sh reports dnf's "Upgrading" lines as well as yum 3's "Updating", so its filtered output names what it updated on RHEL 8 and later.
# Module dependencies: none.
### Purpose ########
# This class provides helper scripts for yum based system updates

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
