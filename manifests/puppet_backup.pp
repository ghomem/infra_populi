# @summary Makes a daily backup archive of the directory named by the Hiera key puppet::basedir.
#
# Installs a backup script in filesystem::bindir that root's cron runs daily (infra_populi::backup), writing into
# puppet::backdir. Needs the Hiera keys puppet::basedir, puppet::address, puppet::backdir, puppet::backdays and
# filesystem::bindir.
#
# Module dependencies: none.
class infra_populi::puppet_backup {

  $mysystype = 'puppet'
  $mybasedir = lookup("${mysystype}::basedir")
  $myprefix  = lookup("${mysystype}::address")
  $mybackdir = lookup("${mysystype}::backdir")
  $myndays   = lookup("${mysystype}::backdays")
  $compression = lookup( { 'name' => "${mysystype}::compression", 'default_value' => true } )
  $mybindir  = lookup('filesystem::bindir')

  infra_populi::backup { $mysystype: basedir => $mybasedir, prefix => $myprefix, backdir => $mybackdir, ndays => $myndays, bindir => $mybindir, compression => $compression }

  # The archives hold the CA's key and the relay password, so
  # the directory and the archives are root's only. The shared define declares the directory 0755 for every backup
  # and runs the script from cron; this class narrows its own two resources only.
  File <| title == $mybackdir |> { mode => '0700' }
  Cron <| title == "cron_${mysystype}_backup" |> { command => "umask 077; ${mybindir}/backup-${mysystype}.sh" }

}
