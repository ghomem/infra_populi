# Node fixture p8test_log_root_dir: the log volume's directory outside /var/log, writable by rsyslog's user, as an
# operator prepares it (or a mounted volume provides it). On Ubuntu rsyslogd drops to syslog:syslog ($PrivDropToUser in
# /etc/rsyslog.conf), and /srv is root's 0755: rsyslog cannot create the directory itself. The class's
# manage_apparmor adds the other half, rsyslog's AppArmor exception. Applied before the class.
# Lifted by: nothing to lift: the operator's own step (a log root rsyslog's user can write), not a stand-in
file { '/srv/p8test-logs':
  ensure => directory,
  owner  => 'syslog',
  group  => 'adm',
  mode   => '0755',
  before => Class['infra_populi::rsyslog_server'],
}
