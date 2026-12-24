# Puppet 8 migration: release-0.9.10 manifest validated unchanged, plus one local change (policy B; rules/local_changes.md #51): the backup directory and the archives are root's only, because they hold the CA's key and the relay password.
# Module dependency: puppetlabs-cron_core 1.3.0 (via backup; vendored with Puppet 8.24.2).
### Purpose ########
# This class provides puppet backups
class infra_populi::puppet_backup {

  $mysystype = 'puppet'
  $mybasedir = lookup("${mysystype}::basedir")
  $myprefix  = lookup("${mysystype}::address")
  $mybackdir = lookup("${mysystype}::backdir")
  $myndays   = lookup("${mysystype}::backdays")
  $compression = lookup( { 'name' => "${mysystype}::compression", 'default_value' => true } )
  $mybindir  = lookup('filesystem::bindir')

  infra_populi::backup { $mysystype: basedir => $mybasedir, prefix => $myprefix, backdir => $mybackdir, ndays => $myndays, bindir => $mybindir, compression => $compression }

  # local change #51 (HQ 2026-12-19 (4) answer 3, policy B): the archives hold the CA's key and the relay password, so
  # the directory and the archives are root's only. The shared define declares the directory 0755 for every backup
  # (local change #14) and runs the script from cron; this class narrows its own two resources only.
  File <| title == $mybackdir |> { mode => '0700' }
  Cron <| title == "cron_${mysystype}_backup" |> { command => "umask 077; ${mybindir}/backup-${mysystype}.sh" }

}
