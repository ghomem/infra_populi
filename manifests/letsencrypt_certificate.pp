# @summary Defines one Let's Encrypt certificate for a domain, obtained by certbot through a DNS challenge.
#
# Declares letsencrypt::certonly for domain (plus its parent domain with include_root) through the DigitalOcean or
# Hetzner DNS plugin and credentials_path; certbot names it certificate_path (domain by default).
# infra_populi::letsencrypt_base installs the plugin and writes the credentials file at the same default path.
#
# Module dependencies: puppet-letsencrypt.
define infra_populi::letsencrypt_certificate (
  String  $domain,
  String  $credentials_path = "${lookup('filesystem::etcdir')}/dns-creds.ini",
  String  $certificate_path = '',
  Boolean $include_root = false,
  Enum['digitalocean', 'hetzner'] $provider,
) {
  if ( ! empty($certificate_path) ) {
    $final_certificate_path = $certificate_path
  } else {
    $final_certificate_path = $domain
  }

  # inlude the root domain in the request
  if ( $include_root == true ) {
    # according to the docs splitting with a special char requires escaping
    $components  = split($domain, '\.')
    $root_domain = join($components[1,-1], '.')
    $domain_list = [$domain, $root_domain]
  }
  else {
    $domain_list = [$domain]
  }

  if $provider == 'digitalocean' {
    $additional_args = ['--dns-digitalocean', "--dns-digitalocean-credentials ${credentials_path}"]
  } else {
    $additional_args = ['--authenticator dns-hetzner', "--dns-hetzner-credentials ${credentials_path}"]
  }

  # the certificates are stored in /etc/letsencrypt/live/${final_certificate_path}
  # cert_name, so certbot stores the certificate under this name; the module's default is the first
  # domain, which put the wildcard '*.example.com' in live/example.com
  letsencrypt::certonly { $final_certificate_path:
    cert_name       => $final_certificate_path,
    domains         => $domain_list,
    custom_plugin   => true,  # removes the -a argument, add the other arguments with additional_args
    additional_args => $additional_args,
  }
}
