# @summary Configures one network interface (iface) through ifupdown with DHCP, brought up at boot.
#
# Installs ifupdown and ifupdown-extra and writes the interface's ifupdown stanza (inet, dhcp, onboot).
# Not with network_static, which declares the same ifupdown-extra package.
#
# Module dependencies: puppet-network, puppetlabs-stdlib.
class infra_populi::network_dhcp ( $iface ) {

    # ifupdown reads the stanza below at boot; Ubuntu 24.04 ships netplan only, and ifupdown-extra does not pull it in
    # (openvpn_server installs it too). ensure_packages, as openvpn_server, so both classes
    # can share a node.
    ensure_packages(['ifupdown'], { 'ensure' => 'present' })
    package        { 'ifupdown-extra': ensure => 'installed', }
    network_config { $iface:           ensure => 'present', family  => 'inet', onboot => 'true', method => 'dhcp', hotplug => 'false' }

}
