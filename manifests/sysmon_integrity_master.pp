# @summary Installs the script that generates the checksum list which infra_populi::sysmon_integrity_node verifies.
#
# Installs checklist-integrity.sh in filesystem::bindir, which writes the list into 97_integrity.pp under Hiera
# puppet::manifdir when run; nothing here runs it. Needs the bindir directory declared elsewhere.
#
# Module dependencies: none.
class infra_populi::sysmon_integrity_master ( $filelist = '' ) {

  $bindir   = lookup('filesystem::bindir')
  $outdir   = lookup('puppet::manifdir')
  $outfile  = '97_integrity.pp'

  # integrity, template uses the filelist variable
  file { "${bindir}/checklist-integrity.sh":
  mode    => '0755',
  owner   => 'root',
  group   => 'root',
  content => template('infra_populi/sysmon/checklist-integrity.sh.erb'),
  require => File[ $bindir ],
  }

}
