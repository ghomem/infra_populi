# @summary Installs a Nagios check that verifies the checksums of a list of files on the node.
#
# Installs nagios-integrity.sh in filesystem::bindir, carrying checklist, the list that
# infra_populi::sysmon_integrity_master generates. Needs the bindir directory declared elsewhere.
#
# Module dependencies: none.
class infra_populi::sysmon_integrity_node ( $checklist = '' ) {

  $bindir   = lookup('filesystem::bindir')

  # integrity, template uses the checklist variable
  file { "${bindir}/nagios-integrity.sh":
  mode    => '0755',
  owner   => 'root',
  group   => 'root',
  content => template('infra_populi/sysmon/nagios-integrity.sh.erb'),
  require => File[ $bindir ],
  }

}
