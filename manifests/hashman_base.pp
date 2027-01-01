# @summary Installs Hashman, a Puppet-based user directory managed from the command line with pp_auth.
#
# Deploys the pp_auth CLI and its Python library to Hiera hashman::bindir, the wrapper pp_auth.sh to <localdir>/bin and
# the Python packages it uses, and creates the empty database files in hashman::dbdir once, never replacing them. Needs
# the hashman::* and filesystem::localdir Hiera keys, and <filesystem::localdir>/bin declared elsewhere.
#
# Module dependencies: none.
class infra_populi::hashman_base (
  # if true, the execution of /usr/local/<PREFIX>/bin/pp_auth.sh will print extra debug output
  $debug_mode = false,
) {

  $localdir   = lookup('filesystem::localdir')
  $hashmandir = lookup('hashman::bindir')
  $dbdir      = lookup('hashman::dbdir')
  $company    = lookup('hashman::company')
  $url        = join ( [ 'https://' , lookup('hashman::address') ] )
  $mailfrom   = lookup('hashman::mailfrom')
  $team       = lookup('hashman::team')
  $testenv    = lookup('hashman::testenv')

  # get minpassword len and relax pass requirements vars
  $minpasswordlen = lookup({ name => 'hashman::minpasswordlen' , default_value => '6' })
  $relaxp = lookup({ name => 'hashman::relaxpassword'  , default_value => true })

  # converting from Puppet boolean to Python boolean
  if ( $relaxp == true )
  {
    $relaxpassword = 'True'
  }
  else
  {
    $relaxpassword = 'False'
  }
  if ( $debug_mode == true )
  {
    $debug_mode_activated = 'True'
  }
  else
  {
    $debug_mode_activated = 'False'
  }

  $dbfiles = [ "${dbdir}/cnames.pp" , "${dbdir}/companies.pp", "${dbdir}/emails.pp", "${dbdir}/hashes.pp", "${dbdir}/keys.pp", "${dbdir}/ppsigs.pp", "${dbdir}/ppwrapped.pp" ]

  # dir for binaries, dir for database
  file { [ $hashmandir, $dbdir ]:
    ensure => directory,
    mode   => '0644',
    owner  => 'root',
    group  => 'root',
  }

  file { [ "${hashmandir}/common", "${hashmandir}/common/libhashman", "${hashmandir}/plugins", "${hashmandir}/plugins/1", "${hashmandir}/plugins/2", "${hashmandir}/plugins/3"  ]:
    ensure  => directory,
    mode    => '0644',
    owner   => 'root',
    group   => 'root',
    require => File[ $hashmandir ],
  }

  file { "${hashmandir}/common/hashman_utils.py":
    mode    => '0755',
    owner   => 'root',
    group   => 'root',
    source  => 'puppet:///modules/infra_populi/hashman/common/hashman_utils.py',
    require => File[ "${hashmandir}/common" ],
  }

  file { "${hashmandir}/common/pp_auth.py":
    mode    => '0755',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/hashman/pp_auth.py.erb'),
    require => File[ "${hashmandir}/common" ],
  }

  file { "${hashmandir}/common/libhashman/switch.py":
    mode    => '0755',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/hashman/libhashman/switch.py.erb'),
    require => File[ "${hashmandir}/common/libhashman" ],
  }

  file { "${hashmandir}/common/libhashman/config.py":
    mode    => '0755',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/hashman/libhashman/config.py.erb'),
    require => File[ "${hashmandir}/common/libhashman" ],
  }

  file { "${hashmandir}/common/libhashman/coding.py":
    mode    => '0755',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/hashman/libhashman/coding.py.erb'),
    require => File[ "${hashmandir}/common/libhashman" ],
  }

  file { "${hashmandir}/common/libhashman/typeutils.py":
    mode    => '0755',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/hashman/libhashman/typeutils.py.erb'),
    require => File[ "${hashmandir}/common/libhashman" ],
  }

  file { "${hashmandir}/common/libhashman/dbutils.py":
    mode    => '0755',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/hashman/libhashman/dbutils.py.erb'),
    require => File[ "${hashmandir}/common/libhashman" ],
  }

  file { "${hashmandir}/common/libhashman/mailutils.py":
    mode    => '0755',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/hashman/libhashman/mailutils.py.erb'),
    require => File[ "${hashmandir}/common/libhashman" ],
  }

  file { "${hashmandir}/common/libhashman/miscutils.py":
    mode    => '0755',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/hashman/libhashman/miscutils.py.erb'),
    require => File[ "${hashmandir}/common/libhashman" ],
  }

  file { "${hashmandir}/common/libhashman/interface.py":
    mode    => '0755',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/hashman/libhashman/interface.py.erb'),
    require => File[ "${hashmandir}/common/libhashman" ],
  }

  file { "${hashmandir}/common/libhashman/test.py":
    mode    => '0755',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/hashman/libhashman/test.py.erb'),
    require => File[ "${hashmandir}/common/libhashman" ],
  }

  # shell wrapper to solve encoding issues #56
  file { "${localdir}/bin/pp_auth.sh":
    mode    => '0755',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/hashman/pp_auth.sh.erb'),
    require => File[ "${localdir}/bin" ],
  }

  # initdb if necessary
  file { $dbfiles:
    ensure  => 'present',
    replace => 'no', # can't touch this!
    content => '',
    mode    => '0644',
    require => File[ $dbdir ],
  }

  package { [ 'python3-cracklib', 'python3-setproctitle', 'python3-openssl', 'python3-rsa', 'python3-prettytable' ]: ensure => present, }

  # Python 3.13 removed the crypt
  # module the templates import; on Ubuntu 26.04 and later they fall back to crypt_r, the same module over libcrypt.
  if $facts['os']['name'] == 'Ubuntu' and versioncmp($facts['os']['release']['major'], '26.04') >= 0 {
    package { 'python3-crypt-r': ensure => present, }
  }

}
