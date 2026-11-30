# Puppet 8 migration: release-0.9.10 manifest, plus a local change (policy B; rules/local_changes.md): #28: for the pip providers (hetzner, hetzner-cloud) certbot and the plugin live in one virtual environment under the local directory, every version pinned, and the letsencrypt module runs that certbot (Ubuntu 24.04's Python refuses pip installs, PEP 668; HQ 2026-11-29 ruling 3).
# Module dependencies: puppet-letsencrypt 13.4.0 (with puppetlabs-inifile 6.5.0, puppet-epel 6.0.0, puppetlabs-stdlib 9.7.0); puppetlabs-cron_core 1.3.0 (vendored with Puppet 8.24.2).
class infra_populi::letsencrypt_base (
  String $email,
  String $dns_creds_file              = "${lookup('filesystem::etcdir')}/dns-creds.ini",
  String $dns_api_token,
  Array[String] $domains,
  Boolean $automate_deployment        = true,
  Integer $renew_cron_hour            = 4,
  Integer $renew_cron_minute          = 0,
  Integer $deploy_cron_hour           = 5,
  Integer $deploy_cron_minute         = 0,
  Array[Integer] $renew_cron_monthday = [5,10,15,20,25],
  Enum['digitalocean', 'hetzner', 'hetzner-cloud'] $provider,
){

  if $provider == 'digitalocean' {
    $package_name     = 'python3-certbot-dns-digitalocean'
    $package_provider = 'apt'
    $ensure_value     = 'installed'
    $api_property_str = 'dns_digitalocean_token'
    $required_packages = []
    $certbot_settings = {}
    $plugin = Package['letsencrypt plugin']
  } else {

    # hetzner-cloud is the new Hetzner Cloud API
    # the fallback behaviour is the old Hetzner DNS service
    if $provider == 'hetzner-cloud' {
      $package_version = '3.0.0'
    } else {
      $package_version = '2.0.0'
    }

    $api_property_str = 'dns_hetzner_api_token'

    # Local change #28: certbot and the plugin in one virtual environment, at the versions of
    # files/letsencrypt/certbot-<provider>-requirements.txt (certbot 5.10.0, the plugin at $package_version and every
    # dependency, from a working install). The environment is rebuilt whenever its packages differ from that list. The
    # letsencrypt class below runs its certbot, and the module installs no other.
    $certbot_venv         = "${lookup('filesystem::localdir')}/certbot"
    $certbot_requirements = "${lookup('filesystem::etcdir')}/certbot-requirements.txt"
    $certbot_settings     = { 'manage_install' => false, 'package_command' => "${certbot_venv}/bin/certbot" }
    $plugin               = Exec['letsencrypt plugin']
    $certbot_install      = "/usr/bin/python3 -m venv --clear ${certbot_venv} && ${certbot_venv}/bin/pip install -q --no-cache-dir --no-deps -r ${certbot_requirements}"
    $certbot_installed    = "${certbot_venv}/bin/pip freeze --all | grep -v '^pip==' | cmp -s - ${certbot_requirements}"

    package { 'python3 venv':
      name     => 'python3-venv',
      ensure   => 'installed',
      provider => 'apt',
    }

    file { $certbot_requirements:
      ensure => file,
      mode   => '0644',
      owner  => 'root',
      group  => 'root',
      source => "puppet:///modules/infra_populi/letsencrypt/certbot-${provider}-requirements.txt",
    }

    # letsencrypt plugin
    exec { 'letsencrypt plugin':
      command  => $certbot_install,
      unless   => $certbot_installed,
      provider => 'shell',
      timeout  => 900,
      require  => [Package['python3 venv'], File[$certbot_requirements]],
    }
  }

  if $provider == 'digitalocean' {
    # letsencrypt plugin
    package { 'letsencrypt plugin':
      name     => $package_name,
      ensure   => $ensure_value,
      provider => $package_provider,
      require  => $required_packages,
    }
  }

  # dns API token file location
  file { $dns_creds_file:
    mode      => '600',
    owner     => 'root',
    group     => 'root',
    show_diff => false,
    content => template('infra_populi/letsencrypt/dns-creds.ini.erb'),
  }

  class { 'letsencrypt':
    email                    => $email,
    # run renew cron at 4AM every 5th,10th,15th,20th,25th of the month
    renew_cron_ensure        => present,
    renew_cron_hour          => $renew_cron_hour,
    renew_cron_minute        => $renew_cron_minute,
    renew_cron_monthday      => $renew_cron_monthday,
    # reload NGINX (no downtime) after renewing certs
    renew_post_hook_commands => 'service nginx reload',
    require                  => $plugin,
    *                        => $certbot_settings,
  }


  $localdir        = lookup('filesystem::localdir')
  $bindir          = "${localdir}/bin"
  $certificatesdir = "/etc/letsencrypt/live"
  $ssldir          = "/etc/puppetlabs/puppet/extra_files/ssl"
  $domains_str     = join($domains,' ')

  # Script to deploy the certificates
  file {"${bindir}/deploy_maintained_certificates.sh":
    ensure    => present,
    mode      => '0700',
    owner     => 'root',
    group     => 'root',
    content   => template('infra_populi/letsencrypt/deploy_maintained_certificates.sh.erb'),
  }

  # Cronjob to run the scripts. The cronjob is set to present if the variable $automate_deployment is passed as true. Otherwise it is set to absent.
  if $automate_deployment {
    $cron_ensure = 'present'
  } else {
    $cron_ensure = 'absent'
  }

  cron { 'deploy_maintained_certificates':
    ensure   => $cron_ensure,
    minute   => $deploy_cron_minute,
    hour     => $deploy_cron_hour,
    monthday => $renew_cron_monthday,
    user     => 'root',
    command  => "${bindir}/deploy_maintained_certificates.sh"
  }
}
