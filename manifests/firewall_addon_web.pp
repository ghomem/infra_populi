# @summary Opens HTTP and HTTPS in a web server's firewall.
#
# Accepts TCP 80 and 443 in IPv4 INPUT from any host.
# It sets no firewall policy of its own.
#
# Module dependencies: puppetlabs-firewall.
class infra_populi::firewall_addon_web {

  # webserver specific firewall rules - simple case
  firewall { '200 accept http':  proto  => 'tcp', dport  => 80,  jump => 'accept', }
  firewall { '201 accept https': proto  => 'tcp', dport  => 443, jump => 'accept', }

}
