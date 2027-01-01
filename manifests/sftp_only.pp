# @summary Defines an SFTP-only jail: one user limited to SFTP in one directory, and only from the given addresses.
#
# Adds sshd Match blocks: from a whitelisted address (any, if the list is empty) the user gets internal-sftp chrooted
# to the directory's parent, with no forwarding; from any other address the user is denied. It manages neither the
# user nor the directories.
#
# Module dependencies: puppetlabs-stdlib, saz-ssh.
define infra_populi::sftp_only(
  # Mandatory arguments
  String $user_name,
  # if the array is empty conections from any IP are allowed
  Array  $ip_whitelist,
  String $directory,
  # Option arguments
  # By default we use a umask to remove all permissions for others when creating files
  String $umask = '007',
  Enum['yes', 'no'] $password_authentication = 'no',
) {

  # Get the filepath of the parent directory
  $parent = dirname($directory)
  # Get the name of the (leaf) subdirectory
  $subdirectory = basename($directory)

  # parse the IPs lists into strings if ip_whitelist is not empty
  # if ip_whitelist is empty the ip_whitestring will be a string that allows any connection (*)
  if ($ip_whitelist == []) {
    $ip_whitestring = '*'
  }
  else {
    $ip_whitestring = join($ip_whitelist, ',')
    $ip_except_whitestring = join($ip_whitelist, ',!')
  }

  # declare the allow block
  ssh::server::match_block { "${user_name}, Address ${ip_whitestring}":
    type    => 'User',
    options => {
      'ChrootDirectory'        => $parent,
      # Place the user in the subdir and with the given umask
      'ForceCommand'           => "internal-sftp -d ${subdirectory} -u ${umask}",
      'PasswordAuthentication' => $password_authentication,
      'AllowTcpForwarding'     => 'no',
      'X11Forwarding'          => 'no',
    }
  }

  # Deny block is only declared if ip_whitelist is not empty
  if ($ip_whitelist != []) {
    # declare the deny block
    # SECURITY WARNING: the deny block must cover all cases not in the allow block
    # or else the user will get the general config when using some other IP!!!
    ssh::server::match_block { "${user_name}, Address *,!${ip_except_whitestring}":
      type    => 'User',
      options => {
        'DenyUsers' => $user_name,
      }
    }
  }
}
