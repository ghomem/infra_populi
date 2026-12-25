# infra_populi

A Puppet module that applies a hardened, repeatable configuration to fleets of Linux servers and desktops.

**Supported:** an OpenVox 8 master on Ubuntu 26.04 or 24.04 server; OpenVox 8 agents on Ubuntu 26.04 and 24.04 (servers
and desktops) and on RHEL 9 (servers). Ubuntu 22.04 and older are not supported. [[Classes]] shows where each class was
verified.

## Start here

* [[Why this module]]
* [[Feature list]]

## Install

* [[Puppet Master Configuration]]
* [[Hashman web configuration]]
* [[Node Configuration]]
* [[Moving from puppet_infrastructure to infra_populi]] (an existing puppet_infrastructure master)

## Use the classes

* [[Basic secure configuration]]
* [[Internal Caching Nameserver|Internal Caching Nameserver Declaration]]
* [[NGINX Static server]]
* [[NGINX Frontend]]
* [[SSL for NGINX]]
* [[Let's Encrypt certificates]]
* [[Docker container behind NGINX Frontend]]
* [[MariaDB Server]]
* [[MySQL Server]]
* [[OpenVPN Server]]
* [[Synchronization of local and remote directories]]
* [[Rsyslog Centralized Logging]]
* [[Desktop Configuration with Puppet]]

## Routine operations

* [[User management with hashman]]
* [[User management with hashman and encrypted homes]]
* [[Launching agent runs from the puppet master using SSH]]
* [[Security Updates]]
* [[Regenerate the Puppet CA]]

## Reference

* [[Classes]]: every class and define, and where it was verified
* [[Hiera reference]]: every Hiera key the module reads
* [[Ubuntu 26.04]]: what to do differently on 26.04
