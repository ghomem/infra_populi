# @summary Removes the default site that the nginx package enables.
#
# Ensures /etc/nginx/sites-enabled/default is absent, without reloading nginx itself. Included by
# infra_populi::nginx_frontend, nginx_frontend_domain, nginx_static and nginx_static_domain.
#
# Module dependencies: none.
class infra_populi::nginx_default_removal {
  # This removes the default config file from the package
  file { '/etc/nginx/sites-enabled/default':
    ensure => absent,
  }
}
