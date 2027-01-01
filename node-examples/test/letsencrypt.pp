node 'letsencrypt-test' {

  # Let's Encrypt certificates obtained on the master (the wiki's Let's Encrypt page, step 3), as written there
  class { 'infra_populi::letsencrypt_base':
    email    => 'admin1@example.com',
    domains  => ['example.com'],
    provider => 'digitalocean',
  }
  # *.example.com and example.com, in files named star.example.com
  infra_populi::letsencrypt_certificate { 'star.example.com':
    domain           => '*.example.com',
    certificate_path => 'star.example.com',
    include_root     => true,
    provider         => 'digitalocean',
    require          => Class['infra_populi::letsencrypt_base'],
  }
  # one name, named after it
  infra_populi::letsencrypt_certificate { 'www.example.com':
    domain   => 'www.example.com',
    provider => 'digitalocean',
    require  => Class['infra_populi::letsencrypt_base'],
  }
  # one name, under a name of its own
  infra_populi::letsencrypt_certificate { 'www2':
    domain           => 'www2.example.com',
    certificate_path => 'www2',
    provider         => 'digitalocean',
    require          => Class['infra_populi::letsencrypt_base'],
  }

}
