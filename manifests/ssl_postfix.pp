# @summary Deploys the TLS key and certificate bundle for postfix, and restarts postfix when either changes.
#
# Declares infra_populi::ssl_base for service postfix with the given sslprefix; letsencrypt_certificate chooses the
# Let's Encrypt file names. infra_populi::postfix_smtp_base declares it and Service['postfix'].
# Not with infra_populi::ssl_nginx or ssl_nginx_domain for the same sslprefix.
#
# Module dependencies: none.
class infra_populi::ssl_postfix (
  String $sslprefix,
  Boolean $letsencrypt_certificate,
){
  infra_populi::ssl_base { 'postfix ssl config':
    myprefix                => $sslprefix,
    myservice               => 'postfix',
    myservicename           => 'postfix',
    letsencrypt_certificate => $letsencrypt_certificate,
  }
}
