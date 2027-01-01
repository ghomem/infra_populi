# @summary Provides the packages and the directory every hello_world_flask application needs.
#
# Installs python3-gunicorn and python3-flask and creates <filesystem::localdir>/hello_world_flask, where the
# applications live. Needs the Hiera key filesystem::localdir; included by infra_populi::hello_world_flask.
#
# Module dependencies: none.
class infra_populi::hello_world_flask_common {

  $os_family = $facts['os']['family']

  $localdir            = lookup('filesystem::localdir')

  # Packages needed for the applications to run
  package { [ 'python3-gunicorn', 'python3-flask' ]: ensure => present, }


  # Directory for the hello world like demo applications
  file { "${localdir}/hello_world_flask":
    ensure  => directory,
    mode    => '0644',
    owner   => 'root',
    group   => 'root',
  }

}
