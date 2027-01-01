# @summary The base profile of a domain desktop node, with password SSH logins and unattended upgrades.
#
# Declares packages_base (unattended upgrades on), ssh_secure (password logins allowed), firewall_secure,
# firewall_ipv6_drop, filesystem_base_desktop, filesystem_apt and ntp, and keeps the puppet agent running.
# Not with node_base or node_base_desktop. Every agent run reports one apt update.
#
# Module dependencies: puppetlabs-ntp.
class infra_populi::node_base_domain_desktop (
  Boolean $customize_syslog_mode = false,
  String $syslog_mode            = 'u=rw,g=r,o=',
  $apt_surface_list = [], # if empty it will default to a builtin list
) {

  class { 'infra_populi::packages_base': unattended_upgrades => true }
  class { 'infra_populi::ssh_secure': password_authentication => true }
  include infra_populi::firewall_secure
  include infra_populi::firewall_ipv6_drop
  class { 'infra_populi::filesystem_base_desktop':
    customize_syslog_mode => $customize_syslog_mode,
    syslog_mode           => $syslog_mode,
  }
  class { 'infra_populi::filesystem_apt':
    apt_surface_list  => $apt_surface_list,
    server_mode       => false,
  }

  # As in node_base: REMOVE when puppetlabs-ntp ships data for Ubuntu releases after 24.04
  # (11.2.0 and 11.2.1 have Ubuntu-24.04.yaml only; on a later release the module falls back to its Debian default, the
  # package `ntp`, which Ubuntu 26.04 does not ship). The values are the module's Ubuntu-24.04.yaml.
  $ntp_release_params = ($facts['os']['name'] == 'Ubuntu' and versioncmp($facts['os']['release']['major'], '24.04') > 0) ? {
    true    => { 'package_name' => ['ntpsec'], 'config' => '/etc/ntpsec/ntp.conf' },
    default => {},
  }
  if $ntp_release_params.empty {
    include ::ntp
  } else {
    class { 'ntp': * => $ntp_release_params }
  }

  # desktops run puppet directly, not via sysmon
  service { 'puppet':
    ensure => running,
    enable => true,
  }

}
