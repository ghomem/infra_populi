# The 24.04 lab baseline against a stock Ubuntu 24.04 cloud image (HQ 2026-12-13 (3) ruling 2)

Measured 2026-12-14 on puppet8node reverted to P8NODE_BASELINE_GREEN_v6 (the node read before anything was installed
for the comparison), against the image cloud-images.ubuntu.com/releases/noble/release,
ubuntu-24.04-server-cloudimg-amd64.squashfs as published that day (SHA256 00b9709d33192c8c..., checked against SHA256SUMS;
its manifest lists 664 packages). Names only: packages by name (versions not compared), /etc files by path, and for a
file on both sides whether its content or link target differs. The image the baseline started from is not recorded,
and the comparison shows it was not this one: the baseline was installed with Ubuntu's server installer (subiquity and
curtin's files, LVM, grub-pc, linux-generic), not from the cloud image. The node was reverted after each pass.

Counts:
- packages: image 603, node 706; only on the node 104, only in the image 1;
- /etc files: image 1333, node 1463; only on the node 155, only in the image 25, on both but different 29.

## By cause (my reading of the lists below; HQ decides re-runs from them)
1. **The server installer, not the cloud image.** Almost all of the 104 packages only on the node are what the
   installer adds: the kernel, headers, modules and tools (linux-generic, 6.8.0-100 and -151), firmware and microcode,
   GRUB (grub-pc), os-prober, thermald, upower, ubuntu-drivers-common, bpfcc-tools and bpftrace, fontconfig and the
   DejaVu fonts with libgd3 and its image libraries, libc6-dev and manpages-dev, unminimize, ubuntu-server-minimal.
   In /etc: netplan's 00-installer-config.yaml, cloud.cfg.d's subiquity and curtin files, the LVM backup and udev rule,
   multipath, fstab, default/grub, the grub-common and thermald units, apt's curtin-saved sources; and as differing
   files, apt's sources, console-setup, iscsi's initiator name and mdadm.conf.
2. **Made for the lab, already recorded:**
   - sudoers (the sudo package's file plus `/opt/puppetlabs/bin` in secure_path) and two sudoers.d files
     (codex-puppet-node, 99-salatiel-nopasswd);
   - the static resolv.conf (dns_client's harness runs before the baseline; resolv.conf and its systemd-resolved
     backup differ);
   - netplan's 60-p8-hostonly.yaml;
   - apt's lab cache (00lab-apt-cache, lab-cache-detect);
   - the agent: openvox-agent and openvox8-release, puppet.conf, the agent's certificates;
   - unattended-upgrades and the apt timers off (the image enables unattended-upgrades and both timers; the node has
     them stopped in every runlevel);
   - the identity files (hostname, hosts, machine-id, the users and groups, SSH host keys).
3. **The image is newer than the baseline:** the CA bundle differs (8 certificates only on the node, 10 only in the
   image; ca-certificates.conf and ca-certificates.crt differ), and python3-typing-extensions is in the image only.
4. **Not explained by the above:** python3-netaddr is on the node only, and no class of this repository names it.
   apparmor.d/ubuntu_pro_esm_cache and needrestart's notify script differ, and apt/preferences.d.save holds Ubuntu
   Pro's esm preferences. A lead each, not checked further.

## The lists

### pkgs.only-node
```
amd64-microcode
bpfcc-tools
bpftrace
firmware-sof-signed
fontconfig-config
fonts-dejavu-core
fonts-dejavu-mono
grub-common
grub-gfxpayload-lists
grub-pc
grub-pc-bin
grub2-common
hwdata
ieee-data
intel-microcode
iucode-tool
libaom3
libbpfcc
libc-dev-bin
libc-devtools
libc6-dev
libclang-cpp18
libclang1-18
libcrypt-dev
libdbus-glib-1-2
libde265-0
libdeflate0
libefiboot1t64
libefivar1t64
libfontconfig1
libfreetype6
libgd3
libheif-plugin-aomdec
libheif-plugin-aomenc
libheif-plugin-libde265
libheif1
libimobiledevice6
libjbig0
libjpeg-turbo8
libjpeg8
liblerc4
libllvm18
libplist-2.0-4
libsharpyuv0
libtiff6
libupower-glib3
libusbmuxd6
libwebp7
libxpm4
linux-firmware
linux-firmware-amd-graphics
linux-firmware-amd-misc
linux-firmware-broadcom-wireless
linux-firmware-intel-graphics
linux-firmware-intel-misc
linux-firmware-intel-wireless
linux-firmware-marvell-prestera
linux-firmware-marvell-wireless
linux-firmware-mediatek
linux-firmware-mellanox-spectrum
linux-firmware-misc
linux-firmware-netronome
linux-firmware-nvidia-graphics
linux-firmware-qlogic
linux-firmware-qualcomm-graphics
linux-firmware-qualcomm-misc
linux-firmware-qualcomm-wireless
linux-firmware-realtek
linux-generic
linux-headers-6.8.0-100
linux-headers-6.8.0-100-generic
linux-headers-6.8.0-151
linux-headers-6.8.0-151-generic
linux-headers-generic
linux-image-6.8.0-100-generic
linux-image-6.8.0-151-generic
linux-image-generic
linux-libc-dev
linux-modules-6.8.0-100-generic
linux-modules-6.8.0-151-generic
linux-modules-extra-6.8.0-100-generic
linux-modules-extra-6.8.0-151-generic
linux-tools-6.8.0-100
linux-tools-6.8.0-100-generic
linux-tools-6.8.0-151
linux-tools-6.8.0-151-generic
linux-tools-common
lsb-base
manpages-dev
openvox-agent
openvox8-release
os-prober
python3-bpfcc
python3-netaddr
python3-xkit
rpcsvc-proto
thermald
ubuntu-drivers-common
ubuntu-kernel-accessories
ubuntu-server-minimal
unminimize
upower
usbmuxd
wireless-regdb
```

### pkgs.only-image
```
python3-typing-extensions
```

### etc.only-node.owner
```
./.updated <no package>
./UPower/UPower.conf upower
./apt/apt.conf.d/00lab-apt-cache <no package>
./apt/keyrings/openvox-keyring.gpg openvox8-release
./apt/lab-cache-detect <no package>
./apt/preferences.d.save/ubuntu-pro-esm-apps <no package>
./apt/preferences.d.save/ubuntu-pro-esm-infra <no package>
./apt/preferences.d/openvox-release.pref openvox8-release
./apt/sources.list.d/openvox8-release.list openvox8-release
./apt/sources.list.d/ubuntu.sources.curtin.orig <no package>
./cloud/clean.d/99-installer <no package>
./cloud/cloud-init.disabled <no package>
./cloud/cloud.cfg.d/00-subiquity-disable-cloudinit-networking.cfg <no package>
./cloud/cloud.cfg.d/20-disable-cc-dpkg-grub.cfg <no package>
./cloud/cloud.cfg.d/99-installer.cfg <no package>
./cloud/cloud.cfg.d/curtin-preserve-sources.cfg <no package>
./cloud/ds-identify.cfg <no package>
./default/amd64-microcode amd64-microcode
./default/grub <no package>
./default/grub.ucf-dist <no package>
./default/intel-microcode intel-microcode
./default/puppet openvox-agent
./fonts/conf.avail/20-unhint-small-dejavu-lgc-sans-mono.conf fonts-dejavu-mono
./fonts/conf.avail/20-unhint-small-dejavu-lgc-sans.conf fonts-dejavu-core
./fonts/conf.avail/20-unhint-small-dejavu-lgc-serif.conf fonts-dejavu-core
./fonts/conf.avail/20-unhint-small-dejavu-sans-mono.conf fonts-dejavu-mono
./fonts/conf.avail/20-unhint-small-dejavu-sans.conf fonts-dejavu-core
./fonts/conf.avail/20-unhint-small-dejavu-serif.conf fonts-dejavu-core
./fonts/conf.avail/57-dejavu-sans-mono.conf fonts-dejavu-mono
./fonts/conf.avail/57-dejavu-sans.conf fonts-dejavu-core
./fonts/conf.avail/57-dejavu-serif.conf fonts-dejavu-core
./fonts/conf.avail/58-dejavu-lgc-sans-mono.conf fonts-dejavu-mono
./fonts/conf.avail/58-dejavu-lgc-sans.conf fonts-dejavu-core
./fonts/conf.avail/58-dejavu-lgc-serif.conf fonts-dejavu-core
./fonts/conf.d/10-hinting-slight.conf fontconfig-config
./fonts/conf.d/10-scale-bitmap-fonts.conf fontconfig-config
./fonts/conf.d/10-sub-pixel-rgb.conf fontconfig-config
./fonts/conf.d/10-yes-antialias.conf fontconfig-config
./fonts/conf.d/11-lcdfilter-default.conf fontconfig-config
./fonts/conf.d/20-unhint-small-dejavu-lgc-sans-mono.conf fonts-dejavu-mono
./fonts/conf.d/20-unhint-small-dejavu-lgc-sans.conf fonts-dejavu-core
./fonts/conf.d/20-unhint-small-dejavu-lgc-serif.conf fonts-dejavu-core
./fonts/conf.d/20-unhint-small-dejavu-sans-mono.conf fonts-dejavu-mono
./fonts/conf.d/20-unhint-small-dejavu-sans.conf fonts-dejavu-core
./fonts/conf.d/20-unhint-small-dejavu-serif.conf fonts-dejavu-core
./fonts/conf.d/20-unhint-small-vera.conf fontconfig-config
./fonts/conf.d/30-metric-aliases.conf fontconfig-config
./fonts/conf.d/40-nonlatin.conf fontconfig-config
./fonts/conf.d/45-generic.conf fontconfig-config
./fonts/conf.d/45-latin.conf fontconfig-config
./fonts/conf.d/48-spacing.conf fontconfig-config
./fonts/conf.d/49-sansserif.conf fontconfig-config
./fonts/conf.d/50-user.conf fontconfig-config
./fonts/conf.d/51-local.conf fontconfig-config
./fonts/conf.d/57-dejavu-sans-mono.conf fonts-dejavu-mono
./fonts/conf.d/57-dejavu-sans.conf fonts-dejavu-core
./fonts/conf.d/57-dejavu-serif.conf fonts-dejavu-core
./fonts/conf.d/58-dejavu-lgc-sans-mono.conf fonts-dejavu-mono
./fonts/conf.d/58-dejavu-lgc-sans.conf fonts-dejavu-core
./fonts/conf.d/58-dejavu-lgc-serif.conf fonts-dejavu-core
./fonts/conf.d/60-generic.conf fontconfig-config
./fonts/conf.d/60-latin.conf fontconfig-config
./fonts/conf.d/65-fonts-persian.conf fontconfig-config
./fonts/conf.d/65-nonlatin.conf fontconfig-config
./fonts/conf.d/69-unifont.conf fontconfig-config
./fonts/conf.d/70-no-bitmaps-except-emoji.conf fontconfig-config
./fonts/conf.d/80-delicious.conf fontconfig-config
./fonts/conf.d/90-synthetic.conf fontconfig-config
./fonts/conf.d/README fontconfig-config
./fonts/fonts.conf fontconfig-config
./fstab <no package>
./group- <no package>
./grub.d/00_header grub-common
./grub.d/05_debian_theme grub-common
./grub.d/10_linux grub-common
./grub.d/10_linux_zfs grub-common
./grub.d/20_linux_xen grub-common
./grub.d/25_bli grub-common
./grub.d/30_os-prober grub-common
./grub.d/30_uefi-firmware grub-common
./grub.d/40_custom grub-common
./grub.d/41_custom grub-common
./grub.d/README grub-common
./gshadow- <no package>
./init.d/grub-common grub-common
./kernel/postinst.d/zz-update-grub grub2-common
./kernel/postrm.d/zz-update-grub grub2-common
./kernel/preinst.d/intel-microcode intel-microcode
./lvm/backup/ubuntu-vg <no package>
./modprobe.d/amd64-microcode-blacklist.conf amd64-microcode
./modprobe.d/intel-microcode-blacklist.conf intel-microcode
./multipath/bindings <no package>
./multipath/wwids <no package>
./netplan/00-installer-config.yaml <no package>
./netplan/60-p8-hostonly.yaml <no package>
./passwd- <no package>
./pm/sleep.d/10_grub-common grub-common
./pollinate/add-user-agent <no package>
./profile.d/puppet-agent.csh openvox-agent
./profile.d/puppet-agent.sh openvox-agent
./puppetlabs/code/environments/production/environment.conf openvox-agent
./puppetlabs/code/environments/production/hiera.yaml openvox-agent
./puppetlabs/puppet/hiera.yaml openvox-agent
./puppetlabs/puppet/puppet.conf openvox-agent
./puppetlabs/puppet/puppet.conf.orig <no package>
./puppetlabs/puppet/ssl/certs/ca.pem <no package>
./puppetlabs/puppet/ssl/certs/puppet8node.pem <no package>
./puppetlabs/puppet/ssl/crl.pem <no package>
./puppetlabs/puppet/ssl/private_keys/puppet8node.pem <no package>
./rc2.d/K01unattended-upgrades <no package>
./rc2.d/S01grub-common <no package>
./rc3.d/K01unattended-upgrades <no package>
./rc3.d/S01grub-common <no package>
./rc4.d/K01unattended-upgrades <no package>
./rc4.d/S01grub-common <no package>
./rc5.d/K01unattended-upgrades <no package>
./rc5.d/S01grub-common <no package>
./shadow- <no package>
./ssh/ssh_host_ecdsa_key <no package>
./ssh/ssh_host_ecdsa_key.pub <no package>
./ssh/ssh_host_ed25519_key <no package>
./ssh/ssh_host_ed25519_key.pub <no package>
./ssh/ssh_host_rsa_key <no package>
./ssh/ssh_host_rsa_key.pub <no package>
./ssh/sshd_config.d/50-cloud-init.conf <no package>
./ssl/certs/36c6b318.0 <no package>
./ssl/certs/422cf4bf.0 <no package>
./ssl/certs/9cd9d94b.0 <no package>
./ssl/certs/SECOM_TLS_ECC_Root_CA_2024.pem <no package>
./ssl/certs/SECOM_TLS_RSA_Root_CA_2024.pem <no package>
./ssl/certs/Telia_EC_TLS_Root_CA_v3.pem <no package>
./ssl/certs/Telia_RSA_TLS_Root_CA_v3.pem <no package>
./ssl/certs/faf4fe6b.0 <no package>
./subgid- <no package>
./subuid- <no package>
./sudoers.d/99-salatiel-nopasswd <no package>
./sudoers.d/codex-puppet-node <no package>
./sudoers.orig <no package>
./systemd/system/cloud-init.target.wants/cloud-init-hotplugd.socket <no package>
./systemd/system/dbus-org.freedesktop.thermald.service <no package>
./systemd/system/display-manager.service.wants/gpu-manager.service <no package>
./systemd/system/emergency.target.wants/grub-initrd-fallback.service <no package>
./systemd/system/hibernate.target.wants/grub-common.service <no package>
./systemd/system/hybrid-sleep.target.wants/grub-common.service <no package>
./systemd/system/multi-user.target.wants/grub-common.service <no package>
./systemd/system/multi-user.target.wants/grub-initrd-fallback.service <no package>
./systemd/system/multi-user.target.wants/thermald.service <no package>
./systemd/system/oem-config.service.wants/gpu-manager.service <no package>
./systemd/system/rescue.target.wants/grub-initrd-fallback.service <no package>
./systemd/system/sleep.target.wants/grub-initrd-fallback.service <no package>
./systemd/system/sshd-keygen@.service.d/disable-sshd-keygen-if-cloud-init-active.conf cloud-init
./systemd/system/suspend-then-hibernate.target.wants/grub-common.service <no package>
./systemd/system/suspend.target.wants/grub-common.service <no package>
./thermald/thermal-cpu-cdev-order.xml thermald
./udev/rules.d/ubuntu--vg-ubuntu--lv.rules <no package>
```

### etc.only-image
```
./apparmor.d/nautilus
./cloud/build.info
./default/grub.d/50-cloudimg-settings.cfg
./ec2_version
./overlayroot.local.conf
./rc2.d/S01unattended-upgrades
./rc3.d/S01unattended-upgrades
./rc4.d/S01unattended-upgrades
./rc5.d/S01unattended-upgrades
./ssh/sshd_config.d/60-cloudimg-settings.conf
./ssl/certs/14bc7599.0
./ssl/certs/616816f6.0
./ssl/certs/6b99d060.0
./ssl/certs/Atos_TrustedRoot_2011.pem
./ssl/certs/Entrust_Root_Certification_Authority.pem
./ssl/certs/SecureSign_Root_CA12.pem
./ssl/certs/ca6e4ad9.0
./ssl/certs/e36a6752.0
./ssl/certs/ePKI_Root_Certification_Authority.pem
./ssl/certs/emSign_ECC_Root_CA_-_G3.pem
./sysctl.d/99-cloudimg-ipv6.conf
./systemd/system/cloud-config.target.wants/cloud-init-hotplugd.socket
./systemd/system/multi-user.target.wants/unattended-upgrades.service
./systemd/system/timers.target.wants/apt-daily-upgrade.timer
./systemd/system/timers.target.wants/apt-daily.timer
```

### etc.differ
```
./.resolv.conf.systemd-resolved.bak
./apparmor.d/ubuntu_pro_esm_cache
./apt/sources.list
./apt/sources.list.d/ubuntu.sources
./ca-certificates.conf
./cloud/cloud.cfg.d/90_dpkg.cfg
./cloud/templates/hosts.azurelinux.tmpl
./cloud/templates/sources.list.debian.tmpl
./console-setup/cached_setup_keyboard.sh
./default/console-setup
./group
./gshadow
./hostname
./hosts
./iscsi/initiatorname.iscsi
./ld.so.cache
./locale.conf
./machine-id
./mdadm/mdadm.conf
./needrestart/notify.d/400-notify-send
./passwd
./profile.d/Z99-cloud-locale-test.sh
./profile.d/Z99-cloudinit-warnings.sh
./resolv.conf (link)
./shadow
./ssl/certs/ca-certificates.crt
./subgid
./subuid
./sudoers
```
