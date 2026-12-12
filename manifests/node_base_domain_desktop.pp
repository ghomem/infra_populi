# Puppet 8 migration: release-0.9.10 manifest, plus one local change (policy B; rules/local_changes.md): #34: on Ubuntu releases after 24.04 the ntp class gets the ntp module's own Ubuntu 24.04 data (package ntpsec, /etc/ntpsec/ntp.conf), which the module ships for 24.04 only; remove it once the module covers those releases.
# Module dependencies: puppetlabs-ntp 11.2.0 (ntp).
# Expected run-2 events: Exec[apt_update] — node_base_domain_desktop declares packages_base, whose `class { 'apt': update => { frequency => 'always' } }` runs apt update on every agent run by upstream design (justified on packages_base).
### Purpose ########
# This class provides basic desirable properties of a domain based desktop node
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

  # Local change #34 (as #30 in node_base). REMOVE when puppetlabs-ntp ships data for Ubuntu releases after 24.04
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
