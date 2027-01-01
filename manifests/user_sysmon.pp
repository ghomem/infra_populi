# @summary Defines one monitoring user: a Thruk web login and a Naemon contact.
#
# Writes the user's password hash into /etc/thruk/htpasswd and a Naemon contact file in /etc/naemon/conf.d/contacts.
# Needs the naemon user and those directories, which it does not create; it does not reload Naemon.
#
# Module dependencies: citrin-htpasswd.
define infra_populi::user_sysmon( $myname = 'Dummy Dummier', $myhash = '', $myemail = 'dummy@localhost', $mygrouplist = [ ] ) {

  $myusername = $title

  # from module leinaddm-htpasswd
  $htpasswd_file = '/etc/thruk/htpasswd'
  htpasswd { $myusername : cryptpasswd => $myhash, target => $htpasswd_file }

  file { "/etc/naemon/conf.d/contacts/${myusername}.cfg":
  mode    => '0664',
  owner   => 'naemon',
  group   => 'naemon',
  content => template('infra_populi/users/sysmon_contact.erb'),
  }

}

