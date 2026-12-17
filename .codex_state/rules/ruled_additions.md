# Ruled additions — single source (HQ 2026-12-17 ruling 1)
A class change Salatiel or HQ rules on its merits: opt-in, so that with it off the class is what it was. Neither an
upstream defect (`../upstream_defects.md`) nor a policy-B purpose fix (`local_changes.md`). Each row needs:
- the ruling, cited by date (`HQ YYYY-MM-DD ...` or `Salatiel YYYY-MM-DD ...`);
- off: the digest compare that shows the class's compiled catalog identical with the addition off
  (`IDENTICAL (diagnosis/ruled_additions/<file>)`, written by `.codex_state/tools/ruled_addition.py digest`);
- on: the check that shows the new behaviour with it on (`<check id> (variant <name>)[ and ...]: PASS on
  (results/<class>/<UTC>-author ...)`), passed on the class's current code;
- the reviewer verdict.
The class's manifest header names it (`ruled addition #N`). `record_green.sh` generates the tracker marker
`; ruled additions: #N` from these rows; the review tool checks every proof mechanically. No `|` inside a cell.
Advisor-only file.

| # | class | the addition | ruling | off | on | review | date |
|---|---|---|---|---|---|---|---|
| 1 | rsyslog_server | two Boolean parameters, both default false (class_rulings.txt): `manage_firewall` declares `firewall { '201 accept rsyslog': proto => 'tcp', dport => $port, jump => 'accept' }`, the rule the wiki had operators write; `manage_apparmor` declares `infra_populi::rsyslog_apparmor_exception` with `logs_dir => $log_root` on the Debian family when log_root is outside /var/log | HQ 2026-12-15 (5) item 8 (the documentation report's rsyslog proposal); the form, HQ 2026-12-17 ruling 1 | pending | pending | pending | 2026-12-17 |
