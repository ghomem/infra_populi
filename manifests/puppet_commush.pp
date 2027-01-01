# @summary Installs commush.sh, a helper that commits and pushes the tracked changes of a git clone.
#
# Installs the script in <filesystem::localdir>/bin. Needs the Hiera key filesystem::localdir and the directory
# <localdir>/bin declared by another class.
#
# Module dependencies: none.
class infra_populi::puppet_commush {

  $localdir = lookup('filesystem::localdir')

  file { "${localdir}/bin/commush.sh":
  mode    => '0755',
  owner   => 'root',
  group   => 'root',
  source  => 'puppet:///modules/infra_populi/puppet/commush.sh',
  require => File[ "${localdir}/bin" ],
  }

}
