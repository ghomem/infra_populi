# @summary Opens a caching nameserver's DNS port to the LAN.
#
# Accepts UDP to $port (the DNS port) arriving on $lan_iface.
# It opens no TCP port and sets no firewall policy of its own.
#
# Module dependencies: puppetlabs-firewall.
class infra_populi::firewall_addon_caching_nameserver (

    $lan_iface,
    $port = '53',

){

    firewall { '1301 accept nameserver': proto => 'udp', iniface => $lan_iface, dport => $port, jump => 'accept' }

}
