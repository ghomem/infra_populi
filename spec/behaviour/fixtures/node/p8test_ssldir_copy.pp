# Node fixture p8test_ssldir_copy: a copy of the node's own Puppet ssldir under /var/tmp/p8test-ssldir, for
# rsyslog_client's options run, which passes it as ssldir_override. The copy's CA file gets one comment line after its
# PEM block (TLS libraries read only the block), so the files rsyslog_base deploys show which directory they came from.
# Applied before the class.
# Lifted by: nothing to lift: a test arrangement (a copy of the node's own ssldir to point ssldir_override at), not a stand-in
exec { 'p8test ssldir copy':
  # the agent's own ssldir, whatever its puppet.conf sets (HQ 2026-12-15 (3): a node installer keeps /var/lib/puppet/ssl)
  command => "/bin/sh -c 'cp -a \"\$(/opt/puppetlabs/bin/puppet config print ssldir --section agent)\" /var/tmp/p8test-ssldir && printf \"# p8test ssldir_override copy\\n\" >> /var/tmp/p8test-ssldir/certs/ca.pem'",
  creates => '/var/tmp/p8test-ssldir',
}
