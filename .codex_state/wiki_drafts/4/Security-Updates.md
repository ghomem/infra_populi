# Security Updates

You end up with the security updates a node needs installed, by one of two scripts every node has: the **surface**
update (a fixed list of exposed packages, such as openssh-server and openssl) or the **relevant** update (every package
with a security issue at or above a priority, High by default).

node_base (servers) and node_base_desktop (desktops) install the scripts. Servers install nothing on their own: you run
the scripts. Desktops install the relevant updates on their own every night at 02:00.

## You need

- [ ] A node registered with [[Node Configuration]], and a terminal on it as a user with sudo.

## Ubuntu: the surface update

```bash
sudo /opt/infra-populi/bin/apt-update-surface.sh
```

One line per package of the list: `package NAME VERSION has no update available (or was already updated)`,
`package NAME updated to version VERSION`, or `package NAME not installed` (packages that are not on the node are
never installed).

## Ubuntu: the relevant updates

Every night at 00:00 the node lists the packages with a security issue at or above the threshold (from Ubuntu's OVAL
data). To see that list:

```bash
cat /var/lib/apt-check-updates/list
```

To install them:

```bash
sudo /opt/infra-populi/bin/apt-update-relevant.sh
```

It prints one line per package, as the surface update does. To make the list again now (it takes several minutes):

```bash
sudo /opt/infra-populi/bin/apt-check-updates.sh High
```

## RHEL

```bash
sudo /opt/infra-populi/bin/yum-update-surface.sh
```

It updates openssh-server, openssh, nginx, openssl, ca-certificates and httpd when they are installed, and prints the
versions it installed. `yum-update-dist.sh` installs every update. RHEL has no relevant-updates script.

## Other scripts (Ubuntu)

- `apt-update-kernel.sh`: the kernel's metapackage (`linux-image-...`), to its newest version.
- `apt-update-dist.sh`: every update (`apt-get dist-upgrade`).
- `apt-update-pkg.sh NAME`: one package, only if it is installed.

## Choose what counts

- The threshold and the time of the nightly list are Hiera keys: `filesystem_apt::prio_threshold` (`High`; one of
  `Critical`, `High`, `Medium`, `Low`, `Negligible`), `filesystem_apt::checkhour` and `filesystem_apt::checkmin`
  (`0`, `0`). Put them in `/etc/puppetlabs/code/environments/production/data/common.yaml` on the master; prefixed with
  a node's name (`node1::filesystem_apt::prio_threshold`), for that node only.
- `relevant_updates_no_kernel => true` on node_base leaves kernel packages out of the list.
- `apt_surface_list => ['openssh-server', 'openssl', ...]` on node_base (or node_base_desktop) replaces the surface list.

## Keep in mind

- The default surface list names `libssl1.1`, which Ubuntu 24.04 and 26.04 do not have: the surface update does not
  update their OpenSSL library. The relevant updates and `apt-update-dist.sh` do.
- `relevant_updates_method => 0` on node_base installs no relevant-updates scripts, but the nightly job stays and calls
  the missing `apt-check-updates.sh`.
- On RHEL, `infra_populi::packages_base` with `unattended_upgrades => true` installs dnf-automatic without turning any
  of its timers on: nothing updates on its own.
