# @summary Deploys a site's TLS key and certificate bundle for nginx, and restarts nginx when either changes.
#
# Declares infra_populi::ssl_base for service nginx with the given sslprefix. Needs Service['nginx'] declared elsewhere.
# Not with infra_populi::ssl_nginx_domain or ssl_postfix for the same sslprefix.
#
# Module dependencies: none.
class infra_populi::ssl_nginx (
  String $sslprefix
)
{

  infra_populi::ssl_base { 'infra_populi::ssl_base_nginx':
    myprefix      => $sslprefix,
    myservice     => 'nginx',
    myservicename => 'nginx'
  }

}
