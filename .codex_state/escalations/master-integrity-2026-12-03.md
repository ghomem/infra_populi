# The master after the 2026-11-26 power cut: the wider check (HQ 2026-12-02 (2) ruling 7) — for HQ

**Status: reported before any repair.** Everything below was read-only on the master (lab_exec.sh, 2026-12-03). The only
repair that follows it is the one HQ ruled already (ruling 6: reinstall python-babel-localedata); the check found
nothing else to repair.

## 1. Files written in the day before the power cut, tested for zero-filled content
- **The window:** 2026-11-25 20:26:54Z to 2026-11-26 20:36:54Z. It is the day before the dying boot's last journal
  entry (20:26:54Z), plus ten minutes' margin.
- **Selection:** every regular file on `/` and `/boot` (the master's two disk filesystems) whose mtime or ctime falls in
  the window. Result: **34,548 files.**
- **The test:**
  - Each file was read in 4 KiB blocks, counting blocks that are entirely zero.
  - A file that a package owns was also compared with dpkg's md5sum for it. dpkg lists /lib/... where the files live
    in /usr/lib/... (usrmerge), so both paths were looked up.
- **Package-owned (34,222 files):** all match their package's md5sum.
- **Not package-owned (326):**

  | what | files | result |
  |---|---:|---|
  | puppetserver reports (`/opt/puppetlabs/server/data/puppetserver/reports/`) | 94 | all parse as YAML; no zero block |
  | compiled Python caches (.pyc) | 74 | all load (marshal); no zero block |
  | dpkg's package database (`/var/lib/dpkg/info`: md5sums, lists, maintainer scripts) | 66 | `dpkg --audit` clean; the 20 md5sums files well-formed; the 15 maintainer scripts parse |
  | the deployed infra_populi module | 46 | see section 2 |
  | kernel module indexes (6.8.0-147 and 6.8.0-151) | 20 | 6.8.0-151's (the running kernel) `modules.dep` is identical to `depmod -n`'s. 6.8.0-147 is a removed kernel: its package is in state `rc`, only the index files remain, and there is nothing to regenerate them from |
  | systemd journal files | 9 | `journalctl --verify` passes on all 9. Zero blocks are expected: journal files are preallocated |
  | rotated logs and backups (.gz) | 7 | `gzip -t` passes on all 7 |
  | the initrd of 6.8.0-151 (generated 2026-11-26 09:26:30Z) | 1 | 7 zero blocks of 18,706. The 6.8.0-149 initrd generated on 2026-11-17, before the incident, has the same 7, so the zeros are part of the format. It lists (`lsinitramfs`), and the master has booted from it ever since |
  | grub.cfg | 1 | `grub-script-check` passes |
  | apt lists, apt/dpkg state, sysstat, /etc/timezone, a modprobe blacklist | 8 | `apt-get check` and `apt-cache stats` read every list; sa25 reads; the rest are short text |

- **lost+found holds 5 files that fsck salvaged in the repair.** Their names are lost.

  | entry | owner | size | what it is | matters? |
  |---|---|---:|---|---|
  | #133799 | puppet | 35,251 | a JSON fact set of puppet8master (a cache; mtime 2026-11-26 19:36Z) | no: facts are regenerated at every run |
  | #263757 | puppet | 1,011 | binary, not identified (mtime 2026-11-26 20:04Z) | unknown. puppetserver and the CA check below are healthy |
  | #264205, #265670 | root | 48,617, 91,457 | compiled AppArmor profiles (rsyslogd, snap-confine): the policy cache | no: the cache is rebuilt at boot |
  | #267652 | root | 257 | snapd's list of store categories | no |

- **Beyond the window (not asked; it was cheap and read-only):** every one of the master's 134,142 files was read the
  same way.
  - Package-owned files (116,358): the same differences as `dpkg --verify` on 2026-12-02, and no others.
    - The lab's /etc/default/puppetserver.
    - The two zeroed python-babel-localedata files.
    - vim's help.txt and tags, which vim-runtime diverts (`dpkg-divert --list`), so they are not differences.
  - Files no package owns that have a zero block (124): all are formats that carry zeros. These are journals, the apt
    and man caches, the AppArmor and snapd caches, the swap file, lastlog (sparse), the alternatives backup tar,
    locale-archive, the two initrds and a JVM perf-data file.
  - **So the babel files are the only zeroed content found on the master.** Their timestamps are the install date
    (2026-01-10), outside the window, so a window test alone would not have found them.

## 2. The r10k modules against their own checksums
- **Only 2 of the 27 Forge modules ship a `checksums.json`** (puppetserver_gem 1.1.1, resource_api 1.1.0).
  - Every file present in them matches.
  - The differences are files that are absent: 3 and 15 spec/acceptance test files.
- **So each module was also compared with its published release.** The 27 release tarballs at the Puppetfile's pinned
  versions were downloaded from the Forge API to the laptop and their file hashes compared with the master's.
  - **1,174 of 1,195 files are identical, and none differs.**
  - 21 files are missing on the master, all under spec/: puppetserver_gem 3, resource_api 15, thias-sysctl 3. Puppet
    never loads spec/.
  - The master has no file the release lacks.
- **infra_populi** is deployed by the harness, not by r10k: all 624 deployed files are identical to the repository's
  working tree at the time of the check.

## 3. The CA and certificate files
- **The CA** (`/etc/puppetlabs/puppetserver/ca`):
  - ca_crt.pem parses (CN "Puppet CA: puppet8master", one certificate, valid to 2031-01-09).
  - ca_key.pem parses and its public key is the certificate's; ca_pub.pem is the same key.
  - ca_crl.pem and infra_crl.pem each hold 1 CRL, which verifies against the CA.
  - The 8 certificates in signed/ all parse and verify against the CA.
  - inventory.txt has 10 well-formed lines; serial is 000B; requests/ is empty.
- **The master's own agent SSL** (`/etc/puppetlabs/puppet/ssl`):
  - certs/ca.pem is byte for byte the CA's ca_crt.pem.
  - puppet8master's certificate parses, and its key and public key match it.
  - It verifies against the CA with the CRL checked (valid to 2031-01-09; SAN puppet8master, puppet8master.example.com).
  - crl.pem parses; signed/puppet8master.pem equals the agent's copy.
- **The system CA bundle** (`/etc/ssl/certs/ca-certificates.crt`): all 112 certificates parse. It was renewed on
  2026-12-02: ca-certificates 20261130ubuntu0.24.04.1, in the 32-package upgrade.

## For HQ
- No repair beyond the ruled one is proposed.
- One loose end: lost+found's #263757, 1,011 unidentified bytes owned by puppet. Nothing on the master misses a file
  (puppetserver healthy, the CA checks above, every compile since). I propose to leave it in lost+found, not to delete
  it.
