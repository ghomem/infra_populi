# NGINX Frontend

You end up with nginx on a node in front of your web application: HTTPS for `example.com` and `www.example.com` with
your certificate, plain HTTP redirected to HTTPS, and a 404 for any other name.

## You need

- [ ] A node registered with [[Node Configuration]], and a terminal on the master (your account, with sudo).
- [ ] Your application listening on the node or a machine it reaches (e.g. `127.0.0.1:8080`), over HTTP.
- [ ] The domain and `www.` before it resolving to the node.
- [ ] A certificate for both names, its key and its intermediate certificates, in place on the master as
      [[SSL for NGINX]] steps 1-2 put them (or a Let's Encrypt certificate: [[Let's Encrypt certificates]]).
- [ ] Clients that speak TLS 1.3: by default the frontend accepts nothing older (TLS 1.2 too: see Parameters).

## 1. On the master: the values

Edit the values, then paste them in the master's terminal:

```bash
NODENAME=node1        # the node's name
PROJECT=project1      # the directory of its node statement (Node Configuration, step 1)
```

## 2. On the master: add the frontend to the node statement

```bash
sudo -u deployment nano "/home/deployment/nodes/$PROJECT/$NODENAME.pp"
```

Add these lines inside the node's braces, before its last `}`, with your domain, your certificate's file prefix and
your application's address:

```puppet
  include infra_populi::nginx_base
  class { 'infra_populi::nginx_frontend':
    domain                   => 'example.com',
    frontend_sslprefix       => 'example.com',
    backend_hosts_and_ports  => ['127.0.0.1:8080'],
    backend_protocol         => 'http',
    # a page for your monitoring server at NODENAME.monitoring.example.com (remove the line if you need none)
    server_monitoring_create => true,
  }
  include infra_populi::firewall_addon_web
```

`frontend_sslprefix` names the certificate files on the master (`example.com.key`, `example.com.crt`,
`example.com.intermediate.crt`); the class copies them to the node. `firewall_addon_web` opens TCP 80 and 443 in the
node's firewall. Save and close the editor.

## 3. On the node: run the agent

```bash
sudo puppet agent -t
```

It ends with `Notice: Applied catalog in ... seconds` and no `Error:` line. On Ubuntu 26.04, run it once more: that
run adds `http2 off;` to nginx's servers and reloads nginx; the next one changes nothing.

## 4. On the node: check

Edit the value, then paste it in the node's terminal:

```bash
DOMAIN=example.com      # the domain of step 2
```

Then paste:

```bash
for h in "$DOMAIN" "www.$DOMAIN"; do
  curl -s -o /dev/null --max-time 5 --resolve "$h:80:127.0.0.1" -w '%{http_code} %{redirect_url}\n' "http://$h/"
done
curl -sk -o /dev/null --max-time 5 --resolve "unknown.invalid:443:127.0.0.1" -w '%{http_code}\n' https://unknown.invalid/
```

You see `301 https://example.com/` and `301 https://www.example.com/` (your domain): plain HTTP goes to HTTPS on the
same name. Then `404`: a name the frontend does not serve. Open `https://www.example.com` in a browser for your
application.

## More applications on the same node

Declare the class once, for the first application, and the define for each other one. With `manage_ssl => true` the
define copies its own certificate (files named by its `frontend_sslprefix`):

```puppet
  infra_populi::nginx_frontend_domain { 'chat.example.com':
    domain                  => 'chat.example.com',
    frontend_sslprefix      => 'chat.example.com',
    backend_hosts_and_ports => ['127.0.0.1:8081'],
    backend_protocol        => 'http',
    manage_ssl              => true,
  }
```

It serves `chat.example.com` and `www.chat.example.com`. For the name alone, add
`redirect_http_www_to_https_www_create => false` and `server_https_www_create => false`. When two sites share one
certificate, declare its files once: see "One certificate for several sites" in [[SSL for NGINX]].

Only one server on a node may answer unknown names: the class creates it. Static sites on the same node: the define of
[[NGINX Static server]], or its class with `server_default_create => false`.

## If a step stops

- **`Could not find resource 'Infra_populi::Ssl_nginx_domain[...]'`:** HTTPS is on and nothing declares the
  certificate under that prefix: `manage_ssl => false` needs the certificate declared elsewhere ([[SSL for NGINX]]).
- **`Duplicate declaration: Infra_populi::Ssl_nginx_domain[...]`:** two sites with `manage_ssl => true` share one
  prefix: keep it on one of them, or declare the certificate once ([[SSL for NGINX]]).
- **The agent cannot get `puppet:///extra_files/ssl/...`:** the certificate files are not on the master under that
  prefix (see [[SSL for NGINX]], step 2).
- **The browser gets 502 or 504:** nginx does not reach the application at `backend_hosts_and_ports`.

## Parameters

`infra_populi::nginx_frontend` (class) and `infra_populi::nginx_frontend_domain` (define). The class creates the
default server and the monitoring page; the rest is the define's, which the class declares for its domain.

| parameter | default | what it does |
|---|---|---|
| `domain` | required | the site's name; it is served as `domain` and `www.domain` |
| `backend_hosts_and_ports` | required | the application, `['host:port', ...]` (several: nginx balances between them) |
| `backend_protocol` | required | `'http'` or `'https'`, how nginx talks to the application |
| `frontend_sslprefix` | `''` | the certificate's file prefix on the master ([[SSL for NGINX]]) |
| `enable_ssl` | `true` | `false`: HTTP only, no certificate |
| `manage_ssl` | class `true`, define `false` | copy the certificate to the node |
| `letsencrypt_certificate` | `false` | the certificate has Let's Encrypt's file names ([[Let's Encrypt certificates]]) |
| `decorate_naked` | `false` | `true`: `domain` redirects to `https://www.domain`, which serves the application |
| `redirect_http_www_to_https_www_create` | `true` | (define) create the `http://www.domain` redirect |
| `server_https_www_create` | `true` | (define) serve `https://www.domain` |
| `server_default_create` | `true` | (class) create the server that answers unknown names |
| `redirect_default` | `false` | (class) that server redirects to `https://www.domain` instead of answering 404 |
| `server_monitoring_create` | `false` | (class) an HTTP page `NODENAME.monitoring.domain` that answers `Hello World!`, nginx's status at `/nginx_status` for the node itself, and a check script in `<localdir>/bin` |
| `ip_whitelist` | `[]` | addresses or networks that may connect; empty: everyone |
| `security_headers` | `false` | add X-Frame-Options, X-Content-Type-Options, X-XSS-Protection and Strict-Transport-Security |
| `x_frame_options_value` | `'SAMEORIGIN'` | (define) the X-Frame-Options value |
| `domain_backend_set_headers` | `[]` | headers set on the requests to the application, e.g. `['X-Example value']` |
| `domain_backend_pass_suffix` | `''` | a path the requests to the application get in front of theirs |
| `www_fix_redirect` | `false` | turn the application's plain-HTTP redirects into HTTPS ones |
| `redirects_external_prevented`, `redirects_external_location`, `redirects_external_whitelisted` | `false`, `'forbidden-external-redirect'`, `[]` | send the application's redirects to other sites to a local page instead, except to the listed ones |
| `redirects_external_prevented_adhoc_config` | `[]` | (define) raw nginx lines for that case |
| `proxy_locations_adhoc_config` | `[]` | raw nginx lines for the main location, each ending with `;` |
| `proxy_locations_ignore_headers` | `[]` | (define) headers of the application's answers that nginx ignores |
| `proxy_locations_others_config` | `[]` | more locations, each a hash with `location` and puppet-nginx location parameters |
| `proxy_read_timeout`, `proxy_connect_timeout`, `proxy_send_timeout` | `'90s'` each | how long nginx waits for the application |
| `dynamic_dns_resolution`, `resolver` | `false`, `['127.0.0.53 valid=10s']` | look the application's name up again while running |
| `use_compact_log_format` | `false` | the shorter access log format |
| `servers_create` | `true` | `false` removes the site's servers |
| `base_ssl_protocols_prefix`, `additional_ssl_protocols` | `['TLSv1.3']`, `[]` | the TLS versions; `['TLSv1.2', 'TLSv1.3']` also accepts TLS 1.2 |
| `base_ssl_ciphers_prefix`, `additional_ssl_ciphers`, `base_ssl_ciphers_suffix`, `base_ssl_ecdh_curve` | (long list), `[]`, `'!DSS:!EXPORT'`, `'auto'` | the TLS 1.2 ciphers and curve |
