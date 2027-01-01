# @summary Points the machine's resolver at the given DNS servers.
#
# Declares the resolv_conf class with $nameservers (IP addresses) as the DNS servers; an empty list declares nothing
# and leaves the resolver as it is.
#
# Module dependencies: saz-resolv_conf.
class infra_populi::dns_client (
# This is a list of IP adresses that will be set as DNS servers for the client
Array $nameservers,
) {
  if ($nameservers != []) {
    class { 'resolv_conf':
      nameservers => $nameservers
    }
  }
}
