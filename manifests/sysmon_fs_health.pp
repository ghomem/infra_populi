# @summary Defines a Nagios health check of one storage volume, such as a backup tree, which nagios runs through sudo.
#
# Installs check-fs-health-<title>.sh in filesystem::bindir and a sudo rule letting nagios run it without a password.
# Needs the bindir directory declared elsewhere.
#
# Module dependencies: saz-sudo.
define infra_populi::sysmon_fs_health ( $basedir, $size_threshold, $nfiles ) {

  $bindir   = lookup('filesystem::bindir')
  $volname = $title # name of the volume to be checked
  $prefix = 'check-fs-health'
  $scriptname = "${prefix}-${volname}.sh"

  sudo::conf { "nagios_fs_health_${volname}": priority => 10, content  => "nagios ALL=NOPASSWD:${bindir}/${scriptname}" }

  file { "${bindir}/${scriptname}":
  mode    => '0755',
  owner   => 'root',
  group   => 'root',
  content => template("infra_populi/sysmon/${prefix}.sh.erb"),
  require => File[ $bindir ],
  }

}
