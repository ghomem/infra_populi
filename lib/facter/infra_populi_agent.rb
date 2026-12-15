# infra_populi_agent: the agent's own directories and run lock, as its puppet.conf sets them (HQ 2026-12-15 (3): the
# module never assumes an agent directory). Resolved inside the agent's run, where Puppet's settings are the agent's
# (a site's installer may keep /var/lib/puppet; OpenVox's default is /etc/puppetlabs/puppet/ssl and
# /opt/puppetlabs/puppet/cache). Outside a Puppet run (plain `facter`) the settings are not loaded and the fact is absent.
Facter.add(:infra_populi_agent) do
  setcode do
    begin
      if defined?(Puppet) && Puppet.respond_to?(:settings) && Puppet.settings.app_defaults_initialized?
        {
          'ssldir'                     => Puppet[:ssldir].to_s,
          'vardir'                     => Puppet[:vardir].to_s,
          'statedir'                   => Puppet[:statedir].to_s,
          'agent_catalog_run_lockfile' => Puppet[:agent_catalog_run_lockfile].to_s,
        }
      end
    rescue StandardError
      nil
    end
  end
end
