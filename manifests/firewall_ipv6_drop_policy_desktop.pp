# @summary Sets the IPv6 INPUT and FORWARD policies to DROP while keeping IPv6 loopback open, for desktops.
#
# Purges the IPv6 INPUT and FORWARD rules Puppet does not manage and accepts all IPv6 input on lo; IPv4 is not
# touched. Does not go with infra_populi::firewall_ipv6_drop_policy (same chains).
#
# Module dependencies: puppetlabs-firewall.
class infra_populi::firewall_ipv6_drop_policy_desktop {

  firewall { '000 accept all IPv6 to lo interface':
    chain    => 'INPUT',
    proto    => 'all',
    iniface  => 'lo',
    jump     => accept,
    protocol => 'ip6tables',
  }

  firewallchain { 'FORWARD:filter:IPv6': ensure => present, purge => true, policy => drop, }
  firewallchain { 'INPUT:filter:IPv6':   ensure => present, purge => true, policy => drop, }

}
