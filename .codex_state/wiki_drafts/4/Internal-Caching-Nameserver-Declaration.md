# Internal Caching Nameserver

You end up with a caching DNS server (BIND) on a node, answering the node itself and, if you choose, the machines of
your networks.

## You need

- [ ] A node registered with [[Node Configuration]], and a terminal on the master (your account, with sudo).
- [ ] For other machines to use it: the networks they are on (e.g. `192.168.1.0/24`) and the name of the node's
      interface on that network (e.g. `eth1`).

## 1. On the master: the values

Edit the values, then paste them in the master's terminal:

```bash
NODENAME=node1        # the node's name
PROJECT=project1      # the directory of its node statement (Node Configuration, step 1)
```

## 2. On the master: add the nameserver to the node statement

```bash
sudo -u deployment nano "/home/deployment/nodes/$PROJECT/$NODENAME.pp"
```

Add these lines inside the node's braces, before its last `}`, with your network and interface:

```puppet
  class { 'infra_populi::caching_nameserver':
    allowed_networks => ['192.168.1.0/24'],
  }
  class { 'infra_populi::firewall_addon_caching_nameserver':
    lan_iface => 'eth1',
  }
```

For the node alone, use `include infra_populi::caching_nameserver` instead and leave the firewall class out.

Save and close the editor.

## 3. On the node: run the agent

```bash
sudo puppet agent -t
```

It ends with `Notice: Applied catalog in ... seconds` and no `Error:` line.

## 4. On the node: check

```bash
dig @127.0.0.1 www.debian.org A +noall +comments | grep -o 'status: [A-Z]*'
```

You see `status: NOERROR`. From a machine of an allowed network, `dig @NODE-ADDRESS www.debian.org` answers the same;
from any other address the nameserver answers `status: REFUSED`.

## Keep in mind

- The node itself still asks the resolver it had. To make it use its own nameserver, give node_base
  `nameservers => ['127.0.0.1']` (see [[Basic secure configuration]]).
- The firewall class opens UDP port 53 on `lan_iface` only, not TCP. Answers too large for UDP (DNSSEC, long lists) do
  not reach the other machines.
- BIND answers from its own recursion, with no forwarders. On a node without a global IPv6 address it runs IPv4-only
  (`OPTIONS="-u bind -4"` in `/etc/default/named`; `OPTIONS="-4"` in `/etc/sysconfig/named` on RHEL).
- On RHEL the class writes the whole of `/etc/named.conf`.

## If a step stops

- **`dig: command not found`:** `sudo apt-get install bind9-dnsutils` (on RHEL: `sudo dnf install bind-utils`).
- **`status: SERVFAIL` for a name:** BIND could not reach that name's servers in time. Ask again; if it persists, check
  the node's internet access.

## Parameters

`infra_populi::caching_nameserver` (class)

| parameter | default | what it does |
|---|---|---|
| `allowed_networks` | `[]` | networks (address/bits) that may query it; BIND also listens on them. Empty: the node itself only |

`infra_populi::firewall_addon_caching_nameserver` (class)

| parameter | default | what it does |
|---|---|---|
| `lan_iface` | required | the interface on which UDP port 53 is opened |
| `port` | `'53'` | the port opened |
