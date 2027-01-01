# @summary Backs up the monitoring server's data directory.
#
# Declares infra_populi::backup 'sysmon' from the Hiera keys sysmon::basedir, sysmon::address, sysmon::backdir,
# sysmon::backdays and optionally sysmon::compression, and filesystem::bindir.
#
# Module dependencies: none.
class infra_populi::sysmon_backup {

  $mysystype = 'sysmon'
  $mybasedir = lookup("${mysystype}::basedir")
  $myprefix  = lookup("${mysystype}::address")
  $mybackdir = lookup("${mysystype}::backdir")
  $myndays   = lookup("${mysystype}::backdays")
  $compression = lookup( { 'name' => "${mysystype}::compression", 'default_value' => true } )
  $mybindir  = lookup('filesystem::bindir')

  infra_populi::backup { $mysystype: basedir => $mybasedir, prefix => $myprefix, backdir => $mybackdir, ndays => $myndays, bindir => $mybindir, compression => $compression }

}
