# @summary Defines one nginx domain's TLS key and certificate bundle, and restarts nginx when either changes.
#
# Declares infra_populi::ssl_base for service nginx with the given sslprefix, optionally with Let's Encrypt file names.
# Needs Service['nginx'] declared elsewhere. Not with infra_populi::ssl_nginx or ssl_postfix for the same sslprefix.
#
# Module dependencies: none.
define infra_populi::ssl_nginx_domain (
  String $sslprefix,
  Boolean $letsencrypt_certificate = false,
)
{

  infra_populi::ssl_base { "ssl_${sslprefix}":
    myprefix                => $sslprefix,
    myservice               => 'nginx',
    myservicename           => 'nginx',
    letsencrypt_certificate => $letsencrypt_certificate,
  }

}
