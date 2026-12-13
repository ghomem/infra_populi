# openvpn_nm_connection — behaviour finding on Ubuntu 26.04: the profile's cipher is not offered

Found in the 26.04 pass (HQ 2026-12-09 (2) ruling 6). Reproduced by the reviewer:
checks/platforms/ubuntu2604/reviews/openvpn_nm_connection/20261212T150439Z (PASS with this finding).

## Evidence
- Author run platforms/ubuntu2604/results/openvpn_nm_connection/20261212T144550Z-author, on gnome2604 with the peer ubuntu2
  serving OpenVPN 2.6 (data-ciphers AES-256-GCM:AES-256-CBC):
  - the profile connects: tap0 10.199.0.10/24, and the server answers through the tunnel;
  - the server logged the password authentication of p8testuser;
  - the client offered `IV_CIPHERS=AES-256-GCM:AES-128-GCM:CHACHA20-POLY1305`. The profile's `cipher=AES-256-CBC`
    (templates/openvpn/connection_file.erb:13, the class default) is not among them. The tunnel ran on a GCM cipher.
- The same set on 24.04 (results/openvpn_nm_connection/20261212T145218Z-author, ALL_PASS): the client offered
  `IV_CIPHERS=AES-256-CBC`, the profile's cipher alone.
- Versions on 26.04: OpenVPN 2.7.0, network-manager-openvpn 1.12.5-1, NetworkManager 1.54.3.
- So on 26.04 the class's `cipher` parameter no longer reaches the negotiation. Against a server that offers only the
  profile's cipher, such a client would fail to agree on a data cipher (not measured: the lab's server allows GCM too).
- Production: the order file gives the class prod 0 (no production machine declares it).

## Options (more than one reasonable design, so escalated; the run continued)
1. The template also writes `data-ciphers=<%= @cipher %>` (NetworkManager-openvpn passes it as --data-ciphers): the client
   offers exactly the profile's cipher, as on 24.04. A policy-B change to a template.
2. `data-ciphers` = OpenVPN's defaults plus the profile's cipher: the client keeps the modern ciphers and still offers the
   configured one.
3. Leave it: record on the documentation list that `cipher` only names the fallback on OpenVPN 2.7 clients.

Recommended: 1. It restores the baseline's meaning of the parameter. The class is not in production.

## Authoring history of this run
Two corrections of the set before this finding, both in checks/notes/openvpn_nm_connection.md: the profile's local user
created as an account (NetworkManager 1.54 looks it up), and the cipher check reading the offered list instead of one exact
line (it showed the list above).

## 2026-12-13: resolved by local change #39 (HQ 2026-12-12 ruling 2)
- Ruled: add the configured cipher to what the client offers, not as the only one.
- On Ubuntu after 24.04 the profile carries `data-ciphers=AES-256-GCM:AES-128-GCM:CHACHA20-POLY1305:<cipher>`;
  NetworkManager-openvpn 1.12.5 passes it on. The 26.04 client now offers
  `IV_CIPHERS=AES-256-GCM:AES-128-GCM:CHACHA20-POLY1305:AES-256-CBC` (20261213T022628Z-author); 24.04 still offers
  `IV_CIPHERS=AES-256-CBC` (20261213T023532Z-author).
- Reviews PASS: Phase 1 20261213T025125Z, 26.04 20261213T030052Z, 24.04 20261213T030934Z.
