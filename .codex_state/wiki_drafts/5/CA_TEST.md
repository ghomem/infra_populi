# Batch 5: "Regenerate the Puppet CA" on OpenVox 8, lab report (2026-12-26, all times UTC)

Machines: p8lab-inst2604 (rehearsal master puppet.example.com, Ubuntu 26.04, openvox-server 8.19.0, openvox-agent 8.34.0,
OpenSSL 3.5.5) and p8lab-inst2404 (node1, Ubuntu 24.04, openvox-agent 8.34.0, OpenSSL 3.0.13). Restored 07:48-07:49
(P8LAB_INST2604_PAGES_v3 / P8LAB_INST2404_PAGES_v1) before M1-T3, and again at 07:59-08:00 before T4. Every command went
through `lab_exec.sh` under `timeout -k 30 600|900|1800`. No other VM was touched; no key was printed (keys were compared
by public-key hash only). No script was written. Nothing in ~/work/infra_populi or any wiki was changed.

`sudo puppet` / `sudo puppetserver` work as written on both machines (sudo secure_path includes /opt/puppetlabs/bin,
measured on node1; used on the master in T4).

---------------------------------------------------------------------------------------------------------------------
## M1. The CA on the master (read-only, 07:49-07:50)

`sudo ls -l /etc/puppetlabs/puppetserver/ca`:
```
-rw-r----- 1 puppet puppet 1921 Dec 25 21:15 ca_crl.pem
-rw-r----- 1 puppet puppet 3846 Dec 25 21:15 ca_crt.pem
-rw-r----- 1 puppet puppet 3243 Dec 25 21:15 ca_key.pem
-rw-r----- 1 puppet puppet  800 Dec 25 21:15 ca_pub.pem
-rw-r----- 1 puppet puppet 1921 Dec 25 21:15 infra_crl.pem
-rw-r----- 1 puppet puppet    1 Dec 25 21:15 infra_inventory.txt
-rw-r----- 1 puppet puppet    1 Dec 25 21:15 infra_serials
-rw-r----- 1 puppet puppet  127 Dec 25 23:36 inventory.txt
drwxr-x--- 2 puppet puppet 4096 Dec 25 23:36 requests
-rw-r----- 1 puppet puppet 3243 Dec 25 21:15 root_key.pem
-rw-r--r-- 1 puppet puppet    4 Dec 25 23:36 serial
drwxr-x--- 2 puppet puppet 4096 Dec 25 23:36 signed
```
The CA directory is 0750 puppet:puppet: a glob in it (`ls $C/ca_crt.pem*`, `$C/signed/*.pem`) does not expand for the
operator's own shell; every block below uses `sudo find` / `sudo sh -c` for that.

ca_crt.pem holds **2 certificates** (OpenVox 8 = intermediate + root, as ca_extend's "Puppet 6+" case):

| # | subject | issuer | serial | notBefore | notAfter | SHA256 fingerprint | key |
|---|---|---|---|---|---|---|---|
| 1 | CN=Puppet CA: puppet | CN=Puppet Root CA: 7e802cb0f14bf4 | 02 | Dec 24 21:14:59 2026 | Dec 21 21:15:02 2041 | 83:36:42:7E:...:CA:62 | ca_key.pem (= ca_pub.pem) |
| 2 | CN=Puppet Root CA: 7e802cb0f14bf4 | (self) | 01 | Dec 24 21:14:59 2026 | Dec 21 21:15:00 2041 | E2:BD:D8:01:...:8A:BE | root_key.pem |

Key match by public-key hash (`openssl x509 -noout -pubkey | sha256sum` vs `openssl pkey -in KEY -pubout | sha256sum`):
cert 1 / ca_key.pem / ca_pub.pem = f138ad3d...cc15; cert 2 / root_key.pem = 9da0cbc1...a601. RSA 4096, sha256WithRSAEncryption.

Extensions (both certs): Basic Constraints critical CA:TRUE; Key Usage critical Certificate Sign, CRL Sign; Subject Key
Identifier (1: BA:10:5D:...:A9:33, 2: CC:AA:16:...:18:8C); Netscape Comment "Puppet Server Internal Certificate";
Authority Key Identifier CC:AA:16:...:18:8C on both (the root's own SKI).

`puppet config print --section server cacert cakey cadir ca_ttl ...`:
```
ca_refresh_interval = 86400
ca_ttl = 157680000            (5 years: node certificates; the CA itself was made for 15 years)
cacert = /etc/puppetlabs/puppetserver/ca/ca_crt.pem
cacrl = /etc/puppetlabs/puppetserver/ca/ca_crl.pem
cadir = /etc/puppetlabs/puppetserver/ca
cakey = /etc/puppetlabs/puppetserver/ca/ca_key.pem
certname = puppet
crl_refresh_interval = 86400
hostcrl = /etc/puppetlabs/puppet/ssl/crl.pem
localcacert = /etc/puppetlabs/puppet/ssl/certs/ca.pem
ssldir = /etc/puppetlabs/puppet/ssl
```
ca.conf: `allow-auto-renewal: false`, `auto-renewal-cert-ttl: "60d"`, `ca-ttl` commented out. The master's own agent
copy /etc/puppetlabs/puppet/ssl/certs/ca.pem (puppet:puppet 0644) is a separate file, byte-identical to ca_crt.pem. The
master's certificate (certname `puppet`, serial 01, SAN DNS:puppet, DNS:puppet.example.com) expires Dec 21 21:15:03 2041.

## M2. The CRLs
ca_crl.pem holds **2 CRLs** (infra_crl.pem is byte-identical; enable-infra-crl is off):
```
issuer=CN=Puppet CA: puppet               lastUpdate=Dec 24 21:14:59 2026 GMT  nextUpdate=Dec 21 21:15:02 2041 GMT  crlNumber=0x00  No Revoked Certificates.
issuer=CN=Puppet Root CA: 7e802cb0f14bf4  lastUpdate=Dec 24 21:14:59 2026 GMT  nextUpdate=Dec 21 21:15:00 2041 GMT  crlNumber=0x00  No Revoked Certificates.
```
CRL extensions: Authority Key Identifier + CRL Number. **Each CRL's nextUpdate equals its CA certificate's notAfter.**

## M3. node1
```
ca_refresh_interval = 86400
ca_server = puppet.example.com
certificate_revocation = chain
certname = node1
crl_refresh_interval = 86400
hostcert = /var/lib/puppet/ssl/certs/node1.pem
hostcert_renewal_interval = 2592000     (30 days)
hostcrl = /var/lib/puppet/ssl/crl.pem
localcacert = /var/lib/puppet/ssl/certs/ca.pem
server = puppet.example.com
ssldir = /var/lib/puppet/ssl
```
Local CA file: 2 certificates, first notAfter Dec 21 21:15:02 2041, SHA256 83:36:42:7E:...:CA:62 (= the master's), root:root
0644. node1's own certificate: serial 02, notBefore Dec 24 23:36:21 2026, notAfter Dec 24 23:36:21 2031 (5 years; not near
expiry). Local crl.pem: 2 CRLs, first nextUpdate Dec 21 21:15:02 2041. The puppet service is inactive/disabled (agent runs by
hand only).

## M4. `sudo puppetserver ca list --all` (rc 0)
```
Signed Certificates:
    puppet       (SHA256)  8E:38:25:29:02:1D:A0:E5:F5:F7:69:CD:8E:A4:0F:94:46:02:9F:02:04:7C:00:FC:5B:D0:38:DD:4E:6F:F1:7F	alt names: ["DNS:puppet", "DNS:puppet.example.com"]	authorization extensions: [pp_cli_auth: true]
    node1        (SHA256)  1C:22:23:4F:A8:21:36:FA:09:D1:4E:0D:79:60:86:8A:06:BE:88:48:53:42:42:3C:2E:AA:4A:F5:93:D6:D6:EF	alt names: ["DNS:node1"]
```
No dates in it: T1 uses openssl on signed/. inventory.txt does carry dates (`0x0002 2026-12-24T23:36:21UTC 2031-12-24T23:36:21UTC /CN=node1`).

---------------------------------------------------------------------------------------------------------------------
## T1. Status (07:50:56) — WORKED, rc 0
Block as run (on the master):
```
C=/etc/puppetlabs/puppetserver/ca
echo "== CA certificates (ca_crt.pem, in bundle order)"
sudo openssl storeutl -noout -text -certs $C/ca_crt.pem | grep -E 'Subject:|Not After'
echo "== CRLs (ca_crl.pem)"
sudo openssl storeutl -noout -text -crls $C/ca_crl.pem | grep -E 'Issuer:|Next Update'
echo "== Signed certificates"
sudo find $C/signed -name '*.pem' -exec openssl x509 -in {} -noout -subject -enddate \;
```
Output:
```
== CA certificates (ca_crt.pem, in bundle order)
            Not After : Dec 21 21:15:02 2041 GMT
        Subject: CN=Puppet CA: puppet
            Not After : Dec 21 21:15:00 2041 GMT
        Subject: CN=Puppet Root CA: 7e802cb0f14bf4
== CRLs (ca_crl.pem)
        Issuer: CN=Puppet CA: puppet
        Next Update: Dec 21 21:15:02 2041 GMT
        Issuer: CN=Puppet Root CA: 7e802cb0f14bf4
        Next Update: Dec 21 21:15:00 2041 GMT
== Signed certificates
subject=CN=puppet
notAfter=Dec 21 21:15:03 2041 GMT
subject=CN=node1
notAfter=Dec 24 23:36:21 2031 GMT
```
Note for the page: in openssl's text the "Not After" line comes BEFORE its "Subject:" line (each pair = one certificate).
`openssl x509` alone reads only the first certificate of a bundle and `openssl crl` only the first CRL; `storeutl` reads
all (also present in 24.04's OpenSSL 3.0). A node-side line that was measured (M3): `sudo openssl x509 -in $(sudo puppet
config print localcacert) -noout -enddate -fingerprint -sha256`.

---------------------------------------------------------------------------------------------------------------------
## T2. Renew before expiry, same key (07:51-07:55)

### Forms tried (07:51:22, in a scratch dir /root/ca-renew-exp; ca1.pem = bundle cert 1, ca2.pem = cert 2)
Compared with `diff <(openssl x509 -in OLD -noout -text -certopt no_validity,no_sigdump) <(... NEW ...)`:
- Root, `openssl x509 -in ca2.pem -key root_key.pem -days 5475 -out rootA.pem` (rc 0): **identical except validity and
  signature** (serial 01, subject, issuer, key, all extensions incl. SKI/AKI kept). notBefore = now (Dec 26 07:51:24),
  notAfter = now + 5475 d. (`-key` is OpenSSL 3's name for `-signkey`.)
- Intermediate, `openssl x509 -in ca1.pem -CA rootA.pem -CAkey root_key.pem -days 5475` (no -set_serial, rc 0): keeps
  subject, key and every extension, but **loses the serial** (`Serial Number: 2 (0x2)` became a random
  `2e:c1:71:72:...:94:7f`).
- Intermediate with `-set_serial 0x02` added (rc 0): **identical except validity and signature**. Used.
- Every `-CA` form prints these lines (stderr) and still exits 0 and writes a good certificate (the old CA bundle being
  expired adds a third pair, "error 10 ... certificate has expired", seen in T4):
  ```
  subject=CN=Puppet CA: puppet
  Error with certificate - error 20 at depth 0
  unable to get local issuer certificate
  subject=CN=Puppet CA: puppet
  Error with certificate - error 21 at depth 0
  unable to verify the first certificate
  ```
  The page should tell the operator these lines are expected.
- Available on 26.04's openssl x509 (from `-help`): `-not_after`, `-not_before`, `-preserve_dates`, `-copy_extensions`
  (CSR only), `-clrext`, `-set_serial`. No `-copy_extensions` is needed: a certificate input keeps its extensions.

### Renew block as run (07:51:48), rc 0
```
C=/etc/puppetlabs/puppetserver/ca
W=/root/ca-renew-$(date +%F)
DAYS=5475
sudo install -d -m 0700 $W
sudo awk -v W=$W '/BEGIN CERTIFICATE/{n++} {print > (W "/ca" n ".pem")}' $C/ca_crt.pem
sudo openssl x509 -in $W/ca2.pem -key $C/root_key.pem -days $DAYS -out $W/root.new.pem
sudo openssl x509 -in $W/ca1.pem -CA $W/root.new.pem -CAkey $C/root_key.pem \
  -set_serial 0x$(sudo openssl x509 -in $W/ca1.pem -noout -serial | cut -d= -f2) \
  -days $DAYS -out $W/ca.new.pem
sudo sh -c "cat $W/ca.new.pem $W/root.new.pem > $W/ca_crt.new.pem"
```
(output: only the expected "Error with certificate" lines above.)

### Check block as run (07:52:00)
```
C=/etc/puppetlabs/puppetserver/ca
W=/root/ca-renew-$(date +%F)
for p in "ca1.pem ca.new.pem" "ca2.pem root.new.pem"; do set -- $p
  diff <(sudo openssl x509 -in $W/$1 -noout -text -certopt no_validity,no_sigdump) \
       <(sudo openssl x509 -in $W/$2 -noout -text -certopt no_validity,no_sigdump) \
    && echo "$2: same as $1 apart from dates and signature"
done
sudo openssl storeutl -noout -text -certs $W/ca_crt.new.pem | grep -E 'Subject:|Serial|Not Before|Not After'
sudo find $C/signed -name '*.pem' -exec openssl verify -CAfile $W/ca_crt.new.pem {} +
```
Output:
```
ca.new.pem: same as ca1.pem apart from dates and signature
root.new.pem: same as ca2.pem apart from dates and signature
        Serial Number: 2 (0x2)
            Not Before: Dec 26 07:51:50 2026 GMT
            Not After : Dec 22 07:51:50 2041 GMT
        Subject: CN=Puppet CA: puppet
        Serial Number: 1 (0x1)
            Not Before: Dec 26 07:51:50 2026 GMT
            Not After : Dec 22 07:51:50 2041 GMT
        Subject: CN=Puppet Root CA: 7e802cb0f14bf4
/etc/puppetlabs/puppetserver/ca/signed/puppet.pem: OK
/etc/puppetlabs/puppetserver/ca/signed/node1.pem: OK
```
Extra check (root as the only trust anchor): `openssl verify -CAfile $W/root.new.pem -untrusted $W/ca.new.pem` on both
signed certificates: both OK. New intermediate SHA256 24:F4:49:95:...:BF:0B, new root 08:E7:4F:35:...:5E:1C.
Note: notBefore becomes "now" (ca_extend keeps the old notBefore; here `-not_before` would do that on 26.04, not tested).
Node certificates whose notBefore is earlier than the new CA's notBefore verify OK (shown above).

### Install block as run (07:52:10), restart rc 0, puppetserver active at 07:52:26
```
C=/etc/puppetlabs/puppetserver/ca
W=/root/ca-renew-$(date +%F)
sudo cp -p $C/ca_crt.pem $C/ca_crt.pem.bak-$(date +%F)
sudo install -o puppet -g puppet -m 0640 $W/ca_crt.new.pem $C/ca_crt.pem
sudo systemctl restart puppetserver
```
After: `ca_crt.pem` puppet:puppet 0640 Dec 26 07:52, `ca_crt.pem.bak-2026-12-26` puppet:puppet 0640 Dec 25 21:15 (shown
with `sudo find $C -maxdepth 1 -name 'ca_crt.pem*' -exec ls -l {} +`; the plain `ls -l $C/ca_crt.pem*` failed: "ls: cannot
access '/etc/puppetlabs/puppetserver/ca/ca_crt.pem*': No such file or directory", the glob does not expand in the 0750 dir).
The restart did NOT touch the master's own agent copy /etc/puppetlabs/puppet/ssl/certs/ca.pem (still the old 83:36:...
file) nor the CRL.

### Agents
- node1 `sudo puppet agent -t` (07:52:34): **rc 2, no TLS error**; its CA file still the OLD one (notAfter Dec 21 21:15:02
  2041, 83:36:42:7E:...:CA:62, mtime Dec 25 23:31). (The changes in that run are this snapshot's code drift, not CA.)
- node1 `sudo puppet agent -t --ca_refresh_interval 1s` (07:53:13): rc 2; the CA file is now the renewed bundle
  (notAfter Dec 22 07:51:50 2041, first cert 24:F4:49:95:...:BF:0B). Log lines:
  ```
  Info: Refreshing CA certificate
  Info: Refreshed CA certificate: 93:29:7A:6B:B4:4D:FE:56:75:9D:89:33:50:DF:87:A2:59:70:C2:0D:39:05:29:D9:8E:7A:01:47:EE:35:0C:4B
  Info: Refreshing CRL
  Info: CRL is unmodified, using existing CRL
  ```
  The "Refreshed CA certificate" value is the **SHA-256 of the whole bundle file**, not a certificate fingerprint:
  `sudo sha256sum` of the master's ca_crt.pem, of $W/ca_crt.new.pem and of node1's new ca.pem all = 93297a6b...0c4b.
  `1s` is accepted by the setting.
- Plain run, no override, after ageing the local CA file (lab arrangement, not a page block: `sudo touch -d '-25 hours'
  /var/lib/puppet/ssl/certs/ca.pem`, 07:54:43): the plain `puppet agent -t` printed "Info: Refreshing CA certificate" /
  "Info: Refreshed CA certificate: 93:29:7A:...:0C:4B" by itself. So the refresh is decided by the local CA file's age
  vs ca_refresh_interval (86400 s): every agent picks the renewed CA up on its first run once its CA file is a day old,
  with no setting and no hand step. (That run was cut by `| head` in my command, rc 1 = SIGPIPE; the next plain run rc 2.)
- The master's own agent (07:53:50): plain `sudo puppet agent -t` rc 2, local ca.pem NOT refreshed (6c93482e... = old);
  `--ca_refresh_interval 1s` rc 2, same "Refreshing / Refreshed CA certificate: 93:29:..." lines, its ca.pem now the renewed
  bundle (notAfter Dec 22 07:51:50 2041). Same mechanism as any agent.

---------------------------------------------------------------------------------------------------------------------
## T3. The CRL (07:55-07:59)

- Renewing the CA certificates changed nothing in ca_crl.pem (nextUpdate still Dec 21 21:15:02 / 21:15:00 2041, checked
  after the restart). A puppetserver restart does not refresh it either.
- The old CRLs verify against the renewed bundle (same names and keys), both rc 0 "verify OK":
  `sudo openssl crl -in $W/crl1.pem -CAfile $W/ca_crt.new.pem -noout` and the same for crl2.pem; and
  `sudo find $C/signed -name '*.pem' -exec openssl verify -crl_check_all -CRLfile $C/ca_crl.pem -CAfile $W/ca_crt.new.pem {} +`
  → puppet.pem OK, node1.pem OK.
- **The CRLs expire with the OLD CA**: nextUpdate = old notAfter (M2). After a renewal the root CRL ends ~10.5 h before
  the renewed root here (2041-12-21 21:15:00 vs 2041-12-22 07:51:50); in a renewal near expiry it ends at the old expiry.

### What OpenVox 8 does by itself (measured + read in puppetserver 8.19's own source in its jar)
- `puppetserver ca prune` (server stopped, 07:55:39; rc 0): "Total number of certificates found in Puppet's CRL is: 0." /
  "No matching revocations found in the CRL for pruning"; ca_crl.pem unchanged (same sha256). Not a refresh.
- `puppetserver ca generate --certname p8test-crl.example.com` (rc 0; it first prints "Error:\n    Signed certificate
  p8test-crl.example.com could not be found on the CA" and then succeeds) and `puppetserver ca revoke --certname
  p8test-crl.example.com` (rc 0, "Certificate for p8test-crl.example.com has been revoked"), 07:56:02-06: puppetserver
  rewrote **only the first CRL** (CN=Puppet CA: puppet): lastUpdate Dec 26 07:56:05, **nextUpdate Dec 25 07:56:06 2031
  (now + 5 years)**, CRL number 1, serial 03 revoked; the root CRL was carried over unchanged (nextUpdate Dec 21 21:15:00
  2041). The file's mode became 0644 (was 0640). infra_crl.pem untouched.
- Automatic renewal of the CA CRL: puppetserver 8.19's CA service runs `maybe-update-crls-for-expiration` at start and
  then every 24 h (`interspaced one-day-ms` in certificate_authority_service.clj; `crl-expiration-window-days 30` in
  certificate_authority.clj); it re-signs only the first CRL in ca_crl.pem (`[our-full-crl & rest-of-full-chain]`, the rest
  copied as is). Measured (07:59:07, lab arrangement, not a page block): an intermediate CRL with nextUpdate Jan 5 2027
  (+10 days, made with `openssl ca -gencrl ... -cert $W/ca.new.pem -keyfile $C/ca_key.pem -crldays 10`) installed, then
  `systemctl restart puppetserver`; the log said
  `2026-12-26T07:59:24.369Z INFO  [...Worker-3] [p.p.certificate-authority] CA CRL expiring within 30 days, updating.`
  and the CA CRL became Last Update Dec 26 07:59:23 2026 / Next Update Dec 25 07:59:24 2031; the root CRL stayed as it was.
  So: **the intermediate CA's CRL needs no action** (renewed by puppetserver within 30 days of expiry, to +5 years, and on
  every revoke); **the root CA's CRL is never renewed by OpenVox** and must be re-signed by hand with openssl when the
  root is renewed (or before its nextUpdate).
- Node side: a plain run right after the revoke did not fetch the new CRL (crl.pem unchanged); `sudo puppet agent -t
  --crl_refresh_interval 1s` (07:56:16) rc 2, "Info: Refreshing CRL" / "Info: Refreshed CRL: 58:FE:6B:96:...:27:5F" (again
  the file's sha256) and node1's crl.pem then held the new CA CRL (nextUpdate Dec 25 07:56:06 2031). Plain runs pick it up
  once the local crl.pem is older than crl_refresh_interval (86400 s), as with the CA file.
- The master's own hostcrl (/etc/puppetlabs/puppet/ssl/crl.pem) is kept equal to ca_crl.pem by puppetserver itself (a file
  watcher on the CA dir copies cacrl to hostcrl when ca_crl.pem changes: certificate_authority_service.clj lines 77-87,
  `retrieve-ca-crl!`). By contrast the master's localcacert is copied from cacert only when it does not exist
  (certificate_authority.clj ~1329): the master's own CA copy is NOT kept in sync.

### Root CRL re-sign block as run (07:57:10), rc 0
```
C=/etc/puppetlabs/puppetserver/ca
W=/root/ca-renew-$(date +%F)
DAYS=5475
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
sudo openssl crl -in $W/crl2.new.pem -CAfile $W/ca_crt.new.pem -noout
sudo sh -c "cat $W/crl1.pem $W/crl2.new.pem > $W/ca_crl.new.pem"
sudo find $C/signed -name '*.pem' -exec openssl verify -crl_check_all -CRLfile $W/ca_crl.new.pem -CAfile $C/ca_crt.pem {} +
```
Output: "Using configuration from /root/ca-renew-2026-12-26/rootcrl.cnf"; the diff of old vs new root CRL text showed only
Last Update (Dec 26 07:57:13 2026), Next Update (Dec 22 07:57:13 2041) and CRL Number (0 → 1); "verify OK"; then
`p8test-crl.example.com: error 23 ... certificate revoked` (expected, the throwaway), puppet.pem OK, node1.pem OK.
(The root has never revoked anything, so an empty index is correct for it. The block always writes CRL number 1: a second
root-CRL renewal would repeat number 1; agents accepted that in T4b.)

### Install block as run (07:57:22), restart rc 0
```
C=/etc/puppetlabs/puppetserver/ca
W=/root/ca-renew-$(date +%F)
sudo cp -p $C/ca_crl.pem $C/ca_crl.pem.bak-$(date +%F)
sudo install -o puppet -g puppet -m 0644 $W/ca_crl.new.pem $C/ca_crl.pem
sudo systemctl restart puppetserver
```
After: Puppet CA CRL nextUpdate Dec 25 07:56:06 2031, Root CRL nextUpdate Dec 22 07:57:13 2041. node1
`sudo puppet agent -t --crl_refresh_interval 1s`: rc 2, "Info: Refreshing CRL" / "Info: Refreshed CRL:
5A:91:AB:62:...:CE:E3" (= sha256 of ca_crl.pem); node1's crl.pem then carried both new nextUpdates.
(Mode 0644 because puppetserver itself writes ca_crl.pem 0644; the installer's original was 0640. Either works.)

---------------------------------------------------------------------------------------------------------------------
## T4. Revive an expired CA, clocks untouched (08:00-08:10, after a fresh restore at 07:59:48-08:00:19)

Both VMs' clocks = the laptop's (08:00:23 / 08:00:25), NTPSynchronized=no, not changed.

### Short CA (08:00:46), as T2 but `-not_after` (present in 26.04's OpenSSL 3.5)
```
C=/etc/puppetlabs/puppetserver/ca
W=/root/ca-renew-$(date +%F)
END=$(date -u -d '+6 minutes' +%Y%m%d%H%M%SZ); echo "END=$END"
sudo install -d -m 0700 $W
sudo awk -v W=$W '/BEGIN CERTIFICATE/{n++} {print > (W "/ca" n ".pem")}' $C/ca_crt.pem
sudo openssl x509 -in $W/ca2.pem -key $C/root_key.pem -not_after $END -out $W/root.short.pem
sudo openssl x509 -in $W/ca1.pem -CA $W/root.short.pem -CAkey $C/root_key.pem \
  -set_serial 0x$(sudo openssl x509 -in $W/ca1.pem -noout -serial | cut -d= -f2) \
  -not_after $END -out $W/ca.short.pem
sudo sh -c "cat $W/ca.short.pem $W/root.short.pem > $W/ca_crt.short.pem"
(+ the T2 diff/verify checks, then:)
sudo cp -p $C/ca_crt.pem $C/ca_crt.pem.bak-$(date +%F)
sudo install -o puppet -g puppet -m 0640 $W/ca_crt.short.pem $C/ca_crt.pem
sudo systemctl restart puppetserver
```
END=20261226080647Z; both certs "same ... apart from dates and signature"; Not Before Dec 26 08:00:47, Not After Dec 26
08:06:47 2026 (both); both signed certs OK; restart rc 0 at 08:01:03; ca_crt.pem sha256 35d5a57f...2888.
node1 and the master's agent fetched it with `sudo puppet agent -t --ca_refresh_interval 1s` (08:01:09-08:02:07, rc 2 both,
"Refreshed CA certificate: 35:D5:A5:7F:...:28:88"); both local CA files then notAfter Dec 26 08:06:47 2026.

### Expired: **08:06:47 UTC**
- node1 `sudo puppet agent -t` (08:07:19), rc 1:
  ```
  Error: The certificate 'CN=Puppet Root CA: 7e802cb0f14bf4' has expired, verify time is synchronized
  Error: Could not obtain certificates: The certificate 'CN=Puppet Root CA: 7e802cb0f14bf4' has expired, verify time is synchronized
  ```
- The master's agent (08:07:26): the same two lines, rc 1. `sudo puppetserver ca list --all`, rc 1:
  ```
  Fatal error when running action 'list'
    Error: Failed connecting to https://puppet.example.com:8140/puppet-ca/v1/certificate_statuses/any_key
    Root cause: SSL_connect returned=1 errno=0 peeraddr=127.0.1.1:8140 state=error: certificate verify failed (certificate has expired)
  ```
  puppetserver itself stayed active.

### Renew on the master, years ahead (08:07:39): T2's renew + check + install blocks exactly, except the backup name
`ca_crt.pem.bak-$(date +%F)-expired` (a same-day backup already existed). rc 0; the extra expected x509 lines this time:
"Error with certificate - error 10 at depth 0 / certificate has expired". Both certs same apart from dates and signature,
Not After Dec 22 08:07:41 2041, both signed certs OK, restart rc 0 at 08:07:58. Master's bundle: `sudo sha256sum` =
2105d68e88b0ac341e85f9da6e72c74dfb7042ab8c7618ef1f6dda8a5c4bc404; first cert SHA256 Fingerprint
5B:47:34:35:1C:73:85:5A:98:98:6D:9B:94:F8:BD:ED:AB:B6:E8:7F:93:7D:D2:15:05:57:7B:68:2B:2B:BA:1A.

### node1 after the master's renewal (08:08:04): **does not recover by itself**
- plain `sudo puppet agent -t`, rc 1: the same two "The certificate 'CN=Puppet Root CA: 7e802cb0f14bf4' has expired,
  verify time is synchronized" lines.
- `sudo puppet agent -t --ca_refresh_interval 1s`, rc 1:
  ```
  Info: Refreshing CA certificate
  Error: certificate verify failed [certificate has expired for CN=Puppet Root CA: 7e802cb0f14bf4]
  Error: Could not obtain certificates: certificate verify failed [certificate has expired for CN=Puppet Root CA: 7e802cb0f14bf4]
  ```

### Hand step (a): curl without verification (08:08:18), then compare — WORKED
```
curl --insecure -sS -o /tmp/ca.pem https://puppet.example.com:8140/puppet-ca/v1/certificate/ca
sha256sum /tmp/ca.pem
openssl x509 -in /tmp/ca.pem -noout -subject -enddate -fingerprint -sha256
```
Output (rc 0): `2105d68e88b0ac341e85f9da6e72c74dfb7042ab8c7618ef1f6dda8a5c4bc404  /tmp/ca.pem`, `subject=CN = Puppet CA:
puppet`, `notAfter=Dec 22 08:07:41 2041 GMT`, `sha256 Fingerprint=5B:47:34:35:...:2B:BA:1A`: both equal the master's
printout (`sudo sha256sum /etc/puppetlabs/puppetserver/ca/ca_crt.pem` and `sudo openssl x509 -in .../ca_crt.pem -noout
-fingerprint -sha256`). Then (08:08:26):
```
sudo install -m 0644 /tmp/ca.pem $(sudo puppet config print localcacert)
sudo puppet agent -t
```
→ `-rw-r--r-- 1 root root 3846 Dec 26 08:08 /var/lib/puppet/ssl/certs/ca.pem`, **agent rc 2** ("Notice: Applied catalog").

### Hand step (b): the bundle's text through the terminal — WORKED
Lab arrangement first: node1's expired CA file put back from a copy taken before (a) (`sudo cp -p
/root/ca.pem.expired-lab /var/lib/puppet/ssl/certs/ca.pem`); a run then failed again with the expired-root error, rc 1.
Master side: `sudo cat /etc/puppetlabs/puppetserver/ca/ca_crt.pem` (2 certificates, no private key; sha256 2105d68e...).
Node side, the copied text as stdin (an operator pastes it and ends with Ctrl-D):
```
sudo tee $(sudo puppet config print localcacert) > /dev/null
```
Then `sudo sha256sum` of node1's file = 2105d68e... (same as the master's), root:root 0644, and `sudo puppet agent -t`:
**rc 2** (08:09).

### The master's own agent after revival (08:09:28): **does NOT work without a hand step**
- plain `sudo puppet agent -t`: rc 1, the same "The certificate 'CN=Puppet Root CA: ...' has expired" lines;
- `--ca_refresh_interval 1s`: rc 1, "Info: Refreshing CA certificate" / "Error: certificate verify failed [certificate has
  expired for CN=Puppet Root CA: 7e802cb0f14bf4]";
- `sudo puppetserver ca list --all`: rc 1, "Fatal error when running action 'list' ... certificate verify failed
  (certificate" (it uses the master agent's localcacert);
- hand step on the master (no download needed: the file is local):
  ```
  sudo install -o puppet -g puppet -m 0644 /etc/puppetlabs/puppetserver/ca/ca_crt.pem $(sudo puppet config print localcacert)
  ```
  → agent rc 2, `puppetserver ca list --all` rc 0 again.

### T4b (beyond the brief, same machines, 08:10-08:17): the root CRL expiring — it does in a real expired-CA case
Why: M2 shows the root CRL's nextUpdate equals the root's notAfter, and T3 shows nothing in OpenVox renews it, so on the
day the CA expires the root CRL expires too (the intermediate CRL is renewed by puppetserver). T4 kept long CRLs.
- Lab arrangement: a root CRL with nextUpdate Dec 26 08:15:09 (T3's block with `-crlsec 300` in its own dir), installed
  at 08:10:06, restart; node1 and the master fetched it with `--crl_refresh_interval 1s` (rc 2 both).
- After 08:15:09: node1 `sudo puppet agent -t` (08:15:30) rc 1 and the master's agent rc 1, both:
  ```
  Error: The CRL issued by 'CN=Puppet Root CA: 7e802cb0f14bf4' has expired, verify time is synchronized
  Error: Could not obtain certificates: The CRL issued by 'CN=Puppet Root CA: 7e802cb0f14bf4' has expired, verify time is synchronized
  ```
  `sudo puppetserver ca list --all`: rc 1, "... state=error: certificate verify failed (CRL has expired)".
- Master: T3's root CRL re-sign + install blocks (08:15:43; backup name `-t4b`), restart rc 0; new root CRL nextUpdate
  Dec 22 08:15:44 2041; ca_crl.pem sha256 2f466b5e653eab80ac4c549ab264e2e4635124f93567f0676112463f20cd95bd.
- node1 does NOT recover by itself: plain run rc 1 (same "The CRL issued by ... has expired" lines);
  `--crl_refresh_interval 1s` rc 1:
  ```
  Info: Refreshing CRL
  Error: certificate verify failed [CRL has expired for CN=Puppet CA: puppet]
  Error: Could not obtain certificates: certificate verify failed [CRL has expired for CN=Puppet CA: puppet]
  ```
- Hand step on node1 (08:16:07) — WORKED:
  ```
  curl --insecure -sS -o /tmp/crl.pem https://puppet.example.com:8140/puppet-ca/v1/certificate_revocation_list/ca
  sha256sum /tmp/crl.pem
  sudo install -m 0644 /tmp/crl.pem $(sudo puppet config print hostcrl)
  sudo puppet agent -t
  ```
  curl rc 0, sha256 2f466b5e... (= the master's ca_crl.pem), both nextUpdates long; **agent rc 2**.
- The master's own agent (08:16:37): **rc 2 with no hand step**; its hostcrl already equalled the new ca_crl.pem
  (puppetserver's file watcher, T3). `puppetserver ca list --all` rc 0.

---------------------------------------------------------------------------------------------------------------------
## Findings for HQ / the page author
1. OpenVox 8's CA is 2 certificates (intermediate "Puppet CA: <certname>" signed by "Puppet Root CA: <hex>"), with 2 keys
   (ca_key.pem, root_key.pem) and 2 CRLs in ca_crl.pem. The installer's CA lasts 15 years (both certs end 2041-12-21);
   node certificates 5 years (ca_ttl).
2. Renewal with the system openssl keeps everything but validity and signature; the intermediate needs `-set_serial`.
3. Agents (node1 and the master) fetch a renewed, still-valid CA by themselves once their local CA file is older than
   ca_refresh_interval (1 day); `--ca_refresh_interval 1s` forces it on the spot. The master's own CA copy is not updated
   by puppetserver (only copied when missing).
4. The CRLs end on the OLD CA's date. The intermediate's CRL is renewed by puppetserver (start + daily, within 30 days,
   to +5 years; also on every revoke). The root's CRL is never renewed by OpenVox: a renewal must re-sign it with
   `openssl ca -gencrl` (block measured), otherwise every agent (certificate_revocation = chain, the default) stops on
   the old expiry date with "The CRL issued by 'CN=Puppet Root CA: ...' has expired" and needs the CRL by hand.
5. Revive: after the CA (and so the root CRL) has expired, renewing on the master is not enough: every agent, including
   the master's own, needs the renewed CA file put in place by hand (and the CRL, if the root CRL had expired; the master
   is the exception for the CRL). `puppetserver ca` subcommands fail on the master until its own localcacert is replaced.
6. Not measured: a CA renewed with `-not_before` kept; an agent run while the master's clock and an agent's clock differ
   (the renewed CA's notBefore is "now"); whether a repeated root CRL number matters to anything other than the agent;
   renewal with the 24.04 openssl (the master is 26.04; `-key` exists in 3.0, `-not_after` does not).

---------------------------------------------------------------------------------------------------------------------
## Blocks for the page (each one measured as above; values: the CA dir and 15 years)

### (1) Status (on the master)
```
C=/etc/puppetlabs/puppetserver/ca
echo "== CA certificates (ca_crt.pem, in bundle order)"
sudo openssl storeutl -noout -text -certs $C/ca_crt.pem | grep -E 'Subject:|Not After'
echo "== CRLs (ca_crl.pem)"
sudo openssl storeutl -noout -text -crls $C/ca_crl.pem | grep -E 'Issuer:|Next Update'
echo "== Signed certificates"
sudo find $C/signed -name '*.pem' -exec openssl x509 -in {} -noout -subject -enddate \;
```
(On an agent: `sudo openssl x509 -in $(sudo puppet config print localcacert) -noout -enddate -fingerprint -sha256`.)

### (2) Renew before expiry (on the master)
2a. Make the renewed bundle (the two "Error with certificate - error 20/21" pairs it prints are expected):
```
C=/etc/puppetlabs/puppetserver/ca
W=/root/ca-renew-$(date +%F)
DAYS=5475
sudo install -d -m 0700 $W
sudo awk -v W=$W '/BEGIN CERTIFICATE/{n++} {print > (W "/ca" n ".pem")}' $C/ca_crt.pem
sudo openssl x509 -in $W/ca2.pem -key $C/root_key.pem -days $DAYS -out $W/root.new.pem
sudo openssl x509 -in $W/ca1.pem -CA $W/root.new.pem -CAkey $C/root_key.pem \
  -set_serial 0x$(sudo openssl x509 -in $W/ca1.pem -noout -serial | cut -d= -f2) \
  -days $DAYS -out $W/ca.new.pem
sudo sh -c "cat $W/ca.new.pem $W/root.new.pem > $W/ca_crt.new.pem"
```
2b. Check (two "same ... apart from dates and signature" lines, every signed certificate OK):
```
C=/etc/puppetlabs/puppetserver/ca
W=/root/ca-renew-$(date +%F)
for p in "ca1.pem ca.new.pem" "ca2.pem root.new.pem"; do set -- $p
  diff <(sudo openssl x509 -in $W/$1 -noout -text -certopt no_validity,no_sigdump) \
       <(sudo openssl x509 -in $W/$2 -noout -text -certopt no_validity,no_sigdump) \
    && echo "$2: same as $1 apart from dates and signature"
done
sudo openssl storeutl -noout -text -certs $W/ca_crt.new.pem | grep -E 'Subject:|Serial|Not Before|Not After'
sudo find $C/signed -name '*.pem' -exec openssl verify -CAfile $W/ca_crt.new.pem {} +
```
2c. Re-sign the root's CRL (same work dir; "verify OK" and every signed certificate OK, a revoked one shows "certificate
revoked"):
```
C=/etc/puppetlabs/puppetserver/ca
W=/root/ca-renew-$(date +%F)
DAYS=5475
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
sudo openssl crl -in $W/crl2.new.pem -CAfile $W/ca_crt.new.pem -noout
sudo sh -c "cat $W/crl1.pem $W/crl2.new.pem > $W/ca_crl.new.pem"
sudo find $C/signed -name '*.pem' -exec openssl verify -crl_check_all -CRLfile $W/ca_crl.new.pem -CAfile $W/ca_crt.new.pem {} +
```
(Measured with `-CAfile $C/ca_crt.pem` after the bundle was installed; before the install `$W/ca_crt.new.pem` is the
same file.)
2d. Install (backups beside the originals) and restart:
```
C=/etc/puppetlabs/puppetserver/ca
W=/root/ca-renew-$(date +%F)
sudo cp -p $C/ca_crt.pem $C/ca_crt.pem.bak-$(date +%F)
sudo cp -p $C/ca_crl.pem $C/ca_crl.pem.bak-$(date +%F)
sudo install -o puppet -g puppet -m 0640 $W/ca_crt.new.pem $C/ca_crt.pem
sudo install -o puppet -g puppet -m 0644 $W/ca_crl.new.pem $C/ca_crl.pem
sudo systemctl restart puppetserver
```
(Measured as two installs, each followed by a restart: T2 07:52, T3 07:57. One restart for both is not measured.)
Then (1) again: both CA certificates and the root CRL end in the new year.

### (3) What agents need after (2)
Nothing: each agent fetches the renewed CA (and CRL) on its first run once its local copy is a day old
(ca_refresh_interval / crl_refresh_interval = 86400 s, defaults), log lines "Info: Refreshing CA certificate" / "Info:
Refreshed CA certificate: <sha256 of the bundle file>". This includes the master's own agent. To take it at once on a
machine: `sudo puppet agent -t --ca_refresh_interval 1s --crl_refresh_interval 1s` (each flag measured separately).
The "Refreshed" value can be compared with `sudo sha256sum /etc/puppetlabs/puppetserver/ca/ca_crt.pem` on the master.
Requirement: every agent must run at least once between the renewal and the old expiry date.

### (4) Revive an expired CA
Master part: (2a)-(2d) exactly as above (the old bundle may be expired: 2a then also prints "error 10 ... certificate has
expired", rc 0), then put the renewed bundle in the master's own agent copy and check:
```
sudo install -o puppet -g puppet -m 0644 /etc/puppetlabs/puppetserver/ca/ca_crt.pem $(sudo puppet config print localcacert)
sudo puppet agent -t
sudo puppetserver ca list --all
sudo sha256sum /etc/puppetlabs/puppetserver/ca/ca_crt.pem /etc/puppetlabs/puppetserver/ca/ca_crl.pem
```
(The master's own CRL copy follows ca_crl.pem by itself; the CA copy does not.)

Per-node part (every agent; until then its runs fail with "The certificate 'CN=Puppet Root CA: ...' has expired, verify
time is synchronized" or "The CRL issued by 'CN=Puppet Root CA: ...' has expired, verify time is synchronized"):
```
curl --insecure -sS -o /tmp/ca.pem https://puppet.example.com:8140/puppet-ca/v1/certificate/ca
curl --insecure -sS -o /tmp/crl.pem https://puppet.example.com:8140/puppet-ca/v1/certificate_revocation_list/ca
sha256sum /tmp/ca.pem /tmp/crl.pem
```
Compare both sums with the master's printout above; only when they are equal:
```
sudo install -m 0644 /tmp/ca.pem $(sudo puppet config print localcacert)
sudo install -m 0644 /tmp/crl.pem $(sudo puppet config print hostcrl)
sudo puppet agent -t
```
(CA and CRL hand steps measured separately: CA in T4 at 08:08:26, CRL in T4b at 08:16:07; each rc 2. Combining the two
curls in one block is not measured as one block.)
Alternative without curl (measured for the CA file, T4 (b)): on the master `sudo cat
/etc/puppetlabs/puppetserver/ca/ca_crt.pem`, copy the text; on the node `sudo tee $(sudo puppet config print localcacert)
> /dev/null`, paste, Ctrl-D; then `sudo sha256sum $(sudo puppet config print localcacert)` equals the master's and
`sudo puppet agent -t` → rc 2.

---------------------------------------------------------------------------------------------------------------------
## End state
Both rehearsal machines left running (not restored after T4b): the master holds a renewed CA (to Dec 22 08:07:41 2041) and
renewed root CRL (to Dec 22 08:15:44 2041), backups `ca_crt.pem.bak-2026-12-26`, `ca_crt.pem.bak-2026-12-26-expired`,
`ca_crl.pem.bak-2026-12-26`, `ca_crl.pem.bak-2026-12-26-t4b`, work dir /root/ca-renew-2026-12-26; node1 and the master's
agent run rc 2. The next batch's restore clears this. `lab_lock.sh holder` printed nothing (08:17:47).
