# Regenerate the Puppet CA

You renew the master's certificate authority (CA) before it expires, with the same keys, so every certificate it signed
stays valid, and you revive it the same way if it has already expired.

The master installer makes a CA that lasts 15 years. It has two certificates (an intermediate, `Puppet CA: <master>`,
signed by a root, `Puppet Root CA: ...`), two keys and two revocation lists (CRLs), in
`/etc/puppetlabs/puppetserver/ca`. Node certificates last 5 years; the master's own lasts as long as the CA.

## You need

- [ ] A terminal on the master (your account, with sudo).
- [ ] For a CA that has already expired: a terminal on every node as well (see 5).

## 1. On the master: see when the CA ends

Paste in the master's terminal:

```bash
C=/etc/puppetlabs/puppetserver/ca
echo "== CA certificates (ca_crt.pem, in bundle order)"
sudo openssl storeutl -noout -text -certs $C/ca_crt.pem | grep -E 'Subject:|Not After'
echo "== CRLs (ca_crl.pem)"
sudo openssl storeutl -noout -text -crls $C/ca_crl.pem | grep -E 'Issuer:|Next Update'
echo "== Signed certificates"
sudo find $C/signed -name '*.pem' -exec openssl x509 -in {} -noout -subject -enddate \;
```

It shows each certificate's `Not After` line before its `Subject:` line. Both CA certificates and both CRLs end on the
same day. Renew well before that day: every node must run its agent at least once between the renewal and that day
(step 4). Each node's certificate ends 5 years after it was signed; this page does not renew those.

## 2. On the master: make the renewed CA

Edit the value, then paste it in the master's terminal:

```bash
DAYS=5475             # how long the renewed CA lasts, in days from today (5475: 15 years)
```

Then paste:

```bash
C=/etc/puppetlabs/puppetserver/ca
W=/root/ca-renew-$(date +%F)
sudo install -d -m 0700 $W
sudo awk -v W=$W '/BEGIN CERTIFICATE/{n++} {print > (W "/ca" n ".pem")}' $C/ca_crt.pem
sudo openssl x509 -in $W/ca2.pem -key $C/root_key.pem -days $DAYS -out $W/root.new.pem
sudo openssl x509 -in $W/ca1.pem -CA $W/root.new.pem -CAkey $C/root_key.pem \
  -set_serial 0x$(sudo openssl x509 -in $W/ca1.pem -noout -serial | cut -d= -f2) \
  -days $DAYS -out $W/ca.new.pem
sudo sh -c "cat $W/ca.new.pem $W/root.new.pem > $W/ca_crt.new.pem"
sudo rm -f $W/crl1.pem $W/crl2.pem
sudo awk -v W=$W '/BEGIN X509 CRL/{n++} {print > (W "/crl" n ".pem")}' $C/ca_crl.pem
sudo touch $W/index.txt
sudo sh -c "echo 01 > $W/crlnumber"
sudo tee $W/rootcrl.cnf >/dev/null <<EOF
[ca]
default_ca = root
[root]
database = $W/index.txt
crlnumber = $W/crlnumber
default_md = sha256
crl_extensions = crl_ext
[crl_ext]
authorityKeyIdentifier = keyid
EOF
sudo openssl ca -gencrl -config $W/rootcrl.cnf -cert $W/root.new.pem -keyfile $C/root_key.pem -crldays $DAYS -out $W/crl2.new.pem
sudo sh -c "cat $W/crl1.pem $W/crl2.new.pem > $W/ca_crl.new.pem"
```

It prints `Error with certificate - error 20 at depth 0` and `error 21` lines for the intermediate (and `error 10 ...
certificate has expired` when the CA has already expired): they are expected, nothing failed. The renewed files are in
`/root/ca-renew-<today>`; nothing is in place yet.

## 3. On the master: check it, put it in place

Paste:

```bash
C=/etc/puppetlabs/puppetserver/ca
W=/root/ca-renew-$(date +%F)
for p in "ca1.pem ca.new.pem" "ca2.pem root.new.pem"; do set -- $p
  diff <(sudo openssl x509 -in $W/$1 -noout -text -certopt no_validity,no_sigdump) \
       <(sudo openssl x509 -in $W/$2 -noout -text -certopt no_validity,no_sigdump) \
    && echo "$2: same as $1 apart from dates and signature"
done
sudo openssl crl -in $W/crl2.new.pem -CAfile $W/ca_crt.new.pem -noout
sudo find $C/signed -name '*.pem' -exec openssl verify -crl_check_all -CRLfile $W/ca_crl.new.pem -CAfile $W/ca_crt.new.pem {} +
```

You see two `same as ... apart from dates and signature` lines, `verify OK`, and `OK` for every signed certificate (a
revoked one shows `certificate revoked`). If so, paste:

```bash
C=/etc/puppetlabs/puppetserver/ca
W=/root/ca-renew-$(date +%F)
sudo cp -p $C/ca_crt.pem $C/ca_crt.pem.bak-$(date +%F)
sudo cp -p $C/ca_crl.pem $C/ca_crl.pem.bak-$(date +%F)
sudo install -o puppet -g puppet -m 0640 $W/ca_crt.new.pem $C/ca_crt.pem
sudo install -o puppet -g puppet -m 0644 $W/ca_crl.new.pem $C/ca_crl.pem
sudo systemctl restart puppetserver
```

Then step 1 again: both CA certificates and the root's CRL end on the new date. The intermediate's CRL keeps its date:
the master renews that one by itself, within 30 days of its end.

## 4. The nodes: nothing to do, unless the CA had expired

Each node, and the master's own agent, takes the renewed CA and CRL at its first agent run once its copy is a day old,
and logs `Info: Refreshing CA certificate`. To take it at once on a machine:

```bash
sudo puppet agent -t --ca_refresh_interval 1s --crl_refresh_interval 1s
```

## 5. If the CA had already expired: every machine by hand

Agent runs fail with `The certificate 'CN=Puppet Root CA: ...' has expired, verify time is synchronized` (or `The CRL
issued by 'CN=Puppet Root CA: ...' has expired`), and they do not recover after steps 2 and 3. Do steps 2 and 3, then
on the master paste:

```bash
sudo install -o puppet -g puppet -m 0644 /etc/puppetlabs/puppetserver/ca/ca_crt.pem $(sudo puppet config print localcacert)
sudo puppet agent -t
sudo puppetserver ca list --all
sudo sha256sum /etc/puppetlabs/puppetserver/ca/ca_crt.pem /etc/puppetlabs/puppetserver/ca/ca_crl.pem
```

Keep the two sums. On each node, edit the master's name, then paste:

```bash
MASTER=puppet.example.com     # the master's full name
curl --insecure -sS -o /tmp/ca.pem https://$MASTER:8140/puppet-ca/v1/certificate/ca
curl --insecure -sS -o /tmp/crl.pem https://$MASTER:8140/puppet-ca/v1/certificate_revocation_list/ca
sha256sum /tmp/ca.pem /tmp/crl.pem
```

`--insecure` is needed because the node no longer trusts the master: compare both sums with the master's. Only when they
are equal, paste:

```bash
sudo install -m 0644 /tmp/ca.pem $(sudo puppet config print localcacert)
sudo install -m 0644 /tmp/crl.pem $(sudo puppet config print hostcrl)
sudo puppet agent -t
```

## Keep in mind

- The renewal keeps the keys, names and serial numbers; only the dates and signatures change. A compromised CA key
  needs a new CA instead: this page does not cover it.
- Tested on an Ubuntu 26.04 master (OpenVox server 8.19, OpenSSL 3.5) with an Ubuntu 24.04 node.

## If a step stops

- **Step 3 shows a difference other than dates:** do not put anything in place; the files in `/root/ca-renew-<today>`
  are not used until step 3's second block.
- **After step 3 the server does not start** (`sudo systemctl status puppetserver`): put the backups back (`sudo cp -p
  $C/ca_crt.pem.bak-<today> $C/ca_crt.pem`, the same for `ca_crl.pem`) and restart it.
- **`puppetserver ca` fails with `certificate verify failed (certificate has expired)`:** the master's own copy of the
  CA is still the expired one: step 5's master block.
