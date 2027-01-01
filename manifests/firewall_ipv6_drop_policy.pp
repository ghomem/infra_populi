# @summary Sets the IPv6 INPUT and FORWARD policies to DROP.
#
# Purges the IPv6 INPUT and FORWARD rules Puppet does not manage and accepts nothing itself, IPv6 loopback included;
# IPv4 is not touched. Does not go with infra_populi::firewall_ipv6_drop_policy_desktop (same chains).
#
# Module dependencies: puppetlabs-firewall.
class infra_populi::firewall_ipv6_drop_policy {
  
  firewallchain { 'FORWARD:filter:IPv6': ensure => present, purge => true, policy => drop,  }
  firewallchain { 'INPUT:filter:IPv6':   ensure => present, purge => true, policy => drop,  }
  
}
