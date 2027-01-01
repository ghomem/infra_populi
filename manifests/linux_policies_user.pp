# @summary Defines one user's Linux policy script and runs it as that user while they are logged in.
#
# Builds <filesystem::localdir>/linux-policies/USER/<username>.sh from the policies lines and runs it as the user
# through the common runner while logind shows them active or online. Needs linux_policies_common and an existing user.
# Every agent run reports the rebuild of its temporary script and, while the user is logged in, the policy run.
#
# Module dependencies: puppetlabs-stdlib.
define infra_populi::linux_policies_user (
  # the user name
  $username,
  # an array of strings providing the policies to be executed by this user
  $policies,
) {

  #Find out the policies scripts full paths
  $localdir = lookup('filesystem::localdir')
  $linux_policies_dir = "${localdir}/linux-policies"
  $policies_script_exec = "${linux_policies_dir}/COMMON/execute_linux_policies_user.sh"
  $policies_script = "${linux_policies_dir}/USER/${username}.sh"
  $policies_script_tmp = "${linux_policies_dir}/TMP/${username}.sh.tmp"

  #Create the policies script <username>.sh.tmp
  file { "${policies_script_tmp}":
    mode      => '0700',
    owner     => $username,
    group     => $username,
    show_diff => false,
    loglevel  => debug, # We need to hide the reporing on agent run, otherwise the agent
                        # will report every time that this file changed because this file
                        # is generated dinamically.
    backup    => false, # Avoid this file being 'filebucketed' so we get rid of another
                        # couple of lines of noise in the agent run, this setting should
                        # do no harm for this particular file, because it's just a
                        # temporary file.
    content   => template('infra_populi/linux-policies/puppet_header.sh.erb')
  }

  #Add the policies to <username>.sh.tmp for this particular user
  $policies.each |$i, String $policy| {
    file_line { "${policies_script_tmp}_${i}":
      ensure    => present,
      path      => "${policies_script_tmp}",
      loglevel  => debug, # hide the reporting on the agent run to have a cleaner stdout
      line      => $policy,
      require   => File["${policies_script_tmp}"],
      before    => File["${policies_script}"],
    }
  }

  #Copy the policies script to its final destination
  file { "${policies_script}":
    mode      => '0700',
    owner     => $username,
    group     => $username,
    source    => $policies_script_tmp,
  }

  #Delete the temporary file once we are done
  tidy { "${policies_script_tmp}":
    path => "${policies_script_tmp}"
  }

  #Execute the policies on agent run if the user is logged in
  exec { "Execute linux policies for: ${username}" :
    command     => "${policies_script_exec} puppet-agent",
    # The script's login check, read from logind as the script now does (who prints UIDs on 26.04).
    onlyif      => "/usr/bin/loginctl show-user ${username} -p State --value 2>/dev/null | /bin/grep -qx -e active -e online",
    user        => $username,
    environment => [ "HOME=/home/${username}" ],
  }

}
