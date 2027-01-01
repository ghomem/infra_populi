node 'desktop-node01' {

  # The desktop's surface update list is filesystem_apt's own desktop list unless apt_surface_list names another one.
  class {'infra_populi::node_base_desktop':
    log_target               => 'logserver.example.com',
    firewall_strict_purge    => false,
    firewall_ignore_patterns => [ 'lxdbr0', 'docker' ],
  }

}
