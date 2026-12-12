# Puppet 8 migration: release-0.9.10 manifest, plus one local change (policy B; rules/local_changes.md): #37: configure_lock_screen.sh tells a logged-in user from logind's user state instead of `who`, which on Ubuntu 26.04 (no utmp) prints UIDs.
# Module dependencies: none (uses Puppet built-in file resources and lookup()).
### Purpose ########
# This class provides the screen locker settings script

class infra_populi::user_kde_lock_screen_common {

  $bindir = lookup('filesystem::bindir')

  file { "${bindir}/configure_lock_screen.sh":
    owner  => root,
    group  => root,
    mode   => '0755',
    source => 'puppet:///modules/infra_populi/user_kde_lock_screen/configure_lock_screen.sh',
  }

}
