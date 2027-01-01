# @summary Lets the AppArmor-confined rsyslogd write logs under logs_dir.
#
# Writes rsyslogd's AppArmor local include granting logs_dir, reloads the rsyslogd profile and restarts rsyslog. Needs
# Service['rsyslog'] (infra_populi::rsyslog_base). infra_populi::rsyslog_server declares this class itself on Debian
# nodes when manage_apparmor is true and its log_root is outside /var/log: do not declare it again then.
#
# Module dependencies: puppetlabs-stdlib.
class infra_populi::rsyslog_apparmor_exception (
  Stdlib::Absolutepath $logs_dir,
) {

  file { '/etc/apparmor.d/local/usr.sbin.rsyslogd':
    ensure  => file,
    owner   => 'root',
    group   => 'root',
    mode    => '0644',
    content => "${logs_dir}/ rw,\n${logs_dir}/** rwk,\n",
    notify  => Exec['reload_rsyslog_apparmor'],
  }

  exec { 'reload_rsyslog_apparmor':
    command     => '/sbin/apparmor_parser -r /etc/apparmor.d/usr.sbin.rsyslogd',
    refreshonly => true,
    path        => ['/sbin', '/usr/sbin', '/bin', '/usr/bin'],
    notify      => Service['rsyslog'],
  }

}
