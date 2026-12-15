# Puppet 8 migration: release-0.9.10 manifest, plus local changes (policy B; rules/local_changes.md): #1 (HQ batch-10 ruling 5): rsyslog also subscribes to the three TLS files, so a renewed certificate restarts it, as the comment on the service says; #23 (HQ 2026-11-24 ruling 2): with no ssldir_override, an AIO agent's TLS files are copied from its own ssldir, /etc/puppetlabs/puppet/ssl. #48 (HQ 2026-12-15 (3)): the ssldir comes from the agent's own report (fact infra_populi_agent), replacing #23's guess; an agent that reports none fails, naming ssldir_override.
# Module dependencies: none.
# Shared rsyslog setup for both server and client nodes.
# Installs rsyslog + GnuTLS and copies Puppet TLS material so rsyslog can use it.

class infra_populi::rsyslog_base (
  Optional[String] $ssldir_override = undef,
) {

  # Install rsyslog and TLS support.

  package { ['rsyslog', 'rsyslog-gnutls']:
    ensure => installed,
  }

  # Keep the legacy syslog user/group layout on RedHat-based systems.

  if $facts['os']['family'] == 'RedHat' {
    group { 'syslog':
      ensure    => present,
      gid       => 0,
      allowdupe => true,
    }

    user { 'syslog':
      ensure    => present,
      uid       => 0,
      allowdupe => true,
    }
  }

  # Normal nodes use the agent's own SSL dir; the master can override it.
  # Local change #48 (HQ 2026-12-15 (3), replacing #23's guess from the agent's packaging): the agent reports its own
  # ssldir (fact infra_populi_agent, lib/facter/infra_populi_agent.rb), whatever its puppet.conf sets (the site's node
  # installer keeps /var/lib/puppet/ssl; OpenVox's default is /etc/puppetlabs/puppet/ssl). ssldir_override still wins.
  $agent_ssldir = $facts.dig('infra_populi_agent', 'ssldir')
  if $ssldir_override {
    $ssldir = $ssldir_override
  } elsif $agent_ssldir {
    $ssldir = $agent_ssldir
  } else {
    fail("infra_populi::rsyslog_base: the agent of ${trusted['certname']} did not report its ssldir (fact infra_populi_agent: pluginsync off, or an agent older than this module); set ssldir_override")
  }

  $certname = $trusted['certname']

  # Copy the CA, cert and key to a place rsyslog can read.

  file { '/etc/rsyslog.d/tls':
    ensure  => directory,
    owner   => 'syslog',
    group   => 'syslog',
    mode    => '0755',
    require => Package['rsyslog'],
  }

  file { '/etc/rsyslog.d/tls/ca.pem':
    source  => "${ssldir}/certs/ca.pem",
    owner   => 'syslog',
    group   => 'syslog',
    mode    => '0644',
    require => File['/etc/rsyslog.d/tls'],
  }

  file { "/etc/rsyslog.d/tls/${certname}.pem":
    source  => "${ssldir}/certs/${certname}.pem",
    owner   => 'syslog',
    group   => 'syslog',
    mode    => '0644',
    require => File['/etc/rsyslog.d/tls'],
  }

  file { "/etc/rsyslog.d/tls/${certname}.key":
    source  => "${ssldir}/private_keys/${certname}.pem",
    owner   => 'syslog',
    group   => 'syslog',
    mode    => '0600',
    require => File['/etc/rsyslog.d/tls'],
  }

  # Keep rsyslog running and reload it whenever the TLS files change.

  service { 'rsyslog':
    ensure    => running,
    enable    => true,
    provider  => 'systemd',
    subscribe => File['/etc/rsyslog.d/tls', '/etc/rsyslog.d/tls/ca.pem', "/etc/rsyslog.d/tls/${certname}.pem", "/etc/rsyslog.d/tls/${certname}.key"],
  }
}
