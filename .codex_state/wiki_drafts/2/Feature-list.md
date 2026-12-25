# Feature list

What infra_populi configures, by area, with its classes. [[Classes]] says where each one was verified (Ubuntu 24.04,
RHEL 9, Ubuntu 26.04).

- **A secure base for every server** (Ubuntu and RHEL 9): hardened SSH (keys only, no root login), a default-drop
  firewall, base packages, the module's local tree, time, and the update helpers. `node_base`, with `ssh_secure`,
  `firewall_secure`, `packages_base`, `filesystem_base`, `filesystem_apt` (Ubuntu), `filesystem_yum` (RHEL),
  `filesystem_sec`, `dns_client`.
- **Firewalls:** a base firewall with SSH brute-force limits and a whitelist, extra DDoS rules, IPv6 dropped, and
  add-ons that open what a role needs. `firewall`, `firewall_secure`, `firewall_secure_extra`, `firewall_ipv6_drop`,
  `firewall_ipv6_drop_policy`, `firewall_addon_web`, `firewall_addon_caching_nameserver`,
  `firewall_addon_openvpn_server`, `firewall_addon_hosting`, `firewall_addon_xrdp`.
- **Users managed in one place:** Hashman, a user directory on the master with a command line and a web portal, and the
  user accounts it feeds to every node. `hashman_base`, `hashman_web`, `user`, `user_sudoer`, `users_sudoers`,
  `user_lock`, `sftp_only`.
- **Web servers:** nginx static servers and reverse proxies (frontends), with TLS. `nginx_base`, `nginx_static`,
  `nginx_static_domain`, `nginx_frontend`, `nginx_frontend_domain`, `nginx_default_removal`.
- **Certificates:** your own certificates for nginx and postfix, or Let's Encrypt certificates through a DNS challenge
  (DigitalOcean or Hetzner DNS). `ssl_base`, `ssl_nginx`, `ssl_nginx_domain`, `ssl_postfix`, `letsencrypt_base`,
  `letsencrypt_certificate`.
- **Mail:** nodes that send mail through your relay, an SMTP submission server with TLS, and an nginx mail proxy.
  `postfix_smtp_node`, `postfix_smtp_base`, `nginx_frontend_mail`.
- **Databases:** MariaDB, and Oracle MySQL with its databases. `mariadb_server`, `mysql_server`, `mysql_db`.
- **Containers:** a Docker container run by systemd, published on 127.0.0.1 for an nginx frontend. `docker_container`.
- **VPN and network:** an OpenVPN server bridged onto a LAN, a VPN gateway with its own caching nameserver, VPN logins
  with Active Directory accounts, and desktop VPN connections; interfaces with DHCP or a static address.
  `openvpn_server`, `network_vpn`, `openvpn_domain`, `openvpn_nm_connection`, `openvpn_set_vpn_passwd_file`,
  `network_dhcp`, `network_static`.
- **DNS:** a caching nameserver, and nodes' resolvers. `caching_nameserver`, `dns_client`.
- **Central logging:** a log server and clients that forward over TLS with the nodes' Puppet certificates.
  `rsyslog_server`, `rsyslog_client`, `rsyslog_base`, `rsyslog_apparmor_exception`.
- **Monitoring:** the node-side Nagios checks a monitoring server runs (agent runs, file integrity, storage volume health, database
  dumps, certificate expiry), and monitoring users. `sysmon_base`, `sysmon_integrity_node`, `sysmon_integrity_master`,
  `sysmon_fs_health`, `sysmon_mysqldump_health`, `sysmon_puppet_cert_status`, `user_sysmon`.
- **Backups:** tar archives, rsnapshot snapshots and remote-to-local synchronisation. `backup`, `backup_rsnapshot`,
  `sync`, `puppet_backup` (the master's /etc/puppetlabs), `sysmon_backup` (the monitoring server's data).
- **The Puppet master:** its backup, the cleanup of stored reports, and helpers for the deployment user.
  `puppet_backup`, `puppet_reports_cleanup`, `puppet_commush`. On the nodes, an agent run at every boot:
  `puppet_boot_run`.
- **Desktops:** a desktop base (also for domain-joined desktops), screen locks for GNOME and KDE, per-user Linux
  policies, network share scripts, and desktop users; domain users on a Zentyal (Samba AD) server. `node_base_desktop`,
  `node_base_domain_desktop`, `gnome_lock_screen`, `user_kde_lock_screen`, `linux_policies_user`,
  `mount_shares_desktop`, `user_desktop`, `user_desktop_sudoer`, `user_samba`.
- **RHEL 9 extras:** EPEL and CodeReady Builder. `extra_packages_el`.
- **A demo application:** a small Flask web application run by gunicorn. `hello_world_flask`.
- **Installers:** `util/install-puppet-master.sh` builds a master ([[Puppet Master Configuration]]);
  `util/install-puppet-node.sh` registers a node ([[Node Configuration]]).
