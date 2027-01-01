# @summary Defines one Postfix lookup table: writes the file from its template and rebuilds the table when it changes.
#
# The title is the table's absolute path; the content is the template postfix_smtp_base/<basename>.erb. A change runs
# postmap and restarts postfix. Needs Package['postfix'] and Service['postfix'] in the catalog
# (infra_populi::postfix_smtp_base declares both).
#
# Module dependencies: puppetlabs-stdlib.
define infra_populi::postfix_smtp_base_config_file (
) {
  # Create a postfix hash config file and hash it

  # Get the name of the template to use
  $hash_template_name = basename($name)

  # Create/update the file to be hashed
  file {$name:
    ensure    => present,
    subscribe => Package['postfix'],
    # Ensure the exec is run
    notify    => [Exec["hash ${name}"], ],
    content   => template("infra_populi/postfix_smtp_base/${hash_template_name}.erb"),
    # Ensure it's owned by root:root
    owner     => 'root',
    group     => 'root',
    # Ensure only root can write
    mode      => 'u=rw,g=r,o=r',
  }
  # Hash the file and restart postfix
  exec {"hash ${name}":
    refreshonly => true,
    command     => "/usr/sbin/postmap ${name}",
    notify      => [Service['postfix'], ],
  }

}
