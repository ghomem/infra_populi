# @summary Defines one tar backup of one or more directories, run by cron.
#
# Installs a backup script for $basedir into $bindir and a cron entry for $user that runs it; the archives go into
# $backdir, which it declares (backups that share a $backdir must give the same $user).
#
# Module dependencies: puppetlabs-stdlib.
define infra_populi::backup (
  $basedir, $prefix, $backdir, $ndays, $bindir,
  $user = 'root',
  $hour = '23',
  $minute = '0',
  $monthday = '*',
  Boolean $compression = true,
) {

  # parameters are needed for resources and erb template

  # The directory the script writes into. It is declared here, where the target is received, so that every caller is
  # covered; its parent (filesystem::backdir) is filesystem_base's. ensure_resource lets two backups share a target.
  ensure_resource('file', $backdir, { 'ensure' => 'directory', 'owner' => $user, 'group' => 'root', 'mode' => '0755' })

  file { "${bindir}/backup-${title}.sh":
  mode    => '0755',
  owner   => 'root',
  group   => 'root',
  content => template('infra_populi/backup/backup.sh.erb'),
  }

  cron { "cron_${title}_backup":
  command   => "${bindir}/backup-${title}.sh",
  user      => $user,
  hour      => $hour,
  minute    => $minute,
  monthday  => $monthday,
  require   => File[ "${bindir}/backup-${title}.sh" ]
  }

}
