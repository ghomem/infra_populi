# @summary Defines one desktop user's scripts to mount and unmount their CIFS network shares.
#
# Writes shares<suffix>-mount.sh and shares<suffix>-unmount.sh to /home/<username>/Desktop, which it does not
# create; the first mounts the shares listed in shares as auth_user (by default the user running it), the second
# unmounts them.
#
# Module dependencies: none.
define infra_populi::mount_shares_desktop ($username = $title, $suffix = '',$shares = [], $explorer = 'True' , $symlinks = 'False', $delay = '0.5', $cache = 'True', $auth_user = '$USER' )
{
  $myusername = $username
  $desktop_dir = "/home/${myusername}/Desktop"
  file { "${desktop_dir}/shares${suffix}-mount.sh":
  mode    => '0755',
  owner   => 'root',
  group   => 'root',
  content => template('infra_populi/shares/shares.sh.erb'),
  }

  file { "${desktop_dir}/shares${suffix}-unmount.sh":
  mode    => '0755',
  owner   => 'root',
  group   => 'root',
  content => template('infra_populi/shares/unmount-shares.sh.erb'),
  }

}
