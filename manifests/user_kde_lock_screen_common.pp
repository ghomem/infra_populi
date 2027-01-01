# @summary Installs the KDE screen lock script that infra_populi::user_kde_lock_screen runs for each user.
#
# Installs the module's configure_lock_screen.sh in Hiera filesystem::bindir, where infra_populi::user_kde_lock_screen
# expects it; it is included by that define and needs no parameters.
#
# Module dependencies: none.
class infra_populi::user_kde_lock_screen_common {

  $bindir = lookup('filesystem::bindir')

  file { "${bindir}/configure_lock_screen.sh":
    owner  => root,
    group  => root,
    mode   => '0755',
    source => 'puppet:///modules/infra_populi/user_kde_lock_screen/configure_lock_screen.sh',
  }

}
