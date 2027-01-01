# @summary Defines the locking of one existing Hashman user.
#
# Locks the user with Hashman's pp_auth.py unless the user's hash in Hashman's hashes.pp is already locked. Needs
# infra_populi::hashman_base and Hiera hashman::bindir and hashman::dbdir; it does not create the user.
#
# Module dependencies: none.
define infra_populi::user_lock( ){

  $myuser = $title
  $hashmandir = lookup('hashman::bindir')
  $hashmandb = lookup('hashman::dbdir')

  exec { "user_lock_${myuser}":
  # the last part is to avoid E_ERR on already locked users
  command => "${hashmandir}/common/pp_auth.py lock ${myuser} DUMMYARG; exit 0",
  unless => "/bin/grep -Eq \"^[[:space:]]*[\$]${myuser}_pwd_hash[[:space:]]*=[[:space:]]*'!\" ${hashmandb}/hashes.pp",
  require =>  Class[ 'infra_populi::hashman_base' ],
  }

}
