# Docker container behind NGINX Frontend

You end up with an application running in a Docker container on an Ubuntu node, started by systemd, reachable only on
the node itself, and published over HTTPS by [[NGINX Frontend]].

## You need

- [ ] An Ubuntu node (24.04 or 26.04) registered with [[Node Configuration]], and a terminal on the master (your
      account, with sudo).
- [ ] The image to run, with a fixed tag (or a digest), and the port the application listens on inside the container.
- [ ] What [[NGINX Frontend]] needs: the domain and `www.` before it resolving to the node, and the certificate on the
      master.

## 1. On the master: the values

Edit the values, then paste them in the master's terminal:

```bash
NODENAME=node1        # the node's name
PROJECT=project1      # the directory of its node statement (Node Configuration, step 1)
```

## 2. On the master: the node statement

```bash
sudo -u deployment nano "/home/deployment/nodes/$PROJECT/$NODENAME.pp"
```

Docker writes firewall rules of its own, which the node's firewall would remove at every agent run. Replace the line
`include infra_populi::node_base` with:

```puppet
  class { 'infra_populi::node_base':
    firewall_strict_purge    => false,
    firewall_ignore_patterns => ['docker'],
  }
```

Then add these lines inside the node's braces, before its last `}`, with your image, tag, ports and domain:

```puppet
  include docker
  infra_populi::docker_container { 'hello':
    image     => 'nginx',
    tag       => 'alpine',
    app_port  => '80',
    host_port => '18080',
  }

  include infra_populi::nginx_base
  class { 'infra_populi::nginx_frontend':
    domain                  => 'example.com',
    frontend_sslprefix      => 'example.com',
    backend_hosts_and_ports => ['127.0.0.1:18080'],
    backend_protocol        => 'http',
  }
  include infra_populi::firewall_addon_web
```

The title (`hello`) is the container's name. Its port `app_port` is published on `127.0.0.1:host_port` only; the
frontend proxies to it. Save and close the editor.

## 3. On the node: run the agent

```bash
sudo puppet agent -t
```

The first run installs Docker from Docker's own repository and pulls the image, which can take several minutes. It
ends with `Notice: Applied catalog in ... seconds` and no `Error:` line. On Ubuntu 26.04, run it once more (see
[[NGINX Frontend]], step 3).

## 4. On the node: check

Edit the values, then paste them in the node's terminal:

```bash
NAME=hello            # the container's name (the title in step 2)
PORT=18080            # its host_port
```

Then paste:

```bash
systemctl is-active "docker-$NAME"
sudo docker ps --filter "name=^$NAME\$" --format '{{.Names}} {{.Image}}'
sudo ss -ltnH "sport = :$PORT" | awk '{print $4}' | sort -u
```

You see `active` (the container's systemd unit, `docker-hello`), then `hello nginx:alpine` (your name and image), then
`127.0.0.1:18080`: the port listens on the node itself only. Then check the frontend as in [[NGINX Frontend]], step 4.

## Options

- **More containers:** one `infra_populi::docker_container` each, with its own title and `host_port`, and one
  `infra_populi::nginx_frontend_domain` each in front ([[NGINX Frontend]], "More applications"). Two containers of one
  image cannot both be declared: the image is declared once per container.
- **A private registry:** add `username` and `token`. Keep the token in Hiera, not in the node statement: add a line
  `site::registry_token: 'your-token'` to `/etc/puppetlabs/code/environments/production/data/common.yaml` and write
  `token => lookup('site::registry_token')`. The image is then `registry.example.com/owner/app`.
- **Containers that talk to each other:** create a network with `docker_network { 'app-net': ensure => present }` and
  give each container `network => 'app-net'`; they reach each other by name.
- **Settings, data and command:** `env => ['KEY=value']`, `volumes => ['/srv/app:/data', 'appdata:/var/lib/app']` (a
  name rather than a path is a Docker volume, created on the first run), `command => '...'`.

## If a step stops

- **`Duplicate declaration: Docker::Image[...]`:** two containers use the same image: see Options.
- **The frontend answers 502 or 504:** the container is not running or not on that port: step 4.

## Parameters

`infra_populi::docker_container` (define; its title is the container's name). The node also declares the `docker`
class (puppetlabs-docker).

| parameter | default | what it does |
|---|---|---|
| `image` | required | the image, e.g. `nginx` or `registry.example.com/owner/app` |
| `tag` | `'latest'` | the image's tag; give a fixed one |
| `digest` | `''` | an image digest (`sha256:...`) in place of the tag |
| `app_port` | `''` | the port inside the container; empty: nothing is published |
| `host_port` | `''` (= `app_port`) | the port on `127.0.0.1` of the node |
| `network` | `'bridge'` | the Docker network; `'none'`: no network but loopback |
| `env` | `[]` | environment variables, `['KEY=value']` |
| `volumes` | `[]` | `['/host/path:/container/path', 'volume-name:/container/path']` |
| `command` | none | the command the container runs, in place of the image's |
| `username`, `token` | `''`, `''` | the registry login, when both are given |
| `ensure` | `'present'` | `'absent'` removes the image |
| `myorigin` | `''` | not used |
