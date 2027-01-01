# @summary Forwards all of the node's logs to a remote rsyslog server over TLS.
#
# Forwards every facility and severity to target:port with the node's Puppet certificate (infra_populi::rsyslog_base),
# optionally to a failover, and can also forward /var/log/auth.log; pins target in /etc/hosts when target_ip is set.
# infra_populi::node_base_desktop declares this class itself: do not declare it again on such a node.
#
# Module dependencies: none.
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

  # Opt-in, off by default. The module's check script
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
