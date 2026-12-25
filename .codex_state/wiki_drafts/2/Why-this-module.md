# Why this module

infra_populi is a front end for the usual jobs of a Linux fleet. It builds a reliable, low-cost infrastructure that
does not depend on one provider, on virtual machines or physical servers.

It was written to manage many machines of each kind, all with security hardening. It covers:

- a secure baseline for every server;
- users managed in one place;
- backups;
- outgoing mail through a relay;
- nginx reverse proxies and static servers;
- firewalls and whitelists that do not lock you out.

See the [[Feature list]].

Some features are written in the module itself. Others use Forge modules, often behind a simpler class with fewer
choices.

**What it runs on:**
- **Puppet:** OpenVox 8, the open-source Puppet 8, on the master and every node.
- **Forge modules:** the versions pinned in the module's `Puppetfile`, which the master installer installs.
- **Systems:** Ubuntu 26.04 and 24.04, and RHEL 9 for the classes that support it.

**How it is checked:** every class has a behaviour set in `spec/behaviour/`. The class is applied by an OpenVox 8 agent
on a fresh machine, and the set checks from outside what the class should do. [[Classes]] lists the result per class
and release.

Use it if you want infrastructure that is reproducible, secure and cheap to run, on long-term-supported releases, and
that you can troubleshoot with the usual tools (netcat, ss, tcpdump, top). The cost is learning the basics of Puppet.
