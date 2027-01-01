# @summary The rsyslog setup shared by log servers and clients: rsyslog with TLS and the node's Puppet certificate.
#
# Installs rsyslog with GnuTLS, copies the node's Puppet CA, certificate and key into /etc/rsyslog.d/tls and keeps
# rsyslog running, restarted when they change. They come from ssldir_override, else the agent's ssldir (fact
# infra_populi_agent); with neither, the catalog fails. On RedHat it adds a syslog user and group.
#
# Module dependencies: none.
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
  # The agent reports its own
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

  # show_diff false, so an agent run that replaces the key prints no content diff of it and its report carries none
  file { "/etc/rsyslog.d/tls/${certname}.key":
    source    => "${ssldir}/private_keys/${certname}.pem",
    show_diff => false,
    owner     => 'syslog',
    group     => 'syslog',
    mode      => '0600',
    require   => File['/etc/rsyslog.d/tls'],
  }

  # Keep rsyslog running and reload it whenever the TLS files change.

  service { 'rsyslog':
    ensure    => running,
    enable    => true,
    provider  => 'systemd',
    subscribe => File['/etc/rsyslog.d/tls', '/etc/rsyslog.d/tls/ca.pem', "/etc/rsyslog.d/tls/${certname}.pem", "/etc/rsyslog.d/tls/${certname}.key"],
  }
}
