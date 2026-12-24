# Node fixture p8test_site_bindir (HQ 2026-12-24 C, ruled addition #2) for rsyslog_client's failover variant: the site's
# bindir /opt/infra-populi/bin (the lab's Hiera filesystem::bindir), which filesystem_base declares on every production
# node through node_base. The clean node P8NODE_BASELINE_GREEN_v7 has no /opt/infra-populi; install_check_script
# installs rsyslog-check.sh there and declares no directory of its own. Applied before the class.
# Lifted by: a run that applies filesystem_base with the class (node_base)
file { ['/opt/infra-populi', '/opt/infra-populi/bin']:
  ensure => directory,
  owner  => 'root',
  group  => 'root',
  mode   => '0755',
  before => Class['infra_populi::rsyslog_client'],
}
