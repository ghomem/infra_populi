# @summary Defines one normal user, with a password hash, an SSH key and the given groups.
#
# Declares infra_populi::user_base for the user with the given hash, key, groups, home, home mode and shell.
# Not with infra_populi::user_sudoer, user_desktop or user_desktop_sudoer for the same name.
#
# Module dependencies: none.
define infra_populi::user( $myname = 'Dummy Dummier', $myhash = '', $mykey = 'dummykey', $mygrouplist = [ ], $myhome = '', String $myhomemode = '', String $user_shell = '/bin/bash') {

  infra_populi::user_base { $title : myname => $myname, myhash => $myhash , mykey => $mykey, mygrouplist => $mygrouplist, myhome => $myhome, myhomemode => $myhomemode, user_shell => $user_shell }

}

