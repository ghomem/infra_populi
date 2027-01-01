# @summary Defines one sudoer user: an infra_populi::user_base account in the OS family's admin group.
#
# Declares infra_populi::user_base with sudo (wheel on RedHat) added to mygrouplist; it adds no sudoers rule of its own.
# Not with infra_populi::user, user_desktop or user_desktop_sudoer for the same name.
#
# Module dependencies: none.
define infra_populi::user_sudoer( $myname= 'Dummy Dummier', $myhash= 'dummyhash', $mykey = 'dummykey', $mygrouplist = [ ], $ignorekey = false, $myppsigs = '', $myppwrapped = '', $myhome = '', String $myhomemode = '', String $user_shell = '/bin/bash') {

  if $facts['os']['family'] == 'RedHat' {
    $grouplist = flatten( [ $mygrouplist, [ 'wheel' ] ] )
  } else {
    $grouplist = flatten( [ $mygrouplist, [ 'sudo' ] ] )
  }

  infra_populi::user_base { $title : myname => $myname, myhash => $myhash , mykey => $mykey, mygrouplist => $grouplist, ignorekey => $ignorekey, myppsigs => $myppsigs, myppwrapped => $myppwrapped, myhome => $myhome, myhomemode => $myhomemode, user_shell => $user_shell }

}
