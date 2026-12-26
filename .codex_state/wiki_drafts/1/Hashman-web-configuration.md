# Hashman web configuration

You end up with Hashman's web interface at `https://puppet.example.com` (your master's name), where users choose and
change their passwords, served with your certificate.

## You need

- [ ] A master built with [[Puppet Master Configuration]], and a terminal on it (your account, with sudo).
- [ ] The master's name resolves, for your users, to the master.
- [ ] In any firewall in front of the master (your provider's): TCP 80 and 443 open. The master's own firewall opens
      them already.
- [ ] A certificate for the master's name and for `www.` before it: its key, the certificate, and the chain of
      intermediate certificates, each in PEM format. For a test, step 2 makes one instead.
- [ ] For the mails Hashman sends users: the mail relay (follow-up 2 of [[Puppet Master Configuration]]).

## 1. On the master: the values

Edit the values, then paste them in the master's terminal:

```bash
MASTER=puppet.example.com           # the master's full name
PREFIX=puppet.example.com           # the master's full name (or hashman_sslprefix, if your answers set it)
KEYFILE=~/puppet.example.com.key    # your certificate's key
CERTFILE=~/puppet.example.com.crt   # your certificate
CHAINFILE=~/chain.crt               # the intermediate certificates
```

## 2. On the master: put the certificate in place

```bash
D=/etc/puppetlabs/puppet/extra_files/ssl
sudo install -o root -g puppet -m 0640 "$KEYFILE" "$D/$PREFIX.key"
sudo install -o root -g puppet -m 0644 "$CERTFILE" "$D/$PREFIX.crt"
sudo install -o root -g puppet -m 0644 "$CHAINFILE" "$D/$PREFIX.intermediate.crt"
sudo openssl x509 -noout -ext subjectAltName -in "$D/$PREFIX.crt"
```

The last line shows the certificate's names: `DNS:puppet.example.com, DNS:www.puppet.example.com` (yours).

**For a test only**, paste this instead: it makes a throwaway CA and a certificate signed by it. Browsers warn about it
until they trust the CA's certificate, which it leaves in `~/hashman-test-ca.crt`.

```bash
W=$(mktemp -d)
openssl req -x509 -newkey rsa:2048 -nodes -keyout "$W/ca.key" -out "$W/ca.crt" -days 825 -subj "/CN=Test CA for $MASTER"
openssl req -newkey rsa:2048 -nodes -keyout "$W/server.key" -out "$W/server.csr" -subj "/CN=$MASTER"
printf 'subjectAltName=DNS:%s,DNS:www.%s\nbasicConstraints=CA:FALSE\nkeyUsage=digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\n' "$MASTER" "$MASTER" > "$W/ext.cnf"
openssl x509 -req -in "$W/server.csr" -CA "$W/ca.crt" -CAkey "$W/ca.key" -CAcreateserial -days 825 -extfile "$W/ext.cnf" -out "$W/server.crt"
D=/etc/puppetlabs/puppet/extra_files/ssl
sudo install -o root -g puppet -m 0640 "$W/server.key" "$D/$PREFIX.key"
sudo install -o root -g puppet -m 0644 "$W/server.crt" "$D/$PREFIX.crt"
sudo install -o root -g puppet -m 0644 "$W/ca.crt" "$D/$PREFIX.intermediate.crt"
cp "$W/ca.crt" ~/hashman-test-ca.crt
rm -rf "$W"
sudo openssl x509 -noout -ext subjectAltName -in "$D/$PREFIX.crt"
```

The last line shows `DNS:puppet.example.com, DNS:www.puppet.example.com` (yours).

## 3. On the master: turn the web interface on

```bash
sudo bash /etc/puppetlabs/code/environments/production/modules/infra_populi/util/install-puppet-master.sh --enable hashman_web
```

It shows `Turned on infra_populi::hashman_web in ...`, runs the agent, and ends with
`Done: infra_populi::hashman_web is on.` If a certificate file is missing, it names it and changes nothing: do step 2
again.

On Ubuntu 26.04, run the agent once more (`sudo puppet agent -t`): that run adds `http2 off;` to nginx's servers and
reloads nginx; the next one changes nothing but apt's package lists (every agent run updates them:
`Exec[apt_update]`).

## 4. On your computer: check

Edit the value, then paste it:

```bash
MASTER=puppet.example.com      # the master's full name
```

Then paste:

```bash
curl -sk "https://$MASTER/" | grep -o 'title>[^<]\+'
```

You see `title>Hashman @ Example Ltd`, with your company name. Users now set their passwords there: see
[[User management with hashman]].

## If a step stops

- **`infra_populi::hashman_web is not turned on: its certificate is not in place (missing: ...)`:** the files it names
  are not in `/etc/puppetlabs/puppet/extra_files/ssl`, or PREFIX is not your answers' `hashman_sslprefix`. Do step 2
  again with the right values.
- **`curl` shows nothing:** TCP 443 is closed in a firewall in front of the master, or the name does not reach the
  master.

## Options

- **Your own logos:** in `/etc/puppetlabs/code/environments/production/data/common.yaml`, set
  `hashman::companylogo` and `hashman::companylogomail` to image files on the master (full paths), then run
  `sudo puppet agent -t`.
- **A Let's Encrypt certificate instead** (see [[Let's Encrypt certificates]]): in the master's node statement, in place
  of `include infra_populi::hashman_web`, declare
  `class { 'infra_populi::hashman_web': letsencrypt_certificate => true, }`.
- **Session timeouts:** `hashman::client_side_timeout` (default 600 seconds) and `hashman::server_side_timeout`
  (default 1800) in the same file.
