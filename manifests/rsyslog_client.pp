# Puppet 8 migration: release-0.9.10 manifest; local change #22: the auth.log input no longer sets deleteStateOnFileMove, which rsyslog on Ubuntu 24.04 does not know (forward_simple.conf.epp); ruled addition #2 (rules/ruled_additions.md; HQ 2026-12-19 part B): install_check_script, off by default, installs the module's rsyslog-check.sh in the bindir.
# Module dependencies: none.
# Configure a node to forward its local logs to a remote rsyslog server over TLS.

class infra_populi::rsyslog_client (
  String            $target,
  Optional[String]  $target_ip        = undef,
  Integer           $port             = 6514,
  Boolean           $check_names      = false,
  Optional[String]  $failover         = undef,
  Optional[String]  $failover_ip      = undef,
  Optional[String]  $ssldir_override  = undef,
  Boolean           $forward_auth_log = false,
  Boolean           $install_check_script = false,
) {

  # Reuse the shared rsyslog setup; allow the SSL dir to be overridden when needed.

  class { 'infra_populi::rsyslog_base':
    ssldir_override => $ssldir_override,
  }

  $certname = $trusted['certname']

  # Only pin the target in /etc/hosts when an explicit IP is provided.

  if $target_ip != undef {
    host { $target:
      ip     => $target_ip,
      target => '/etc/hosts',
    }
  }

  # Do the same for the optional failover target.

  if $failover != undef and $failover_ip != undef {
    host { $failover:
      ip     => $failover_ip,
      target => '/etc/hosts',
    }
  }

  # Render the forwarding rule and restart rsyslog if it changes.

  file { '/etc/rsyslog.d/40-forward.conf':
    content => epp('infra_populi/rsyslog/forward_simple.conf.epp', {
      target           => $target,
      port             => $port,
      certname         => $certname,
      check_names      => $check_names,
      failover         => $failover,
      forward_auth_log => $forward_auth_log,
    }),
    owner  => 'root',
    group  => 'root',
    mode   => '0644',
    notify => Service['rsyslog'],
  }

  # ruled addition #2 (HQ 2026-12-19 part B (2), HQ 2026-12-24 C): opt-in, off by default. The module's check script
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
