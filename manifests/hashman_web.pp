# Puppet 8 migration: release-0.9.10 manifest, plus two local changes (policy B; rules/local_changes.md #2, #40): the backend binds 127.0.0.1:8080, nginx's only upstream, and the unit file notifies the service so a running master is rebound (#2, HQ batch-10 ruling 6); the recursive copy of the web code leaves gunicorn's control socket alone, which gunicorn 25 (Ubuntu 26.04) creates in that directory (#40, HQ 2026-12-13 ruling 1).
# Module dependencies: none of its own; through infra_populi::nginx_frontend: puppet-nginx 8.4.0 (nginx::resource::*), puppetlabs-host_core 1.3.0 (vendored with Puppet 8.24.2; host).
# Expected run-2 events: Notify[Generated Upstream members for *] — declared by the infra_populi::nginx_frontend_domain that the infra_populi::nginx_frontend this class declares declares (baseline `notify { ...: loglevel => 'debug' }`); a notify reports its message on every run.
# Expected run-2 events: ubuntu2604:Concat[/etc/nginx/sites-available/default.conf]; ubuntu2604:Concat[/etc/nginx/sites-available/https_www.puppet.example.com.conf]; ubuntu2604:Service[nginx] — on Ubuntu 26.04 only (HQ 2026-12-12 ruling 1), first-run convergence: the infra_populi::nginx_frontend this class declares renders `http2 off;` in its SSL servers once puppet-nginx 8.4.0's nginx_version fact exists (run 2; init.pp:447, server_ssl_settings.erb:4-5), and nginx reloads; run 3 is clean.
### Purpose ########
# This class provides the web interface to Hashman

### Outputs ########
# - python based web server httpserver.py and related utils
# - systemd service

### Inputs #########
# - the certificate, intermediate certificates and key should be in the expected input location (see our ssl_nginx class)

### Dependencies ###
#  packages: nginx, python, python3-flask, gunicorn
#
#  classes:
#    infra_populi::nginx_frontend
#    infra_populi::ssl_nginx
#    infra_populi::hashman
#
#  hiera: see below
class infra_populi::hashman_web (
  $letsencrypt_certificate = false,
) {

  $hashmandir             = lookup('hashman::bindir')
  $logdir                 = lookup('hashman::logdir')
  $address                = lookup('hashman::address')
  $hashmancustomname      = lookup('hashman::customname')
  $hashmancompany         = lookup('hashman::company')
  $companywebsite         = lookup('hashman::companywebsite')
  $localdir               = lookup('filesystem::localdir')
  $sslprefix              = lookup('hashman::sslprefix')
  $hashmancompanylogo     = lookup( { 'name' => 'hashman::companylogo', 'default_value' => 'img/logo.png' } )
  $hashmancompanylogomail = lookup( { 'name' => 'hashman::companylogomail', 'default_value' => 'img/logo-email.png' } )
  $client_side_timeout    = lookup( { 'name' => 'hashman::client_side_timeout', 'default_value' => 600 } )
  $server_side_timeout    = lookup( { 'name' => 'hashman::server_side_timeout', 'default_value' => 1800 } )
  $session_expiration     = lookup( { 'name' => 'hashman::active_session_expiration', 'default_value' => 'False' } )

  # get minpassword len and relax pass requirements vars
  $minpasswordlen = lookup({ name => 'hashman::minpasswordlen' , default_value => '6' })
  $relaxpassword  = lookup({ name => 'hashman::relaxpassword'  , default_value => true })

  $basemsg_l = 'For security reasons passwords must avoid dictionary words and must mix numbers with '
  $basemsg_r = join ( ['letters and symbols. The minimum password size is ', $minpasswordlen, ' characters. Allowed symbols are !?#$%&*@+-._=;:|/' ] )

  if ( $relaxpassword != true )
  {
    $basemsg_m = 'uppercase letters, lowercase '
  }
  else
  {
    $basemsg_m = ''
  }

  # used by httpserver.py and customvalidation.js
  $strpassmsg = join ( [ $basemsg_l, $basemsg_m, $basemsg_r ] )

  # hashman web facing code, recursive copy
  file { "${hashmandir}/httpserver/":
    ensure  => directory,
    source  => 'puppet:///modules/infra_populi/hashman/httpserver',
    recurse => true,
    # Local change #40 (HQ 2026-12-13 ruling 1): gunicorn 25 (Ubuntu 26.04) opens its control socket gunicorn.ctl (0600)
    # in its working directory, this tree; managed, it got 0644 and restarted hashman on every agent run
    ignore  => ['gunicorn.ctl'],
    mode    => '0644',
    owner   => 'root',
    group   => 'root',
    notify  => Service[ 'hashman' ],
    require =>  Class[ 'infra_populi::hashman_base' ],
  }

  # this file is outside the tree because it has configurable parameters
  file { "${hashmandir}/httpserver/httpserver.py":
    mode    => '0755',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/hashman/httpserver/httpserver.py.erb'),
    require => File[ "${hashmandir}/httpserver" ],
    notify  => Service[ 'hashman' ],
  }

  # same for this one
  file { "${hashmandir}/httpserver/static/js/customvalidation.js":
    mode    => '0755',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/hashman/httpserver/static/js/customvalidation.js.erb'),
    require => File[ "${hashmandir}/httpserver" ],
    notify  => Service[ 'hashman' ],
  }

  # same for this one
  file { "${hashmandir}/httpserver/templates/next.html":
    mode    => '0755',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/hashman/httpserver/templates/next.html.erb'),
    require => File[ "${hashmandir}/httpserver" ],
    notify  => Service[ 'hashman' ],
  }


  file { "${hashmandir}/httpserver/static/img/":
    ensure => directory,
    mode   => '0755',
    owner  => 'root',
    group  => 'root',
  }

  if $hashmancompanylogo == 'img/logo.png' {
    # this file is outside the tree because we don't want it to be overwritten
    file { "${hashmandir}/httpserver/static/img/logo.png":
      mode    => '0644',
      owner   => 'root',
      group   => 'root',
      replace => 'yes',
      source  => 'puppet:///modules/infra_populi/hashman/extra/logo.png',
      require => File[ "${hashmandir}/httpserver", "${hashmandir}/httpserver/static/img/" ],
    }
  } else {
    file { "${hashmandir}/httpserver/static/img/logo.png":
      mode    => '0644',
      owner   => 'root',
      group   => 'root',
      replace => 'yes',
      source  => "${hashmancompanylogo}",
      require => File[ "${hashmandir}/httpserver", "${hashmandir}/httpserver/static/img/" ],
    }
  }

  if $hashmancompanylogomail == 'img/logo-email.png' {
    # this file is outside the tree because we don't want it to be overwritten
    file { "${hashmandir}/httpserver/static/img/logo-email.png":
      mode    => '0644',
      owner   => 'root',
      group   => 'root',
      replace => 'yes',
      source  => 'puppet:///modules/infra_populi/hashman/extra/logo-email.png',
      require => File[ "${hashmandir}/httpserver", "${hashmandir}/httpserver/static/img/" ],
    }
  } else {
    file { "${hashmandir}/httpserver/static/img/logo-email.png":
      mode    => '0644',
      owner   => 'root',
      group   => 'root',
      replace => 'yes',
      source  => "${hashmancompanylogomail}",
      require => File[ "${hashmandir}/httpserver", "${hashmandir}/httpserver/static/img/" ],
    }
  }

  file { "${hashmandir}/httpserver/static/img/valid.png":
    mode    => '0644',
    owner   => 'root',
    group   => 'root',
    replace => 'no',
    source  => 'puppet:///modules/infra_populi/hashman/extra/valid.png',
    require => File[ "${hashmandir}/httpserver", "${hashmandir}/httpserver/static/img/" ],
  }

  # the log directory
  file { $logdir:
    ensure => directory,
    mode   => '0644',
    owner  => 'root',
    group  => 'root',
  }

  # the systemd startup script
  file { '/lib/systemd/system/hashman.service':
    mode    => '0644',
    owner   => 'root',
    group   => 'root',
    content => template('infra_populi/hashman/hashman.service.erb'),
    notify  => Service['hashman'],
  }

  package { [ 'gunicorn', 'python3-flask' ]: ensure => present, }

  service { 'hashman':
    ensure   => running,
    provider => 'systemd',
    enable   => true,
    require  => File[ '/lib/systemd/system/hashman.service', "${hashmandir}/httpserver/httpserver.py" ],
  }

  # nginx - we use our own nginx configuration class

  class {'infra_populi::nginx_frontend':
    domain                     => $address,
    frontend_sslprefix         => $sslprefix,
    backend_hosts_and_ports    => ['127.0.0.1:8080', ],
    backend_protocol           => 'http',
    domain_backend_pass_suffix => '',
    www_fix_redirect           => true,
    redirect_default           => false,
    decorate_naked             => false,
    letsencrypt_certificate    => $letsencrypt_certificate,
  }

}
