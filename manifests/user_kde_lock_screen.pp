# @summary Defines one user's KDE screen lock: lock after an idle timeout, with a grace period.
#
# Includes infra_populi::user_kde_lock_screen_common and runs its script as the user (the title) with the timeout and
# grace, unless the script's check finds them set. Needs the user to exist. user_desktop, user_desktop_sudoer and
# node_base_desktop's screenlock_users already declare it for their users.
#
# Module dependencies: none.
define infra_populi::user_kde_lock_screen(
  Integer $screenlock_timeout_minutes = 5,
  Integer $screenlock_grace_seconds   = 0,
) {

  include infra_populi::user_kde_lock_screen_common

  $myusername = $title
  $bindir = lookup('filesystem::bindir')

  exec { "configure_lock_screen.sh ${myusername}" :
    command => "${bindir}/configure_lock_screen.sh ${screenlock_timeout_minutes} ${screenlock_grace_seconds}",
    user    => $myusername,
    require => File["${bindir}/configure_lock_screen.sh"],
    unless  => "${bindir}/configure_lock_screen.sh ${screenlock_timeout_minutes} ${screenlock_grace_seconds} --check",
  }

}
