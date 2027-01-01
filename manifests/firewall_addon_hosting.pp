# @summary Restricts a hosting server's outbound IPv4 traffic to replies, DNS, NTP and its Puppet server.
#
# Sets the IPv4 OUTPUT policy to DROP, purges the OUTPUT rules Puppet does not manage, and accepts related/established
# traffic, DNS and NTP over UDP, and TCP 8140 to the Puppet server. It sets no INPUT or FORWARD rules.
#
# Module dependencies: puppetlabs-firewall.
class infra_populi::firewall_addon_hosting {

  # override the default OUTPUT from the firewall class - can't touch this!
  firewallchain { 'OUTPUT:filter:IPv4':  ensure => present, purge => true, policy => drop }
  # Every protocol, as the rule's name says; puppetlabs-firewall's
  # default proto is tcp, which dropped the UDP replies of systemd-resolved's stub (127.0.0.53:53) and so name lookups
  firewall { '149 OUTPUT ACCEPT RELATED ESTABLISHED': chain => 'OUTPUT', proto => 'all', state => [ 'RELATED', 'ESTABLISHED'] , jump => 'accept' }

  # this is customizable
  firewall { '150 OUTPUT DNS': chain => 'OUTPUT', proto => 'udp', dport => '53' ,  jump => 'accept' }
  firewall { '151 OUTPUT NTP': chain => 'OUTPUT', proto => 'udp', dport => '123' , jump => 'accept' }
  firewall { '152 OUTPUT PUPPET MASTER': chain => 'OUTPUT', proto => 'tcp', dport => '8140', destination => $server_facts['servername'], jump => 'accept' }

}
