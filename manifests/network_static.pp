# @summary Configures one network interface (iface) through ifupdown with a static address and a default route.
#
# Installs ifupdown and ifupdown-extra, writes the interface's ifupdown stanza (inet, static, ipaddress, onboot) and the
# default route through gateway on iface. Not with network_dhcp, which declares the same ifupdown-extra package.
#
# Module dependencies: puppet-network, puppetlabs-stdlib.
class infra_populi::network_static ( $iface, $ipaddress, $gateway ) {

    # ifupdown reads the stanza below at boot; Ubuntu 24.04 ships netplan only, and ifupdown-extra does not pull it in.
    # ensure_packages, as network_dhcp and openvpn_server, so the classes can share a node.
    ensure_packages(['ifupdown'], { 'ensure' => 'present' })
    package        { 'ifupdown-extra': ensure => 'installed', }
    network_config { $iface:           ensure => 'present', family  => 'inet',   onboot    => 'true', method => 'static',   ipaddress => $ipaddress, hotplug => 'false' }
    # The gateway belongs to the interface the class configures (eth0 was its name before predictable names).
    network_route  { 'default':        ensure => 'present', gateway => $gateway, interface => $iface, netmask => '0.0.0.0', network   => 'default' }

}
