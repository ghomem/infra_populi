# Let's Encrypt certificates

You end up with Let's Encrypt certificates that the master obtains and renews on its own, proving each name through
your DNS provider's API, and that your nginx sites on the nodes use.

## You need

- [ ] A master built with [[Puppet Master Configuration]], and a terminal on it (your account, with sudo).
- [ ] Your domain's DNS at DigitalOcean or Hetzner (Hetzner Cloud's DNS, or the older Hetzner DNS service), and an
      API token of that provider that may change the domain's records.
- [ ] An e-mail address for Let's Encrypt's notices.

## 1. On the master: the values

Edit the value, then paste it in the master's terminal:

```bash
MASTERNODE=puppet     # the master's own node name (the first part of its full name)
```

## 2. On the master: the token, in Hiera

```bash
sudo nano /etc/puppetlabs/code/environments/production/data/common.yaml
```

Add this line at the end, with your token:

```yaml
infra_populi::letsencrypt_base::dns_api_token: 'your-api-token'
```

Save and close the editor. The token stays in this file (root and Puppet only), not in a node statement.

## 3. On the master: declare the client and the certificates

```bash
sudo -u deployment nano "/home/deployment/nodes/$MASTERNODE.pp"
```

This is the master's own node statement. Add these lines inside the node's braces, before its last `}`, with your
e-mail, domain and provider:

```puppet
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
```

- `provider`: `digitalocean`; for Hetzner, `hetzner-cloud` (Hetzner Cloud's DNS) or `hetzner` (the older Hetzner DNS
  service) on the class, and `hetzner` on each certificate in both cases.
- `domains`: the certificates the master copies for the nodes are those whose name ends with one of these.
- One name instead of a wildcard: `infra_populi::letsencrypt_certificate { 'www.example.com': domain =>
  'www.example.com', provider => 'digitalocean', require => Class['infra_populi::letsencrypt_base'], }`.

Save and close the editor.

## 4. On the master: obtain the certificates

```bash
sudo puppet agent -t
```

It installs certbot with your provider's plugin, obtains each certificate, and ends with
`Notice: Applied catalog in ... seconds` and no `Error:` line.

## 5. On the master: give them to the nodes

Edit the value, then paste it:

```bash
CERT=star.example.com     # the certificate's name (its certificate_path, or its domain)
```

Then paste:

```bash
sudo /opt/infra-populi/bin/deploy_maintained_certificates.sh
sudo ls /etc/puppetlabs/puppet/extra_files/ssl | grep -F "$CERT"
```

You see `star.example.com-chain.pem`, `star.example.com-key.pem` and `star.example.com.pem` (your name). This copy runs
on its own after every renewal; by hand, it is needed only this first time.

## 6. On the master: use them in a site

In the node statement of the node that serves the site, set `letsencrypt_certificate => true` and the certificate's
name as the prefix, e.g. for [[NGINX Frontend]]:

```puppet
  class { 'infra_populi::nginx_frontend':
    domain                  => 'example.com',
    frontend_sslprefix      => 'star.example.com',
    backend_hosts_and_ports => ['127.0.0.1:8080'],
    backend_protocol        => 'http',
    letsencrypt_certificate => true,
  }
```

The same parameter exists on the static server, on `ssl_nginx_domain` ([[SSL for NGINX]]) and on Hashman's web
interface ([[Hashman web configuration]]). Then run the agent on that node, as each page says.

## Renewal

- The master tries to renew every certificate at 04:00 on days 5, 10, 15, 20 and 25 of each month (Let's Encrypt
  renews those that expire within 30 days), and copies them for the nodes at 05:00 on the same days.
- Each node takes a renewed certificate at its next agent run, which restarts nginx.
- To see the certificates and their expiry dates, on the master: `sudo certbot certificates` (DigitalOcean), or
  `sudo /opt/infra-populi/certbot/bin/certbot certificates` (Hetzner).

## Retire a certificate

Remove its declaration from the master's node statement first (otherwise the next agent run obtains it again), and
its use from every node. Then, on the master (Hetzner: `/opt/infra-populi/certbot/bin/certbot` in place of `certbot`):

```bash
sudo certbot delete --cert-name star.example.com
```

## If a step stops

- **The agent run reports certbot errors at step 4:** the token cannot change the domain's records, or the domain is
  not at that provider. Fix the token in step 2, then run step 4 again.
- **Step 5 shows nothing:** the certificate's name does not end with one of `domains`, or it was not obtained (step 4).
- **A node's agent cannot get `puppet:///extra_files/ssl/...pem`:** step 5 was not done, or the node's prefix is not
  the certificate's name.

## Parameters

`infra_populi::letsencrypt_base` (class, on the master):

| parameter | default | what it does |
|---|---|---|
| `email` | required | the address Let's Encrypt writes to |
| `dns_api_token` | required | the provider's API token (in Hiera, step 2) |
| `domains` | required | the certificates copied for the nodes: those whose name ends with one of these |
| `provider` | required | `digitalocean`, `hetzner-cloud` or `hetzner` |
| `renew_cron_monthday`, `renew_cron_hour`, `renew_cron_minute` | `[5,10,15,20,25]`, `4`, `0` | when renewals are tried |
| `deploy_cron_hour`, `deploy_cron_minute` | `5`, `0` | when renewed certificates are copied (on the renewal days) |
| `automate_deployment` | `true` | `false`: no automatic copy |
| `dns_creds_file` | `<etcdir>/dns-creds.ini` | where the token is written for certbot (root, 0600) |

`infra_populi::letsencrypt_certificate` (define, on the master):

| parameter | default | what it does |
|---|---|---|
| `domain` | required | the name, or `*.example.com` |
| `provider` | required | `digitalocean` or `hetzner` |
| `certificate_path` | `''` (= `domain`) | the certificate's name, and so its file names; needed for a wildcard |
| `include_root` | `false` | also the parent name (`example.com` for `*.example.com`) |
| `credentials_path` | `<etcdir>/dns-creds.ini` | the token file the class writes |
