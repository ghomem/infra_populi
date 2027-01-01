# @summary Defines one Zentyal (Samba AD) domain user with a given Samba password hash.
#
# Creates the user with create-user.pl unless pdbedit lists it, then sets its hash with set-user-samba-hash.sh unless
# Samba's sam.ldb already holds it. Needs both scripts in <filesystem::localdir>/bin or /usr/bin; this module does not
# install them.
#
# Module dependencies: none.
define infra_populi::user_samba( $myname = 'Dummy Dummier',
                                   $mysmbhash = '',
){
  $username = $title
  $localdir = lookup('filesystem::localdir')

  $separate_name = split($myname, ' ')
  $first_name    = $separate_name[0]
  $last_name     = $separate_name[-1]

  exec { "create zentyal user: ${username}":
    command => "create-user.pl $username ${first_name} ${last_name} ${mysmbhash}",
    user    => 'root',
    path    => "${localdir}/bin:/usr/bin",
    unless  => "pdbedit -Lw | grep -w ${username}",
  }

  exec { "set ${username} samba hash":
    command => "set-user-samba-hash.sh ${first_name} ${last_name} ${mysmbhash}",
    user    => 'root',
    path    => "${localdir}/bin:/usr/bin",
    unless  => "ldbsearch -H /var/lib/samba/private/sam.ldb sAMAccountName='${username}' unicodepwd | grep -w ${mysmbhash}",
    require => Exec["create zentyal user: ${username}"],
  }
}
