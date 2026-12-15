# Puppet 8 migration: release-0.9.10 manifest; upstream defect fixed (HQ 2026-12-15 (3) ruling 3): ssh_port is passed to firewall_secure as well as to ssh_secure, as node_base does (the firewall kept 22 while sshd moved).
# Module dependencies: puppetlabs-cron_core 1.3.0 (vendored; cron).
# Expected run-2 events: Exec[apt_update] — node_base_desktop declares packages_base, whose `class { 'apt': update => { frequency => 'always' } }` runs apt update on every agent run by upstream design (justified on packages_base).
### Purpose ########
# Base profile for Ubuntu/Kubuntu desktop nodes:
# - Centrally managed package/update helpers
# - Centrally managed firewall
# - Rsyslog client → central log server
# - Optional KDE per-user screen lock
# - Optional GNOME system-wide screen lock policy

class infra_populi::node_base_desktop (
  Boolean $customize_syslog_mode              = false,
  String  $syslog_mode                        = 'u=rw,g=r,o=',
  Array[String] $apt_surface_list             = [],   # empty → builtin desktop list
  Boolean $firewall_strict_purge              = true,
  Array[String] $firewall_ignore_patterns     = [],

  # SSH policy
  Boolean $password_authentication            = false,
  Boolean $ssh_allow_root_login               = false,
  Integer $ssh_port                           = 22,

  # logging target, required for desktops that should ship logs
  String  $log_target,
  Optional[String] $log_target_ip             = undef,
  Integer $log_port                           = 6514,
  Boolean $log_check_names                    = false,

  # KDE screen lock, per desktop user
  Array[String] $screenlock_users             = [],
  Integer $screenlock_timeout_minutes         = 5,
  Integer $screenlock_grace_seconds           = 0,

  # GNOME screen lock, system-wide dconf policy
  Boolean $manage_gnome_screenlock            = false,
) {

  # Base packages are intentionally part of the desktop baseline.
  # On Ubuntu/Debian this provides iptables-persistent/netfilter-persistent,
  # which is required for firewall rules to survive reboot.
  class { 'infra_populi::packages_base':
    unattended_upgrades => false,
  }

  class { 'infra_populi::ssh_secure':
    password_authentication => $password_authentication,
    root_login              => $ssh_allow_root_login,
    port                    => $ssh_port,
  }

  class { 'infra_populi::filesystem_base_desktop':
    customize_syslog_mode => $customize_syslog_mode,
    syslog_mode           => $syslog_mode,
  }

  class { 'infra_populi::firewall_secure':
    strict_purge    => $firewall_strict_purge,
    ignore_patterns => $firewall_ignore_patterns,
    ssh_port        => $ssh_port,
  }

  include infra_populi::firewall_ipv6_drop_policy_desktop

  # Make the firewall baseline dependency explicit.
  Class['infra_populi::packages_base'] -> Class['infra_populi::firewall_secure']

  # APT helpers tailored for desktops.
  class { 'infra_populi::filesystem_apt':
    apt_surface_list => $apt_surface_list,
    server_mode      => false,
  }

  # Nightly relevant updates, desktops only.
  $localdir = lookup('filesystem::localdir')
  cron { 'apt_update_relevant_daily':
    command => "${localdir}/bin/apt-update-relevant.sh",
    user    => 'root',
    hour    => '02',
    minute  => '00',
  }

  # Central logs.
  class { 'infra_populi::rsyslog_client':
    target      => $log_target,
    target_ip   => $log_target_ip,
    port        => $log_port,
    check_names => $log_check_names,
  }

  # KDE lock screen policy is per user.
  $screenlock_users.each |String $u| {
    infra_populi::user_kde_lock_screen { $u:
      screenlock_timeout_minutes => $screenlock_timeout_minutes,
      screenlock_grace_seconds   => $screenlock_grace_seconds,
    }
  }

  # GNOME lock screen policy is system-wide.
  if $manage_gnome_screenlock {
    class { 'infra_populi::gnome_lock_screen':
      screenlock_timeout_minutes => $screenlock_timeout_minutes,
      screenlock_grace_seconds   => $screenlock_grace_seconds,
    }
  }

  # Desktops run Puppet directly.
  service { 'puppet':
    ensure   => running,
    enable   => true,
    provider => systemd,
  }
}
