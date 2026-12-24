# Node fixture p8test_site_bindir: the site's bindir ({{LOCALDIR}}/bin, Hiera filesystem::bindir), which
# filesystem_base declares on every production node through node_base. rsyslog_client's install_check_script (ruled
# addition 2) installs rsyslog-check.sh there and declares no directory of its own. Applied before the class.
# Lifted by: a run that applies filesystem_base with the class (node_base)
file { ['{{LOCALDIR}}', '{{LOCALDIR}}/bin']:
  ensure => directory,
  owner  => 'root',
  group  => 'root',
  mode   => '0755',
  before => Class['infra_populi::rsyslog_client'],
}
