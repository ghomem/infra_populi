# NGINX Static server

You end up with nginx on a node serving a directory of files for your domain over HTTP (for HTTPS, see
[[SSL for NGINX]]).

## You need

- [ ] A node registered with [[Node Configuration]], and a terminal on the master (your account, with sudo).
- [ ] A domain name (e.g. `files.example.com`) that resolves to the node.
- [ ] The directory to serve, on the node (e.g. `/var/www/html`). The class does not create it. On RHEL there is no
      `/var/www`: use `/usr/share/nginx/html`, or create the directory first.

## 1. On the master: the values

Edit the values, then paste them in the master's terminal:

```bash
NODENAME=node1        # the node's name
PROJECT=project1      # the directory of its node statement (Node Configuration, step 1)
```

## 2. On the master: add the server to the node statement

```bash
sudo -u deployment nano "/home/deployment/nodes/$PROJECT/$NODENAME.pp"
```

Add these lines inside the node's braces, before its last `}`, with your domain and directory:

```puppet
  include infra_populi::nginx_base
  class { 'infra_populi::nginx_static':
    domain   => 'files.example.com',
    www_root => '/var/www/html',
  }
  include infra_populi::firewall_addon_web
```

`firewall_addon_web` opens TCP 80 and 443 in the node's firewall. Save and close the editor.

## 3. On the node: run the agent

```bash
sudo puppet agent -t
```

It ends with `Notice: Applied catalog in ... seconds` and no `Error:` line.

## 4. On the node: check

Edit the value, then paste it in the node's terminal:

```bash
DOMAIN=files.example.com      # the domain of step 2
```

Then paste:

```bash
echo hello | sudo tee /var/www/html/nginx-check.txt > /dev/null
curl -s -H "Host: $DOMAIN" http://127.0.0.1/nginx-check.txt
curl -s -o /dev/null -w '%{http_code}\n' -H 'Host: other.invalid' http://127.0.0.1/nginx-check.txt
sudo rm /var/www/html/nginx-check.txt
```

(With another directory, use it in place of `/var/www/html`.) You see `hello`, the file served for your domain, then
`404`: any other name gets nothing.

## More sites on the same node

Declare the class once, for the first site, and the define for each other site, with its own domain and directory:

```puppet
  infra_populi::nginx_static_domain { 'other.example.com':
    domain   => 'other.example.com',
    www_root => '/var/www/other',
  }
```

Only one server on a node may answer names it does not know: the class creates it (`server_default_create`, true on
the class, false on the define). With [[NGINX Frontend]] on the same node, which also creates one, set
`server_default_create => false` on the static class.

## If a step stops

- **The agent run fails with `You can only redirect to https when ssl is set to true!`,
  `You need to provide a value for static_sslprefix!` or `manage_ssl can only be true when ssl is true and
  static_sslprefix has a value!`:** an HTTPS parameter is set without the others; see [[SSL for NGINX]].
- **`curl` shows `404` for your domain:** the file is not in `www_root`, or the domain in the class is not the one
  you asked for.

## Parameters

`infra_populi::nginx_static` (class) and `infra_populi::nginx_static_domain` (define) take the same parameters; only
`server_default_create` has another default.

| parameter | default | what it does |
|---|---|---|
| `domain` | required | the name the site answers to |
| `www_root` | required | the directory served; it must exist |
| `allow_directory_listing` | `false` | `true`: a directory without an index file is listed; `false`: it answers 403 |
| `ip_whitelist` | `[]` | addresses or networks that may connect; empty: everyone |
| `redirect_to_www` | `false` | `domain` redirects to `www.domain`, which serves the files |
| `server_default_create` | class `true`, define `false` | also create the server that answers names no site has (404); one per node |
| `redirect_default` | `false` | that server redirects to this site instead of answering 404 |
| `servers_create` | `true` | `false` removes this site's servers |
| `http_port`, `https_port` | `80`, `443` | the ports |
| `adhoc_configs` | `{}` | extra settings for the HTTPS server, as puppet-nginx server parameters |
| `ssl`, `static_sslprefix`, `manage_ssl`, `letsencrypt_certificate`, `redirect_to_https` | `false`, `''`, `false`, `false`, `false` | HTTPS: see [[SSL for NGINX]] |
| `base_ssl_protocols_prefix`, `additional_ssl_protocols` | `['TLSv1.2']`, `[]` | the TLS versions of the HTTPS servers |
| `base_ssl_ciphers_prefix`, `additional_ssl_ciphers`, `base_ssl_ciphers_suffix`, `base_ssl_ecdh_curve` | (long list), `[]`, `'!DSS:!EXPORT'`, `'prime256v1'` | the TLS 1.2 ciphers and curve |
