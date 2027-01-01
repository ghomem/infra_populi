# @summary A base IPv4 firewall: INPUT and FORWARD dropped by default, ICMP and SSH accepted from any host.
#
# Purges every firewall rule Puppet does not manage, accepts loopback and related/established traffic, leaves OUTPUT
# open and installs iptables-flush.sh into <filesystem::localdir>/bin (that File declared by another class).
# Does not go with infra_populi::firewall_secure or firewall_secure_extra (same chains, rules and script).
#
# Module dependencies: puppetlabs-firewall.
class infra_populi::firewall {
  Firewall {
    require => undef,
  }

  $localdir = lookup('filesystem::localdir')

  # Script that clears all firewall rules to be used only in exceptional cases (see issue 119)
  file { "${localdir}/bin/iptables-flush.sh":
    mode    => '0755',
    owner   => 'root',
    group   => 'root',
    source  => 'puppet:///modules/infra_populi/iptables/iptables-flush.sh',
    require => File[ "${localdir}/bin" ],
  }

  # Purge all firewall rules not managed by puppet
  resources { 'firewall': purge => true, }

  # Policies
  firewallchain { 'FORWARD:filter:IPv4': ensure => present, purge => true, policy => drop   }
  firewallchain { 'INPUT:filter:IPv4':   ensure => present, purge => true, policy => drop   }

  # Default firewall rules
  firewall { '000 accept all icmp':
    proto  => 'icmp',
    jump   => 'accept',
  }
  -> firewall { '001 accept all to lo interface':
    proto   => 'all',
    iniface => 'lo',
    jump    => 'accept',
  }
  -> firewall { '002 reject local traffic not on loopback interface':
    iniface     => '! lo',
    proto       => 'all',
    destination => '127.0.0.1/8',
    jump        => 'reject',
  }
  -> firewall { '003 accept related established rules':
    proto  => 'all',
    state  => ['RELATED', 'ESTABLISHED'],
    jump   => 'accept',
  }

  # accept SSH from all
  firewall { '100 accept ssh':
    proto  => 'tcp',
    dport  => 22,
    jump   => 'accept',
  }

}
