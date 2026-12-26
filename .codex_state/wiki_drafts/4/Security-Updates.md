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
never installed). A package that is updated also shows needrestart's lines before its own (`Running kernel seems to be
up-to-date.`, `No services need to be restarted.`, ...).

## Ubuntu: the relevant updates

Every night at 00:00 the node lists the packages with a security issue at or above the threshold (from Ubuntu's OVAL
data). To see that list (it is there after the first night, or once you make it now, below):

```bash
cat /var/lib/apt-check-updates/list
```

To install them:

```bash
sudo /opt/infra-populi/bin/apt-update-relevant.sh
```

It prints one line per package, as the surface update does. To make the list now (it downloads Ubuntu's OVAL data
first):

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

- The default surface lists name the release's OpenSSL library: `libssl3t64` from Ubuntu 24.04 on, `libssl1.1` before.
- `relevant_updates_method => 0` on node_base installs no nightly job and none of the scripts that make the list
  (`apt-check-updates.sh`); a machine that had the job loses it at its next agent run, and keeps the scripts it had.
- On RHEL, `infra_populi::packages_base` with `unattended_upgrades => true` installs dnf-automatic without turning any
  of its timers on: nothing updates on its own.
