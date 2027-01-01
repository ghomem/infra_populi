# @summary Defines a Nagios check of the MySQL dumps found under the given directories.
#
# Installs check-mysqldump-health.sh in filesystem::bindir with the given MySQL account. Its name ignores the title,
# so declare it once per node. Needs the bindir directory declared elsewhere.
#
# Module dependencies: none.
define infra_populi::sysmon_mysqldump_health ( $mysqluser, $mysqlpassword, $dirs) {

  $bindir   = lookup('filesystem::bindir')
  $script_prefix = 'check-mysqldump-health'
  $scriptname = "${script_prefix}.sh"

  file { "${bindir}/${scriptname}":
    mode    => '0755',
    owner   => 'root',
    group   => 'root',
    content => template("infra_populi/sysmon/${script_prefix}.sh.erb"),
    require => File[ $bindir ],
  }

}

