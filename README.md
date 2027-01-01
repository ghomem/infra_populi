# infra_populi

Puppet classes that set up and secure Linux servers and desktops: a hardened base for every machine (SSH, firewall,
time, DNS, automatic security updates, monitoring hooks), and services on top of it (NGINX with TLS, Let's Encrypt,
MariaDB and MySQL, OpenVPN, rsyslog, Docker containers, users and SSH keys through Hashman, backups).

It is the successor of [puppet_infrastructure](https://github.com/ghomem/puppet_infrastructure) 0.9.10, for OpenVox 8
(the open-source Puppet 8).

## Platforms

- **Puppet:** OpenVox 8 on the master and on every node.
- **Systems:** Ubuntu 26.04 and 24.04; RHEL 9 for the classes that support it.
- **Forge modules:** the versions pinned in [`Puppetfile`](Puppetfile). The master installer installs them.

## Install

The wiki takes you through it, one step at a time:

1. [Puppet Master Configuration](https://github.com/ghomem/infra_populi/wiki/Puppet-Master-Configuration): a new
   OpenVox 8 master with this module, from `util/install-puppet-master.sh`.
2. [Node Configuration](https://github.com/ghomem/infra_populi/wiki/Node-Configuration): each machine, from
   `util/install-puppet-node.sh`, with a node statement such as the ones in [`node-examples/`](node-examples).
3. [Moving from puppet_infrastructure to infra_populi](https://github.com/ghomem/infra_populi/wiki/Moving-from-puppet_infrastructure-to-infra_populi),
   if you run puppet_infrastructure today.

Releases are branches named `release-X.Y.Z`. The installers deploy the one you name.

## Test

Two kinds of test, both runnable from a plain clone:

- **The scripts' tests** (`util/tests/`): the installers and the conversion tool, with no root and no change to the
  machine. You need Python 3 with pytest, git and bash:

  ```bash
  python3 -m pytest util/tests
  ```

- **The behaviour suite** (`spec/behaviour/`): for each class, a check set says what the class should do on a machine.
  The runner checks a fresh machine, applies the class twice, and checks the machine again. Validating the sets needs
  no machine:

  ```bash
  spec/behaviour/run --validate
  ```

  Running a set needs a test master and a fresh machine of your own:
  [Running the behaviour tests](https://github.com/ghomem/infra_populi/wiki/Running-the-behaviour-tests). To write a
  set for a class: [Writing a check set](https://github.com/ghomem/infra_populi/wiki/Writing-a-check-set).

## Documentation

The [wiki](https://github.com/ghomem/infra_populi/wiki) has a page per feature, the class list with each class's
tested releases, and the Hiera keys the classes read.

## License

GPLv3, as in [LICENSE](LICENSE).
