# The fleet compile, 2026-12-15 (HQ 2026-12-15 (5) item 2)
Every production machine's catalog compiled on the lab master against infra_populi, nothing applied, no node started
(`lab_power.sh up --master-only`). Plan: escalations/hq-2026-12-15-2-documentation-report.md §4. Tools:
`.codex_state/tools/fleet_compile_bundle.sh` (the install step, run by the advisor on Salatiel's authority) and
`.codex_state/tools/fleet_compile.sh` with `fleet_compile_filter.py`. Machines appear by label only; the label map stays
with Salatiel. The bundle and its labels.tsv were never read on the laptop.

## The five passes
Each pass installed the bundle, compiled, and removed everything from the master (checked; the line is at the end).
Passes 1-4 found faults of the run itself, not of the fleet, each fixed in the tool (commits 602185fd, a9941287,
9152fbf8 and 2b232147):
1. Unclassified errors carried no text (the filter printed whitelisted fields only): 21 machines showed only "other".
   Fixed: an unclassified message is shown in Puppet's own words (a vocabulary from Puppet's source), every quoted
   literal `<value>`, everything else `…`; the closing line the command adds to every failure is left out.
2. A message's detail sits on its indented continuation lines, and one common.pp hash, scrubbed (its name looks
   secret), became a string, so a site `fail()` stopped 18 desktops. Fixed: continuation lines joined; a scrubbed
   hash keeps its keys.
3. The passwd-layer stand-ins took no parameters (20 machines), and a template walking the scrubbed mapping failed.
   Fixed: stand-ins take the parameter names the node files pass; scrubbing keeps structure and replaces each leaf.
4. meaningful_puppet's `hosts_webfilter` is generated on the production master, not in its repository (18
   desktops). Fixed: an empty stand-in for each file its code reads that the repository lacks.
5. The results below: every remaining cause is the fleet's own or a module the lab master lacks.

## Stand-ins in the environment (what this run cannot tell)
- passwd/ layer never read: 9 classes as empty stand-ins (with the parameter names passed to them).
- Hashman's user variables: 15 placeholders.
- common.pp: 4 secret-looking values replaced leaf by leaf.
- Hiera: the export's scrubbed copy (100 values scrubbed on the production master).
- One generated meaningful_puppet file, empty.
A catalog that compiles here can still fail on production data these replace. One cause below is the stand-ins' limit:
m071 and m079 stop at "Could not find resource <value> in parameter <value>" (node file:66), a `require => User[...]`
(read by parameter name and reference type only); users are declared in the passwd/ layer, which is never read, so
those two cannot be judged here. No other cause points at a stand-in.

node files: 38; common.pp: 4 secret-looking value(s) replaced; stand-ins: 9 passwd-layer class(es), 15 Hashman variable(s), 1 meaningful_puppet file(s) its repository lacks (empty)
changed 38 file(s) or name(s) under manifests
CONVERSION CHECK PASS: 0 leftover(s) under manifests
changed 5 file(s) or name(s) under modules/meaningful_puppet
CONVERSION CHECK PASS: 0 leftover(s) under modules/meaningful_puppet
sources: infra_populi 9152fbf8; meaningful_puppet a3c8910; puppet-nodes 0941beb
hiera: version 5; 0 eyaml level(s) read as plain YAML (encrypted values are stand-in strings)
lab master: 8.34.0 (strict_variables true)
modules: 29 on the lab's modulepath; production lists 34; 13 of them not on the lab master; vocabulary: 10563 words of Puppet's source
machines: 82; without a facts file: 0; os families: Debian 79; RedHat 3; 
compile wall time: 416 s
COMPILE RESULTS
machines: 82

## Fact set: as exported (Puppet 5 agent facts, legacy facts included)
compiled 28 of 82
| label | compiled | resources | infra_populi classes | cause (first) |
|---|---|---|---|---|
| m001 | NO | - | 0 | unknown parameter: firewall action @ node file:194 |
| m002 | NO | - | 0 | unknown parameter: firewall action @ node file:37 |
| m003 | NO | - | 0 | no node statement: - @ - |
| m004 | NO | - | 0 | unknown parameter: firewall action @ node file:27 |
| m005 | yes | 74 | 7 |  |
| m006 | yes | 74 | 7 |  |
| m007 | NO | - | 0 | unknown parameter: firewall action @ node file:83 |
| m008 | yes | 295 | 16 |  |
| m009 | yes | 295 | 16 |  |
| m010 | yes | 74 | 7 |  |
| m011 | NO | - | 0 | unknown class: postgresql::globals @ meaningful_puppet/manifests/postgresql_server.pp:42 |
| m012 | NO | - | 0 | unknown parameter: firewall action @ node file:77 |
| m013 | yes | 275 | 14 |  |
| m014 | yes | 81 | 7 |  |
| m015 | NO | - | 0 | no node statement: - @ - |
| m016 | NO | - | 0 | unknown parameter: firewall action @ node file:27 |
| m017 | NO | - | 0 | unknown class: postgresql::globals @ meaningful_puppet/manifests/postgresql_server.pp:42 |
| m018 | NO | - | 0 | unknown parameter: firewall action @ node file:27 |
| m019 | NO | - | 0 | unknown parameter: firewall action @ node file:80 |
| m020 | NO | - | 0 | unknown parameter: firewall action @ node file:194 |
| m021 | NO | - | 0 | unknown class: postgresql::globals @ meaningful_puppet/manifests/postgresql_server.pp:42 |
| m022 | NO | - | 0 | unknown parameter: firewall action @ node file:51 |
| m023 | NO | - | 0 | unknown parameter: firewall action @ node file:108 |
| m024 | NO | - | 0 | unknown parameter: firewall action @ node file:80 |
| m025 | NO | - | 0 | unknown parameter: firewall action @ node file:133 |
| m026 | NO | - | 0 | unknown parameter: firewall action @ node file:194 |
| m027 | NO | - | 0 | unknown parameter: firewall action @ node file:70 |
| m028 | yes | 81 | 7 |  |
| m029 | NO | - | 0 | unknown parameter: firewall action @ node file:83 |
| m030 | NO | - | 0 | unknown parameter: firewall action @ node file:194 |
| m031 | NO | - | 0 | unknown class: postgresql::globals @ meaningful_puppet/manifests/postgresql_server.pp:42 |
| m032 | yes | 74 | 7 |  |
| m033 | NO | - | 0 | no node statement: - @ - |
| m034 | NO | - | 0 | unknown parameter: firewall action @ node file:69 |
| m035 | NO | - | 0 | unknown parameter: firewall action @ node file:70 |
| m036 | yes | 175 | 12 |  |
| m037 | NO | - | 0 | no node statement: - @ - |
| m038 | NO | - | 0 | unknown parameter: firewall action @ node file:27 |
| m039 | NO | - | 0 | unknown parameter: firewall action @ node file:83 |
| m040 | yes | 74 | 7 |  |
| m041 | yes | 144 | 12 |  |
| m042 | NO | - | 0 | unknown class: a class of no known module @ node file:14 |
| m043 | yes | 81 | 7 |  |
| m044 | yes | 74 | 7 |  |
| m045 | NO | - | 0 | unknown parameter: firewall action @ node file:22 |
| m046 | yes | 256 | 16 |  |
| m047 | yes | 81 | 7 |  |
| m048 | NO | - | 0 | unknown parameter: firewall action @ node file:69 |
| m049 | NO | - | 0 | unknown parameter: firewall action @ node file:80 |
| m050 | NO | - | 0 | unknown parameter: firewall action @ node file:84 |
| m051 | NO | - | 0 | no node statement: - @ - |
| m052 | NO | - | 0 | unknown type: recursive_file_permissions @ node file:42 |
| m053 | yes | 81 | 7 |  |
| m054 | yes | 74 | 7 |  |
| m055 | yes | 74 | 7 |  |
| m056 | NO | - | 0 | unknown parameter: firewall action @ node file:34 |
| m057 | NO | - | 0 | unknown type: vcsrepo @ meaningful_puppet/manifests/md_simple_app.pp:48 |
| m058 | yes | 81 | 7 |  |
| m059 | NO | - | 0 | unknown parameter: meaningful_puppet::log_scanner hour @ node file:94 |
| m060 | yes | 81 | 7 |  |
| m061 | NO | - | 0 | unknown parameter: firewall action @ node file:69 |
| m062 | NO | - | 0 | unknown parameter: firewall action @ node file:70 |
| m063 | NO | - | 0 | no node statement: - @ - |
| m064 | NO | - | 0 | no node statement: - @ - |
| m065 | yes | 81 | 7 |  |
| m066 | yes | 158 | 12 |  |
| m067 | yes | 290 | 16 |  |
| m068 | NO | - | 0 | unknown parameter: firewall action @ node file:51 |
| m069 | NO | - | 0 | unknown class: m069 @ node file:96 |
| m070 | NO | - | 0 | unknown parameter: firewall action @ node file:194 |
| m071 | NO | - | 0 | other: Could not find resource <value> in parameter <value> @ node file:66 |
| m072 | NO | - | 0 | unknown parameter: firewall action @ node file:70 |
| m073 | NO | - | 0 | unknown class: postgresql::globals @ meaningful_puppet/manifests/postgresql_server.pp:42 |
| m074 | NO | - | 0 | unknown class: postgresql::globals @ meaningful_puppet/manifests/postgresql_server.pp:42 |
| m075 | yes | 149 | 12 |  |
| m076 | yes | 81 | 7 |  |
| m077 | NO | - | 0 | unknown parameter: firewall action @ node file:70 |
| m078 | NO | - | 0 | unknown parameter: firewall action @ node file:188 |
| m079 | NO | - | 0 | other: Could not find resource <value> in parameter <value> @ node file:66 |
| m080 | yes | 184 | 13 |  |
| m081 | NO | - | 0 | unknown parameter: firewall action @ node file:194 |
| m082 | yes | 74 | 7 |  |

Causes, grouped (a machine can show more than one):
| kind | what | where | machines | labels |
|---|---|---|---|---|
| no node statement | - | - | 7 | m003 m015 m033 m037 m051 m063 m064 |
| unknown class | postgresql::globals | meaningful_puppet/manifests/postgresql_server.pp:42 | 6 | m011 m017 m021 m031 m073 m074 |
| unknown parameter | firewall action | node file:194 | 6 | m001 m020 m026 m030 m070 m081 |
| unknown parameter | firewall action | node file:70 | 5 | m027 m035 m062 m072 m077 |
| unknown parameter | firewall action | node file:27 | 4 | m004 m016 m018 m038 |
| unknown parameter | firewall action | node file:69 | 3 | m034 m048 m061 |
| unknown parameter | firewall action | node file:80 | 3 | m019 m024 m049 |
| unknown parameter | firewall action | node file:83 | 3 | m007 m029 m039 |
| other | Could not find resource <value> in parameter <value> | node file:66 | 2 | m071 m079 |
| unknown parameter | firewall action | node file:51 | 2 | m022 m068 |
| unknown class | a class of no known module | node file:14 | 1 | m042 |
| unknown class | m069 | node file:96 | 1 | m069 |
| unknown parameter | firewall action | node file:108 | 1 | m023 |
| unknown parameter | firewall action | node file:133 | 1 | m025 |
| unknown parameter | firewall action | node file:188 | 1 | m078 |
| unknown parameter | firewall action | node file:22 | 1 | m045 |
| unknown parameter | firewall action | node file:34 | 1 | m056 |
| unknown parameter | firewall action | node file:37 | 1 | m002 |
| unknown parameter | firewall action | node file:77 | 1 | m012 |
| unknown parameter | firewall action | node file:84 | 1 | m050 |
| unknown parameter | meaningful_puppet::log_scanner hour | node file:94 | 1 | m059 |
| unknown type | recursive_file_permissions | node file:42 | 1 | m052 |
| unknown type | vcsrepo | meaningful_puppet/manifests/md_simple_app.pp:48 | 1 | m057 |

## Fact set: without legacy facts (what an OpenVox 8 agent sends)
compiled 28 of 82
| label | compiled | resources | infra_populi classes | cause (first) |
|---|---|---|---|---|
| m001 | NO | - | 0 | unknown parameter: firewall action @ node file:194 |
| m002 | NO | - | 0 | unknown parameter: firewall action @ node file:37 |
| m003 | NO | - | 0 | no node statement: - @ - |
| m004 | NO | - | 0 | unknown parameter: firewall action @ node file:27 |
| m005 | yes | 74 | 7 |  |
| m006 | yes | 74 | 7 |  |
| m007 | NO | - | 0 | unknown parameter: firewall action @ node file:83 |
| m008 | yes | 295 | 16 |  |
| m009 | yes | 295 | 16 |  |
| m010 | yes | 74 | 7 |  |
| m011 | NO | - | 0 | unknown class: postgresql::globals @ meaningful_puppet/manifests/postgresql_server.pp:42 |
| m012 | NO | - | 0 | unknown parameter: firewall action @ node file:77 |
| m013 | yes | 275 | 14 |  |
| m014 | yes | 81 | 7 |  |
| m015 | NO | - | 0 | no node statement: - @ - |
| m016 | NO | - | 0 | unknown parameter: firewall action @ node file:27 |
| m017 | NO | - | 0 | unknown class: postgresql::globals @ meaningful_puppet/manifests/postgresql_server.pp:42 |
| m018 | NO | - | 0 | unknown parameter: firewall action @ node file:27 |
| m019 | NO | - | 0 | unknown parameter: firewall action @ node file:80 |
| m020 | NO | - | 0 | unknown parameter: firewall action @ node file:194 |
| m021 | NO | - | 0 | unknown class: postgresql::globals @ meaningful_puppet/manifests/postgresql_server.pp:42 |
| m022 | NO | - | 0 | unknown parameter: firewall action @ node file:51 |
| m023 | NO | - | 0 | unknown parameter: firewall action @ node file:108 |
| m024 | NO | - | 0 | unknown parameter: firewall action @ node file:80 |
| m025 | NO | - | 0 | unknown parameter: firewall action @ node file:133 |
| m026 | NO | - | 0 | unknown parameter: firewall action @ node file:194 |
| m027 | NO | - | 0 | unknown parameter: firewall action @ node file:70 |
| m028 | yes | 81 | 7 |  |
| m029 | NO | - | 0 | unknown parameter: firewall action @ node file:83 |
| m030 | NO | - | 0 | unknown parameter: firewall action @ node file:194 |
| m031 | NO | - | 0 | unknown class: postgresql::globals @ meaningful_puppet/manifests/postgresql_server.pp:42 |
| m032 | yes | 74 | 7 |  |
| m033 | NO | - | 0 | no node statement: - @ - |
| m034 | NO | - | 0 | unknown parameter: firewall action @ node file:69 |
| m035 | NO | - | 0 | unknown parameter: firewall action @ node file:70 |
| m036 | yes | 175 | 12 |  |
| m037 | NO | - | 0 | no node statement: - @ - |
| m038 | NO | - | 0 | unknown parameter: firewall action @ node file:27 |
| m039 | NO | - | 0 | unknown parameter: firewall action @ node file:83 |
| m040 | yes | 74 | 7 |  |
| m041 | yes | 144 | 12 |  |
| m042 | NO | - | 0 | unknown class: a class of no known module @ node file:14 |
| m043 | yes | 81 | 7 |  |
| m044 | yes | 74 | 7 |  |
| m045 | NO | - | 0 | unknown parameter: firewall action @ node file:22 |
| m046 | yes | 256 | 16 |  |
| m047 | yes | 81 | 7 |  |
| m048 | NO | - | 0 | unknown parameter: firewall action @ node file:69 |
| m049 | NO | - | 0 | unknown parameter: firewall action @ node file:80 |
| m050 | NO | - | 0 | unknown parameter: firewall action @ node file:84 |
| m051 | NO | - | 0 | no node statement: - @ - |
| m052 | NO | - | 0 | unknown type: recursive_file_permissions @ node file:42 |
| m053 | yes | 81 | 7 |  |
| m054 | yes | 74 | 7 |  |
| m055 | yes | 74 | 7 |  |
| m056 | NO | - | 0 | unknown parameter: firewall action @ node file:34 |
| m057 | NO | - | 0 | unknown type: vcsrepo @ meaningful_puppet/manifests/md_simple_app.pp:48 |
| m058 | yes | 81 | 7 |  |
| m059 | NO | - | 0 | unknown parameter: meaningful_puppet::log_scanner hour @ node file:94 |
| m060 | yes | 81 | 7 |  |
| m061 | NO | - | 0 | unknown parameter: firewall action @ node file:69 |
| m062 | NO | - | 0 | unknown parameter: firewall action @ node file:70 |
| m063 | NO | - | 0 | no node statement: - @ - |
| m064 | NO | - | 0 | no node statement: - @ - |
| m065 | yes | 81 | 7 |  |
| m066 | yes | 158 | 12 |  |
| m067 | yes | 290 | 16 |  |
| m068 | NO | - | 0 | unknown parameter: firewall action @ node file:51 |
| m069 | NO | - | 0 | unknown class: m069 @ node file:96 |
| m070 | NO | - | 0 | unknown parameter: firewall action @ node file:194 |
| m071 | NO | - | 0 | other: Could not find resource <value> in parameter <value> @ node file:66 |
| m072 | NO | - | 0 | unknown parameter: firewall action @ node file:70 |
| m073 | NO | - | 0 | unknown class: postgresql::globals @ meaningful_puppet/manifests/postgresql_server.pp:42 |
| m074 | NO | - | 0 | unknown class: postgresql::globals @ meaningful_puppet/manifests/postgresql_server.pp:42 |
| m075 | yes | 149 | 12 |  |
| m076 | yes | 81 | 7 |  |
| m077 | NO | - | 0 | unknown parameter: firewall action @ node file:70 |
| m078 | NO | - | 0 | unknown parameter: firewall action @ node file:188 |
| m079 | NO | - | 0 | other: Could not find resource <value> in parameter <value> @ node file:66 |
| m080 | yes | 184 | 13 |  |
| m081 | NO | - | 0 | unknown parameter: firewall action @ node file:194 |
| m082 | yes | 74 | 7 |  |

Causes, grouped (a machine can show more than one):
| kind | what | where | machines | labels |
|---|---|---|---|---|
| no node statement | - | - | 7 | m003 m015 m033 m037 m051 m063 m064 |
| unknown class | postgresql::globals | meaningful_puppet/manifests/postgresql_server.pp:42 | 6 | m011 m017 m021 m031 m073 m074 |
| unknown parameter | firewall action | node file:194 | 6 | m001 m020 m026 m030 m070 m081 |
| unknown parameter | firewall action | node file:70 | 5 | m027 m035 m062 m072 m077 |
| unknown parameter | firewall action | node file:27 | 4 | m004 m016 m018 m038 |
| unknown parameter | firewall action | node file:69 | 3 | m034 m048 m061 |
| unknown parameter | firewall action | node file:80 | 3 | m019 m024 m049 |
| unknown parameter | firewall action | node file:83 | 3 | m007 m029 m039 |
| other | Could not find resource <value> in parameter <value> | node file:66 | 2 | m071 m079 |
| unknown parameter | firewall action | node file:51 | 2 | m022 m068 |
| unknown class | a class of no known module | node file:14 | 1 | m042 |
| unknown class | m069 | node file:96 | 1 | m069 |
| unknown parameter | firewall action | node file:108 | 1 | m023 |
| unknown parameter | firewall action | node file:133 | 1 | m025 |
| unknown parameter | firewall action | node file:188 | 1 | m078 |
| unknown parameter | firewall action | node file:22 | 1 | m045 |
| unknown parameter | firewall action | node file:34 | 1 | m056 |
| unknown parameter | firewall action | node file:37 | 1 | m002 |
| unknown parameter | firewall action | node file:77 | 1 | m012 |
| unknown parameter | firewall action | node file:84 | 1 | m050 |
| unknown parameter | meaningful_puppet::log_scanner hour | node file:94 | 1 | m059 |
| unknown type | recursive_file_permissions | node file:42 | 1 | m052 |
| unknown type | vcsrepo | meaningful_puppet/manifests/md_simple_app.pp:48 | 1 | m057 |

## Fact set: as Ubuntu 26.04 (OpenVox 8 facts, os rewritten; Debian-family machines only)
compiled 28 of 79; not applicable (not Debian-family): 3
| label | compiled | resources | infra_populi classes | cause (first) |
|---|---|---|---|---|
| m001 | NO | - | 0 | unknown parameter: firewall action @ node file:194 |
| m002 | NO | - | 0 | unknown parameter: firewall action @ node file:37 |
| m003 | NO | - | 0 | no node statement: - @ - |
| m004 | NO | - | 0 | unknown parameter: firewall action @ node file:27 |
| m005 | yes | 74 | 7 |  |
| m006 | yes | 74 | 7 |  |
| m007 | NO | - | 0 | unknown parameter: firewall action @ node file:83 |
| m008 | yes | 295 | 16 |  |
| m009 | yes | 295 | 16 |  |
| m010 | yes | 74 | 7 |  |
| m011 | NO | - | 0 | unknown class: postgresql::globals @ meaningful_puppet/manifests/postgresql_server.pp:42 |
| m012 | NO | - | 0 | unknown parameter: firewall action @ node file:77 |
| m013 | yes | 275 | 14 |  |
| m014 | yes | 81 | 7 |  |
| m015 | NO | - | 0 | no node statement: - @ - |
| m016 | NO | - | 0 | unknown parameter: firewall action @ node file:27 |
| m017 | NO | - | 0 | unknown class: postgresql::globals @ meaningful_puppet/manifests/postgresql_server.pp:42 |
| m018 | NO | - | 0 | unknown parameter: firewall action @ node file:27 |
| m019 | NO | - | 0 | unknown parameter: firewall action @ node file:80 |
| m020 | NO | - | 0 | unknown parameter: firewall action @ node file:194 |
| m021 | NO | - | 0 | unknown class: postgresql::globals @ meaningful_puppet/manifests/postgresql_server.pp:42 |
| m022 | NO | - | 0 | unknown parameter: firewall action @ node file:51 |
| m023 | NO | - | 0 | unknown parameter: firewall action @ node file:108 |
| m024 | NO | - | 0 | unknown parameter: firewall action @ node file:80 |
| m025 | NO | - | 0 | unknown parameter: firewall action @ node file:133 |
| m026 | NO | - | 0 | unknown parameter: firewall action @ node file:194 |
| m027 | NO | - | 0 | unknown parameter: firewall action @ node file:70 |
| m028 | yes | 81 | 7 |  |
| m030 | NO | - | 0 | unknown parameter: firewall action @ node file:194 |
| m031 | NO | - | 0 | unknown class: postgresql::globals @ meaningful_puppet/manifests/postgresql_server.pp:42 |
| m032 | yes | 74 | 7 |  |
| m033 | NO | - | 0 | no node statement: - @ - |
| m034 | NO | - | 0 | unknown parameter: firewall action @ node file:69 |
| m035 | NO | - | 0 | unknown parameter: firewall action @ node file:70 |
| m036 | yes | 175 | 12 |  |
| m037 | NO | - | 0 | no node statement: - @ - |
| m038 | NO | - | 0 | unknown parameter: firewall action @ node file:27 |
| m040 | yes | 74 | 7 |  |
| m041 | yes | 144 | 12 |  |
| m042 | NO | - | 0 | unknown class: a class of no known module @ node file:14 |
| m043 | yes | 81 | 7 |  |
| m044 | yes | 74 | 7 |  |
| m045 | NO | - | 0 | unknown parameter: firewall action @ node file:22 |
| m046 | yes | 256 | 16 |  |
| m047 | yes | 81 | 7 |  |
| m048 | NO | - | 0 | unknown parameter: firewall action @ node file:69 |
| m049 | NO | - | 0 | unknown parameter: firewall action @ node file:80 |
| m050 | NO | - | 0 | unknown parameter: firewall action @ node file:84 |
| m051 | NO | - | 0 | no node statement: - @ - |
| m052 | NO | - | 0 | unknown type: recursive_file_permissions @ node file:42 |
| m053 | yes | 81 | 7 |  |
| m054 | yes | 74 | 7 |  |
| m055 | yes | 74 | 7 |  |
| m056 | NO | - | 0 | unknown parameter: firewall action @ node file:34 |
| m057 | NO | - | 0 | unknown type: vcsrepo @ meaningful_puppet/manifests/md_simple_app.pp:48 |
| m058 | yes | 81 | 7 |  |
| m059 | NO | - | 0 | unknown parameter: meaningful_puppet::log_scanner hour @ node file:94 |
| m060 | yes | 81 | 7 |  |
| m061 | NO | - | 0 | unknown parameter: firewall action @ node file:69 |
| m063 | NO | - | 0 | no node statement: - @ - |
| m064 | NO | - | 0 | no node statement: - @ - |
| m065 | yes | 81 | 7 |  |
| m066 | yes | 158 | 12 |  |
| m067 | yes | 290 | 16 |  |
| m068 | NO | - | 0 | unknown parameter: firewall action @ node file:51 |
| m069 | NO | - | 0 | unknown class: m069 @ node file:96 |
| m070 | NO | - | 0 | unknown parameter: firewall action @ node file:194 |
| m071 | NO | - | 0 | other: Could not find resource <value> in parameter <value> @ node file:66 |
| m072 | NO | - | 0 | unknown parameter: firewall action @ node file:70 |
| m073 | NO | - | 0 | unknown class: postgresql::globals @ meaningful_puppet/manifests/postgresql_server.pp:42 |
| m074 | NO | - | 0 | unknown class: postgresql::globals @ meaningful_puppet/manifests/postgresql_server.pp:42 |
| m075 | yes | 149 | 12 |  |
| m076 | yes | 81 | 7 |  |
| m077 | NO | - | 0 | unknown parameter: firewall action @ node file:70 |
| m078 | NO | - | 0 | unknown parameter: firewall action @ node file:188 |
| m079 | NO | - | 0 | other: Could not find resource <value> in parameter <value> @ node file:66 |
| m080 | yes | 184 | 13 |  |
| m081 | NO | - | 0 | unknown parameter: firewall action @ node file:194 |
| m082 | yes | 74 | 7 |  |

Causes, grouped (a machine can show more than one):
| kind | what | where | machines | labels |
|---|---|---|---|---|
| no node statement | - | - | 7 | m003 m015 m033 m037 m051 m063 m064 |
| unknown class | postgresql::globals | meaningful_puppet/manifests/postgresql_server.pp:42 | 6 | m011 m017 m021 m031 m073 m074 |
| unknown parameter | firewall action | node file:194 | 6 | m001 m020 m026 m030 m070 m081 |
| unknown parameter | firewall action | node file:27 | 4 | m004 m016 m018 m038 |
| unknown parameter | firewall action | node file:70 | 4 | m027 m035 m072 m077 |
| unknown parameter | firewall action | node file:69 | 3 | m034 m048 m061 |
| unknown parameter | firewall action | node file:80 | 3 | m019 m024 m049 |
| other | Could not find resource <value> in parameter <value> | node file:66 | 2 | m071 m079 |
| unknown parameter | firewall action | node file:51 | 2 | m022 m068 |
| unknown class | a class of no known module | node file:14 | 1 | m042 |
| unknown class | m069 | node file:96 | 1 | m069 |
| unknown parameter | firewall action | node file:108 | 1 | m023 |
| unknown parameter | firewall action | node file:133 | 1 | m025 |
| unknown parameter | firewall action | node file:188 | 1 | m078 |
| unknown parameter | firewall action | node file:22 | 1 | m045 |
| unknown parameter | firewall action | node file:34 | 1 | m056 |
| unknown parameter | firewall action | node file:37 | 1 | m002 |
| unknown parameter | firewall action | node file:77 | 1 | m012 |
| unknown parameter | firewall action | node file:83 | 1 | m007 |
| unknown parameter | firewall action | node file:84 | 1 | m050 |
| unknown parameter | meaningful_puppet::log_scanner hour | node file:94 | 1 | m059 |
| unknown type | recursive_file_permissions | node file:42 | 1 | m052 |
| unknown type | vcsrepo | meaningful_puppet/manifests/md_simple_app.pp:48 | 1 | m057 |

## infra_populi classes in the compiled catalogs (fact set: as exported)
| class | machines |
|---|---|
| infra_populi::firewall_secure | 28 |
| infra_populi::packages_base | 28 |
| infra_populi::rsyslog_base | 27 |
| infra_populi::rsyslog_client | 27 |
| infra_populi::filesystem_base_desktop | 18 |
| infra_populi::firewall_ipv6_drop_policy_desktop | 18 |
| infra_populi::dns_client | 10 |
| infra_populi::filesystem_apt | 10 |
| infra_populi::filesystem_base | 10 |
| infra_populi::filesystem_lib64 | 10 |
| infra_populi::firewall_ipv6_drop | 10 |
| infra_populi::node_base | 10 |
| infra_populi::ssh_secure | 10 |
| infra_populi::sysmon_base | 10 |
| infra_populi::gnome_lock_screen | 9 |
| infra_populi::user_kde_lock_screen_common | 9 |
| infra_populi::firewall_addon_web | 5 |
| infra_populi::nginx_base | 5 |
| infra_populi::nginx_default_removal | 5 |
| infra_populi::nginx_frontend | 5 |
| infra_populi::puppet_commush | 1 |

## Production modules not on the lab master's modulepath (from the bundle's module list)
- npwalker-recursive_file_permissions 0.6.2
- puppet-archive 5.0.0
- puppet-boolean 2.0.2
- puppet-gitlab 9.0.0
- puppet-posix_acl 1.1.0
- puppet-rabbitmq 11.1.0
- puppetlabs-certregen 0.2.0
- puppetlabs-postgresql 6.10.2
- puppetlabs-powershell 4.0.0
- puppetlabs-pwshlib 1.1.1
- puppetlabs-reboot 2.4.0
- puppetlabs-translate 2.2.0
- puppetlabs-vcsrepo 3.2.1
REMOVED: the fleetcompile environment and /root/p8-fleet (bundle, labels, facts, Hiera, work files): verified absent; 0 cache file(s) written under a machine's name removed
