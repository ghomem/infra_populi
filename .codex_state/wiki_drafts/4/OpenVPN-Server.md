# OpenVPN Server

You end up with a VPN gateway: an OpenVPN server on a node, where your users log in with the user name and password of
their account on that node, get an address in the VPN's network, resolve names through the gateway's own nameserver and
reach the internet through the gateway.

## You need

- [ ] **A new machine for the gateway, which you can reach on its console** (your provider's). The class takes over
      the node's primary network interface (ifupdown in place of netplan) and adds a bridge; it was tested in the lab
      on a stand-in interface only, never on a machine's real one.
- [ ] It registered with [[Node Configuration]] (Ubuntu 24.04 or 26.04), and a terminal on the master (your account, with sudo).
- [ ] A name for the VPN that resolves to the gateway (e.g. `vpn.example.com`), and UDP port 1194 open to it in any
      firewall in front of it.
- [ ] The users declared on the gateway (in `passwd_common`, or in its node statement; see
      [[User management with hashman]]): their account's user name and password are their VPN login.

## 1. On the master: the values

Edit the values, then paste them in the master's terminal:

```bash
NODENAME=vpn1                 # the gateway's node name
PROJECT=project1              # the directory of its node statement (Node Configuration, step 1)
VPNNAME=vpn.example.com       # the name clients connect to
```

## 2. On the master: make the VPN's certificates

This makes a CA for the VPN in `~/openvpn-ca` and the server's certificate, and puts what the gateway needs in place.
The last command (Diffie-Hellman parameters) can take a few minutes.

```bash
mkdir -p ~/openvpn-ca && cd ~/openvpn-ca
openssl req -x509 -newkey rsa:2048 -nodes -keyout ca.key -out ca.crt -days 3650 -subj "/CN=VPN CA for $VPNNAME"
openssl req -newkey rsa:2048 -nodes -keyout server.key -out server.csr -subj "/CN=$VPNNAME"
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial -days 3650 -out server.crt
openssl dhparam -out dh2048.pem 2048
D=/etc/puppetlabs/puppet/extra_files/openvpn/keys
sudo install -d -o root -g puppet -m 0750 /etc/puppetlabs/puppet/extra_files/openvpn "$D"
sudo install -o root -g puppet -m 0640 server.key "$D/server.key"
sudo install -o root -g puppet -m 0644 server.crt "$D/server.crt"
sudo install -o root -g puppet -m 0644 ca.crt "$D/ca.crt"
sudo install -o root -g puppet -m 0644 dh2048.pem "$D/dh2048.pem"
sudo ls "$D"
```

You see `ca.crt  dh2048.pem  server.crt  server.key`. Keep `~/openvpn-ca/ca.key` safe: it signs the VPN's certificates.
Every client needs `~/openvpn-ca/ca.crt`.

## 3. On the master: add the gateway to the node statement

```bash
sudo -u deployment nano "/home/deployment/nodes/$PROJECT/$NODENAME.pp"
```

Add these lines inside the node's braces, before its last `}`. The VPN's network below is the class's default; choose
one that none of your clients' own networks uses:

```puppet
  class { 'infra_populi::network_dhcp':
    iface => $facts['networking']['primary'],
  }
  class { 'infra_populi::network_vpn':
    wan_iface          => $facts['networking']['primary'],
    openvpn_static_ip  => '192.168.101.1',
    openvpn_network    => '192.168.101.0',
    openvpn_broadcast  => '192.168.101.255',
    openvpn_pool_start => '192.168.101.101',
    openvpn_pool_end   => '192.168.101.200',
  }
  firewall { '210 accept openvpn': proto => 'udp', dport => 1194, jump => 'accept' }
```

Save and close the editor.

## 4. On the gateway: run the agent, then reboot

```bash
sudo puppet agent -t
sudo reboot
```

The run ends with `Notice: Applied catalog in ... seconds` and no `Error:` line. Log in again when the gateway is back.

## 5. On the gateway: check

```bash
systemctl is-enabled openvpn-server@infra_populi
systemctl is-active openvpn-server@infra_populi
ss -ulnH 'sport = :1194' | awk '{print $4}'
```

You see `enabled`, `active`, then the gateway's address with `:1194`.

## 6. On a client: connect

Put the VPN's `ca.crt` (step 2) on the client. Edit the values, then paste them in the client's terminal:

```bash
VPNNAME=vpn.example.com       # the name clients connect to
CAFILE=~/ca.crt               # the VPN's ca.crt, copied to the client
```

Then paste:

```bash
tee ~/vpn.conf <<EOF
client
dev tap
proto udp
remote $VPNNAME 1194
ca $CAFILE
auth-user-pass
cipher AES-256-CBC
data-ciphers AES-256-GCM:AES-256-CBC
comp-lzo
allow-compression yes
verb 3
EOF
sudo openvpn --config ~/vpn.conf
```

It asks for the user name and password, and shows `Initialization Sequence Completed`. Ctrl-C disconnects.
NetworkManager's OpenVPN plugin takes the same settings (TAP device, password authentication, the CA).

## Leave compression

OpenVPN 2.6 and later discourage compression. Leave it in this order: **a client without compression passes no traffic
through a server that still has `comp-lzo`** (it connects, then the server logs `Bad LZO decompression header byte`).

1. Add this line to the master's Hiera, `/etc/puppetlabs/code/environments/production/data/common.yaml`:

   ```yaml
   infra_populi::openvpn_server::compression: 'compress migrate'
   ```

2. On the gateway, run its agent: `sudo puppet agent -t`. It shows `-comp-lzo` and `+compress migrate` for the
   server's configuration, and the server restarts. Clients that still have `comp-lzo` are told not to compress
   (`compress stub-v2`), and clients without it are accepted too: both pass traffic, and nothing is compressed.
3. At your own pace, remove the `comp-lzo` and `allow-compression yes` lines from the clients' configurations (step 6).

Tested with an OpenVPN 2.6.19 gateway (Ubuntu 24.04) and a 2.7.0 client (Ubuntu 26.04).

## Keep in mind

- The server listens on the node's main address only (`networking.ip`), not on every address.
- Users on the same VPN cannot reach each other (`client_isolation`); they reach the gateway's side and the internet.
- With `comp-lzo` (the default) the server receives compressed data from OpenVPN 2.6 clients and sends uncompressed
  data; with a 2.7 client nothing is compressed (2.7 has removed `allow-compression yes`). Clients keep working as long
  as they keep `comp-lzo`: to drop it, see Leave compression.
- The VPN's server key on the gateway, `/etc/openvpn/keys/server.key`, is readable by root only (mode 0600).

## If a step stops

- **The gateway lost its network after the agent run:** log in on its console; `/etc/network/interfaces` holds what
  the class wrote for the primary interface and the bridge `br0`.
- **The client shows `AUTH_FAILED`:** the user name or password is not that of an account on the gateway.

## Parameters

`infra_populi::network_vpn` (class): the gateway, its nameserver and its firewall rules.

| parameter | default | what it does |
|---|---|---|
| `wan_iface` | `'eth0'` | the interface towards the internet (forwarding and NAT) |
| `openvpn_static_ip`, `openvpn_netmask`, `openvpn_network`, `openvpn_broadcast` | `192.168.101.1`, `255.255.255.0`, `192.168.101.0`, `192.168.101.255` | the VPN's network, on the bridge |
| `openvpn_pool_start`, `openvpn_pool_end` | `192.168.101.101`, `192.168.101.200` | the clients' addresses |
| `openvpn_client_dns` | `openvpn_static_ip` | the DNS server given to clients (default: the gateway's own nameserver) |
| `openvpn_cipher` | `'AES-256-CBC'` | a cipher the server accepts besides AES-GCM and ChaCha20-Poly1305 |
| `client_isolation` | `true` | keep `true`: the class says `false` is not fully implemented yet |
| `openvpn_reneg_sec` | `3600` | seconds between key renegotiations |
| `openvpn_lan_iface`, `openvpn_bridge_iface` | `'lo:0'`, `'br0'` | the bridge's member and name |

Set in Hiera only (network_vpn does not pass it): `infra_populi::openvpn_server::compression`, default `'comp-lzo'`;
`'compress migrate'` to leave compression (see Leave compression); `'none'` writes no compression line.

`infra_populi::network_dhcp` (class)

| parameter | default | what it does |
|---|---|---|
| `iface` | required | the interface configured by DHCP through ifupdown |
