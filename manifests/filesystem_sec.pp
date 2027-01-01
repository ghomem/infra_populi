# @summary Defines one restriction of a set of commands to one group.
#
# Gives each path in $restricted_cmds owner root, group $restricted_group (by default sudo, wheel on RedHat) and mode
# $restricted_mode; for a path that is a link, the program it points to is changed.
#
# Module dependencies: none.
define infra_populi::filesystem_sec ( $restricted_cmds = '' , $restricted_group = '' , $restricted_mode = '0750' )
{
  $os_family = $facts['os']['family']
  
  if $restricted_group == '' {
    if $os_family == 'RedHat' {
      $restricted_group_real = 'wheel'
    } else {
      $restricted_group_real = 'sudo'
    }
  } else {
    $restricted_group_real = $restricted_group
  }

  # Manage the program a link points to, not the link (a link has no mode of its own)
  file { $restricted_cmds:
    links => follow,
    owner => root,
    group => $restricted_group_real,
    mode  => $restricted_mode,
  }

}

