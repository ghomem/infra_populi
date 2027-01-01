# @summary Provides the shared files that run each desktop user's Linux policy script at log-in.
#
# Deploys the linux-policies tree, with its runner COMMON/execute_linux_policies_user.sh, to
# <filesystem::localdir>/linux-policies, and an XDG autostart entry that starts the runner at each desktop log-in.
#
# Module dependencies: none.
class infra_populi::linux_policies_common {

  #Find out the linux policies installation directory
  $localdir = lookup('filesystem::localdir')
  $linux_policies_dir = "${localdir}/linux-policies"

  #Create the linux-policies directory and basic files
  file { "${linux_policies_dir}":
    mode    => '0644',
    owner   => 'root',
    group   => 'root',
    ensure  => directory,
    recurse => true,
    source  => "puppet:///modules/infra_populi/linux-policies/",
  }

  # Files needed to execute the policies on user login
  file { "/etc/xdg/autostart/linux-policies-user.desktop":
    mode      => '0644',
    owner     => 'root',
    group     => 'root',
    content   => template('infra_populi/linux-policies/autostart.desktop.erb'),
  }
  file { "${linux_policies_dir}/COMMON/execute_linux_policies_user.sh":
    mode      => '0755',
    owner     => 'root',
    group     => 'root',
    content   => template('infra_populi/linux-policies/execute_linux_policies_user.sh.erb'),
  }

}

