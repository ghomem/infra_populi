# Puppet 8 migration: release-0.9.10 manifest, plus ruled additions #1 and #3 (rules/ruled_additions.md; HQ 2026-12-15 (5) item 8, HQ 2026-12-19 part B), each off by default: #1, manage_firewall opens the listener's port, manage_apparmor declares rsyslog's AppArmor exception for a log_root outside /var/log; #3, install_check_script installs the module's rsyslog-check.sh in the bindir.
# Module dependencies: puppetlabs-cron_core 1.3.0 (vendored with Puppet 8.24.2); puppetlabs-firewall 8.3.0 (manage_firewall).
# Configure a node as the central rsyslog listener.
# Receives local and remote logs over TLS, stores them under a host-based tree,
# and manages rotation and retention for those files.

class infra_populi::rsyslog_server (
  Integer $port                       = 6514,
  String  $log_root                   = '/var/log',
  Integer $active_days                = 7,
  Integer $retention_days             = 7,
  Integer[0, 23] $rotation_hour       = 0,
  Integer[0, 59] $rotation_minute     = 0,
  Integer[0, 23] $retention_hour      = 3,
  Integer[0, 59] $retention_minute    = 17,
  Integer $max_sessions               = 2000,
  Boolean $notify_on_connection_close = false,
  Boolean $manage_firewall            = false,
  Boolean $manage_apparmor            = false,
  Boolean $install_check_script       = false,
) {

  # Reuse the shared rsyslog setup for package install, TLS material and service management.
  include infra_populi::rsyslog_base

  # HQ 2026-12-15 (5) item 8: opt-in, off by default. The rule a node file declared by hand before (the wiki's
  # `firewall { '201 accept rsyslog': ... }`), under the same title: a node that turns this on drops its own rule.
  if $manage_firewall {
    firewall { '201 accept rsyslog':
      proto => 'tcp',
      dport => $port,
      jump  => 'accept',
    }
  }

  # HQ 2026-12-15 (5) item 8: opt-in, off by default. Ubuntu's rsyslogd profile lets it write under /var/log only; a
  # log_root elsewhere needs rsyslog_apparmor_exception, which a node file declared by hand before (it then drops it).
  if $manage_apparmor and $facts['os']['family'] == 'Debian' and $log_root !~ /^\/var\/log(\/|$)/ {
    class { 'infra_populi::rsyslog_apparmor_exception':
      logs_dir => $log_root,
    }
  }

  $certname = $trusted['certname']
  $bindir   = lookup('filesystem::bindir')

  # Render the TLS listener config and restart rsyslog if it changes.
  file { '/etc/rsyslog.d/30-listener.conf':
    content => epp('infra_populi/rsyslog/listener_simple.conf.epp', {
      port                       => $port,
      certname                   => $certname,
      log_root                   => $log_root,
      max_sessions               => $max_sessions,
      notify_on_connection_close => $notify_on_connection_close,
    }),
    owner  => 'root',
    group  => 'root',
    mode   => '0644',
    notify => Service['rsyslog'],
  }

  # self-forwarding removed on purpose to avoid recursive logging loops
  # Ensure any old self-forward config is removed to avoid recursive logging loops.
  file { '/etc/rsyslog.d/40-forward-self.conf':
    ensure => absent,
    notify => Service['rsyslog'],
  }

  # Run the system logrotate timer at the configured time.
  file { '/etc/systemd/system/logrotate.timer.d':
    ensure => directory,
    owner  => 'root',
    group  => 'root',
    mode   => '0755',
  }

  file { '/etc/systemd/system/logrotate.timer.d/override.conf':
    ensure  => file,
    owner   => 'root',
    group   => 'root',
    mode    => '0644',
    content => epp('infra_populi/rsyslog/logrotate.timer.override.epp', {
      rotation_hour   => $rotation_hour,
      rotation_minute => $rotation_minute,
    }),
    require => File['/etc/systemd/system/logrotate.timer.d'],
    notify  => Exec['reload systemd for logrotate timer'],
  }

  exec { 'reload systemd for logrotate timer':
    command     => '/bin/systemctl daemon-reload',
    refreshonly => true,
    notify      => Exec['restart logrotate timer'],
  }

  exec { 'restart logrotate timer':
    command     => '/bin/systemctl restart logrotate.timer',
    refreshonly => true,
  }

  # Rotate active per-host log files daily; clear-text retention is handled separately.
  file { '/etc/logrotate.d/rsyslog-hosts':
    ensure  => file,
    owner   => 'root',
    group   => 'root',
    mode    => '0644',
    content => epp('infra_populi/rsyslog/rsyslog-hosts.logrotate.epp', {
      log_root => $log_root,
    }),
  }

  # Compress rotated clear-text logs after the active period and remove
  # compressed logs after the configured retention period.
  file { "${bindir}/rsyslog-hosts-retention.sh":
    ensure  => file,
    owner   => 'root',
    group   => 'root',
    mode    => '0755',
    content => epp('infra_populi/rsyslog/rsyslog-hosts-retention.sh.epp', {
      log_root       => $log_root,
      active_days    => $active_days,
      retention_days => $retention_days,
    }),
  }

  cron { 'rsyslog_hosts_retention_cleanup':
    command => "${bindir}/rsyslog-hosts-retention.sh",
    user    => 'root',
    hour    => $retention_hour,
    minute  => $retention_minute,
    require => File["${bindir}/rsyslog-hosts-retention.sh"],
  }

  # ruled addition #3 (HQ 2026-12-19 part B (2), HQ 2026-12-24 C): opt-in, off by default. The module's check script
  # (files/rsyslog/rsyslog-check.sh, the page's checks) installed in the site's bindir, so it is run by its path.
  if $install_check_script {
    $check_bindir = lookup('filesystem::bindir')
    file { "${check_bindir}/rsyslog-check.sh":
      ensure => file,
      owner  => 'root',
      group  => 'root',
      mode   => '0755',
      source => 'puppet:///modules/infra_populi/rsyslog/rsyslog-check.sh',
    }
  }
}
