# @summary Defines one rsnapshot backup of a directory, taken daily by cron.
#
# Writes an rsnapshot configuration that backs up $basedir into $backdir with $ndays daily snapshots kept, and a cron
# entry for $user that takes the daily snapshot. Uses /usr/bin/rsnapshot and /etc/rsnapshot.d, which
# infra_populi::backup_rsnapshot_pre installs.
#
# Module dependencies: none.
define infra_populi::backup_rsnapshot ( $basedir, $prefix, $backdir, $ndays, $user = 'root', $hour = '23', $minute = '0')  {

  $myconffile = "/etc/rsnapshot.d/rsnapshot-${title}.conf"
  file { $myconffile:
    mode    => '0644',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/backup/rsnapshot.conf.erb'),
  }

  cron { "cron_snapshot_${title}_backup":
    command => "/usr/bin/rsnapshot -c ${myconffile} daily",
    user    => $user,
    hour    => $hour,
    minute  => $minute,
    require => File[ $myconffile ]
  }

}
