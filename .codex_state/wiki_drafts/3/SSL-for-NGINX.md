# SSL for NGINX

You end up with nginx on a node serving HTTPS with your certificate, which Puppet copies from the master to the node
(and copies again, restarting nginx, whenever it changes on the master).

The same files serve [[NGINX Static server]] and [[NGINX Frontend]]; this page shows the static server, and at the
end one certificate shared by a frontend and a static server.

## You need

- [ ] A node registered with [[Node Configuration]], and a terminal on the master (your account, with sudo).
- [ ] The site's name resolving to the node.
- [ ] A certificate for that name: its key, the certificate, and the chain of intermediate certificates, each in PEM
      format, copied to your home directory on the master. (A Let's Encrypt certificate instead:
      [[Let's Encrypt certificates]].)

## 1. On the master: the values

Edit the values, then paste them in the master's terminal:

```bash
NODENAME=node1                         # the node's name
PROJECT=project1                       # the directory of its node statement (Node Configuration, step 1)
PREFIX=files.example.com               # the certificate's file prefix (usually the site's name)
KEYFILE=~/files.example.com.key        # your certificate's key
CERTFILE=~/files.example.com.crt       # your certificate
CHAINFILE=~/chain.crt                  # the intermediate certificates
```

## 2. On the master: put the certificate in place

```bash
D=/etc/puppetlabs/puppet/extra_files/ssl
sudo install -o root -g puppet -m 0640 "$KEYFILE" "$D/$PREFIX.key"
sudo install -o root -g puppet -m 0644 "$CERTFILE" "$D/$PREFIX.crt"
sudo install -o root -g puppet -m 0644 "$CHAINFILE" "$D/$PREFIX.intermediate.crt"
sudo openssl x509 -noout -ext subjectAltName -in "$D/$PREFIX.crt"
```

The last line shows the certificate's names, e.g. `DNS:files.example.com`.

## 3. On the master: add the HTTPS site to the node statement

```bash
sudo -u deployment nano "/home/deployment/nodes/$PROJECT/$NODENAME.pp"
```

Add these lines inside the node's braces, before its last `}`, with your domain, directory and prefix:

```puppet
  include infra_populi::nginx_base
  infra_populi::nginx_static_domain { 'files.example.com':
    domain            => 'files.example.com',
    www_root          => '/var/www/html',
    ssl               => true,
    static_sslprefix  => 'files.example.com',
    manage_ssl        => true,
    redirect_to_https => true,
  }
  include infra_populi::firewall_addon_web
```

`manage_ssl => true` copies the certificate named by `static_sslprefix`; `redirect_to_https` sends plain HTTP to
HTTPS. Save and close the editor.

## 4. On the node: run the agent

```bash
sudo puppet agent -t
```

It ends with `Notice: Applied catalog in ... seconds` and no `Error:` line. On Ubuntu 26.04, run it once more: that
run adds `http2 off;` to nginx's HTTPS servers and reloads nginx; the next one changes nothing.

## 5. On the node: check

Edit the values, then paste them in the node's terminal:

```bash
DOMAIN=files.example.com      # the site's name
PREFIX=files.example.com      # the certificate's file prefix
```

Then paste:

```bash
curl -sS -o /dev/null -w '%{http_code} %{redirect_url}\n' -H "Host: $DOMAIN" http://127.0.0.1/
openssl s_client -connect 127.0.0.1:443 -servername "$DOMAIN" -verify_hostname "$DOMAIN" -partial_chain \
  -CAfile "/etc/ssl/certs/$PREFIX.nginx.bundle.crt" -verify_return_error </dev/null 2>&1 | grep -E '^Verification( error)?:'
```

You see `301 https://files.example.com/` (your domain), then `Verification: OK`: nginx serves your certificate for
that name.

## Where the files go

| | on the master, in `/etc/puppetlabs/puppet/extra_files/ssl/` | on the node |
|---|---|---|
| key | `PREFIX.key` | `/etc/ssl/private/PREFIX.key` (root, 0600); RHEL: `/etc/pki/tls/private/PREFIX.key` |
| certificate | `PREFIX.crt` | `/etc/ssl/certs/PREFIX.nginx.bundle.crt` (root, 0644): the certificate, then the chain |
| chain | `PREFIX.intermediate.crt` | (in the bundle) |
| with `letsencrypt_certificate => true` | `PREFIX-key.pem`, `PREFIX.pem`, `PREFIX-chain.pem` | `PREFIX-key.pem` and `PREFIX.nginx.bundle.pem`, in the same directories |

A new certificate on the master reaches the node at its next agent run, which restarts nginx.

## One certificate for several sites

A certificate that holds several names (e.g. `example.com`, `www.example.com` and `files.example.com`) is declared once
on the node, and every site names it with `manage_ssl => false`:

```puppet
  include infra_populi::nginx_base
  infra_populi::ssl_nginx_domain { 'example.com':
    sslprefix => 'example.com',
  }
  class { 'infra_populi::nginx_frontend':
    domain                  => 'example.com',
    frontend_sslprefix      => 'example.com',
    backend_hosts_and_ports => ['127.0.0.1:8080'],
    backend_protocol        => 'http',
    manage_ssl              => false,
  }
  infra_populi::nginx_static_domain { 'files.example.com':
    domain           => 'files.example.com',
    www_root         => '/var/www/html',
    ssl              => true,
    static_sslprefix => 'example.com',
    manage_ssl       => false,
  }
  include infra_populi::firewall_addon_web
```

Two sites with `manage_ssl => true` on one prefix fail to compile (`Duplicate declaration`). A frontend with HTTPS
needs the certificate declared on the node: with `manage_ssl => false` and no `ssl_nginx_domain` for its prefix it
fails to compile, even when the files are on the node.

## If a step stops

- **The agent cannot get `puppet:///extra_files/ssl/...`:** the file it names is not on the master: do step 2 again
  with the right PREFIX.
- **`manage_ssl can only be true when ssl is true and static_sslprefix has a value!`,
  `You need to provide a value for static_sslprefix!` or `You can only redirect to https when ssl is set to true!`:**
  set `ssl => true` and `static_sslprefix` together.
- **`Verification error`:** the certificate does not hold the name, or the chain file is not its issuer's.

## Parameters

`infra_populi::ssl_nginx_domain` (define; its title is usually the prefix):

| parameter | default | what it does |
|---|---|---|
| `sslprefix` | required | the file prefix on the master and on the node |
| `letsencrypt_certificate` | `false` | the files have Let's Encrypt's names (table above) |

The HTTPS parameters of the nginx classes:

| parameter | static server | frontend | what it does |
|---|---|---|---|
| `ssl` / `enable_ssl` | `false` | `true` | serve HTTPS |
| `static_sslprefix` / `frontend_sslprefix` | `''` | `''` | the certificate's prefix |
| `manage_ssl` | `false` | class `true`, define `false` | declare the certificate (`ssl_nginx_domain`) for that prefix |
| `letsencrypt_certificate` | `false` | `false` | Let's Encrypt file names |
| `redirect_to_https` | `false` | (always) | plain HTTP redirects to HTTPS; needs `ssl => true` |
| `base_ssl_protocols_prefix` | `['TLSv1.2']` | `['TLSv1.3']` | the TLS versions accepted |
