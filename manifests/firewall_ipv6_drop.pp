# @summary Drops all incoming and forwarded IPv6 traffic.
#
# Adds IPv6 INPUT and FORWARD rules that drop every protocol on every interface.
# It sets no chain policy and does not touch IPv4.
#
# Module dependencies: puppetlabs-firewall.
class infra_populi::firewall_ipv6_drop {

  firewall { '600 Drop ALL IPv6 - INPUT':
    chain    => 'INPUT',
    proto    => 'all',
    jump     => drop,
    protocol => 'ip6tables',
  }
  firewall { '601 Drop ALL IPv6 - FORWARD':
    chain    => 'FORWARD',
    proto    => 'all',
    jump     => drop,
    protocol => 'ip6tables',
  }
}
