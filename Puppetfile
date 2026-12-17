# The Forge modules infra_populi is verified with on OpenVox 8: the lab master's set, the same pins.
# The lab's copy is .codex_state/lab/Puppetfile (exported from the lab master); keep the two identical.
# util/install-puppet-master.sh installs them with r10k into /etc/puppetlabs/code/modules (a moduledir of their
# own: r10k purges whatever else is in its moduledir, so the infra_populi checkout stays out of it).
forge 'https://forge.puppet.com'

mod 'saz-resolv_conf', '8.0.1'

mod 'puppetlabs-stdlib', '9.7.0'

mod 'puppetlabs-firewall', '8.3.0'

mod 'puppetlabs-resource_api', '1.1.0'
mod 'puppetlabs-puppetserver_gem', '1.1.1'

mod 'saz-sudo', '10.0.1'

mod 'saz-ssh', '13.1.0'
mod 'puppetlabs-concat', '9.1.0'
mod 'puppet-systemd', '8.2.0'
mod 'puppetlabs-inifile', '6.5.0'

mod 'puppetlabs-docker', '10.4.1'
mod 'puppetlabs-apt', '11.3.2'

mod 'puppet-postfix', '5.1.0'
mod 'puppet-alternatives', '6.0.0'
mod 'puppetlabs-mailalias_core', '1.2.0'

# networking cluster retest (2026-09-30): puppet-network declares openvox>=8.19
mod 'puppet-network', '2.2.1'
mod 'puppet-filemapper', '4.0.0'
mod 'puppet-kmod', '4.1.0'

# sprint 4.1b (2026-10-27, HQ rulings 7/9): non-openvox-only pins; openvox-only pins prepared, unapplied
mod 'puppetlabs-mysql', '17.3.0'
mod 'thias-sysctl', '1.0.8'
mod 'citrin-htpasswd', '1.0.3'
mod 'puppet-openvpn', '12.0.0'

# HQ 2026-10-27 (production facts): runtime is OpenVox; openvox-only pins applied
mod 'puppet-nginx', '8.4.0'
mod 'puppet-letsencrypt', '13.4.0'
mod 'puppet-epel', '6.0.0'

# HQ checkpoint-2 ruling 5 (2026-10-27): node_base ntp/chrony (production: puppetlabs-ntp 8.5.0, puppet-chrony 1.0.0)
mod 'puppetlabs-ntp', '11.2.0'
mod 'puppet-chrony', '6.0.0'
