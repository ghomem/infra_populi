# @summary Defines one desktop user who is also a sudoer, with the KDE screen lock.
#
# Declares infra_populi::user_base with mygrouplist plus the user's own group, cdrom, dip, plugdev, lp, lpadmin,
# sambashare, adm and sudo, and infra_populi::user_kde_lock_screen with the lock timeout and grace; the home is
# /home/<title>. Not with user, user_sudoer or user_desktop for one name, nor in node_base_desktop's screenlock_users.
#
# Module dependencies: none.
define infra_populi::user_desktop_sudoer( $myname = 'Dummy Dummier', $myhash = '', $mykey = 'dummykey', $mygrouplist = [ ], $ignorekey = false, $myppsigs = '', $myppwrapped = '', $screenlock_timeout_minutes = 5, $screenlock_grace_seconds = 0, String $myhomemode = '', String $user_shell = '/bin/bash') {

  $grouplist = flatten( [ $mygrouplist, [ $title, 'cdrom', 'dip', 'plugdev', 'lp', 'lpadmin', 'sambashare', 'adm', 'sudo' ] ] )
  infra_populi::user_base { $title : myname => $myname, myhash => $myhash , mykey => $mykey, mygrouplist => $grouplist, ignorekey => $ignorekey, myppsigs => $myppsigs, myppwrapped => $myppwrapped, myhomemode => $myhomemode, user_shell => $user_shell }

  infra_populi::user_kde_lock_screen { $title : screenlock_timeout_minutes => $screenlock_timeout_minutes, screenlock_grace_seconds => $screenlock_grace_seconds }

}
