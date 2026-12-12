# Puppet 8 migration: per-user Linux policies; exec uses the policy script's existing login check (HQ ruling). Plus one local change (policy B; rules/local_changes.md): #38: the script's login check and the exec's guard read logind's user state instead of `who`, which on Ubuntu 26.04 (no utmp) prints UIDs.
# Module dependencies: puppetlabs-stdlib 9.7.0 (file_line).
# Expected run-2 events: File[/opt/infra-populi/linux-policies/TMP/p8testuser.sh.tmp]; File_line[/opt/infra-populi/linux-policies/TMP/p8testuser.sh.tmp_0]; File_line[/opt/infra-populi/linux-policies/TMP/p8testuser.sh.tmp_1] — upstream resets the temporary script to its header and re-appends policy lines on every run; tidy skips the managed file. Exec[Execute linux policies for: p8testuser] — while the user is logged in, upstream runs the policies on every agent run.
### Purpose ########
# This defined type composes the <USERNAME>.sh script to execute the policies of a specific user

### Inputs ########
# - the user name 
# - an array of strings with the policies to be executed by the given user

### Outputs ########
# - a file with the linux policies available in:
# /usr/local/AS/linux-policies/USER/<USERNAME>.sh

### Dependencies ###
# classes: infra_populi::linux_policies_common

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
    # Local change #38: the script's login check, read from logind as the script now does (who prints UIDs on 26.04).
    onlyif      => "/usr/bin/loginctl show-user ${username} -p State --value 2>/dev/null | /bin/grep -qx -e active -e online",
    user        => $username,
    environment => [ "HOME=/home/${username}" ],
  }

}
