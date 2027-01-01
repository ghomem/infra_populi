# @summary Installs a Nagios check, for the Puppet master, of the expiry of the certificates its CA has signed.
#
# Installs python3-yaml, the module's check_puppet_cert_health.py in <filesystem::localdir>/bin and a sudo rule
# letting naemon run it as root. Needs <localdir>/bin declared elsewhere and Exec['apt_update'] of puppetlabs-apt's
# class apt, which infra_populi::packages_base declares outside RedHat.
#
# Module dependencies: puppetlabs-apt, saz-sudo.
class infra_populi::sysmon_puppet_cert_status {

  $check_puppet_cert_health_deps = [ 'python3-yaml' ]
  package { $check_puppet_cert_health_deps:
    ensure => present,
    require => Exec['apt_update'],
  }

  $localdir = lookup('filesystem::localdir')
  $file_name = "${localdir}/bin/check_puppet_cert_health.py"

  file { "$file_name":
    mode    => '0755',
    owner   => 'root',
    group   => 'root',
    source  => 'puppet:///modules/infra_populi/sysmon/check_puppet_cert_health.py',
    require => [ File[ "${localdir}/bin" ], Package[$check_puppet_cert_health_deps] ],
  }

  # along with permission for launching puppet cert health check runs
  sudo::conf { 'check_puppet_cert_health':
    priority => 20,
    content  => "naemon ALL=NOPASSWD:${localdir}/bin/check_puppet_cert_health.py",
  }

}
