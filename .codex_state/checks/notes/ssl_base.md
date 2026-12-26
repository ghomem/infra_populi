# ssl_base: authoring notes (the comments of .codex_state/checks/ssl_base.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::ssl_base (define; node ubuntu; required_external nginx). Fixture (params,
# never committed): myprefix p8test, myservice nginx, myservicename nginx; owner/group root and letsencrypt false at
# their defaults. The master's extra_files mount holds the lab's throwaway PKI (master_fixtures.sh): p8test.key and
# p8test.crt are a server key and certificate (CN p8test.invalid), and p8test.intermediate.crt is the throwaway CA's
# certificate that signed it, standing in for an intermediate. Probes read only the node.
# 2026-11-23 (the sweep, HQ 2026-11-23 ruling 1): Let's Encrypt material and other owners (production uses both) and
# the RedHat branch are checks in the variant runs `letsencrypt`, `owners` and `rhel`; the other-service warning names
# what is missing.
  # Correction round 2 (2026-11-18, review 20261118T212404Z): the Let's Encrypt row says what nginx_frontend_mail's set
  # covers and what no set covers.
  # Correction round 1 (2026-11-18, review 20261118T211825Z): the variant row claimed other sets cover these
  # variants; none does. It is now three rows that say what is untested and what would lift it.
# 2026-11-30 correction round 1 of the RedHat re-review pass (HQ 2026-11-30 ruling 3; review 20261130T234852Z FAIL on
# purpose): the restart check drifted the key and the bundle together before one agent run, so it would pass with either
# notify (lines 85-92, 100-107) missing. It is now two pairs, each followed by its own node agent run (node_agent.after
# lists both): the key alone drifts, then the run restores it and restarts nginx once; the bundle alone drifts, then the
# same. The combined pair is gone; each restart probe reads its own noted PID and journal cursor.
```

# 2026-12-04, HQ 2026-12-03 ruling 4 (the hand reading: owner and group, 1 production statement each, shown only by stat):
# owners-www-data-reads-the-key-and-another-user-cannot reads the key as www-data and is refused as nobody.# 2026-12-04, authoring error (author run 20261204T150203Z): www-data could not read its own key because
# /etc/ssl/private (root:ssl-cert 0710; the class does not manage it, as its comment says) stops it at the directory. The
# check now makes the directory traversable for the test only and restores it, so it shows the file's owner and 0600.
# Observation for the report: on a stock node an owner other than root (or a member of ssl-cert) cannot reach a key the
# class puts in /etc/ssl/private; nginx reads keys as root, so the frontend classes are unaffected.
# Correction (run 20261204T151511Z): /etc/ssl/private is 0700 root:root on the lab node (no ssl-cert package), not 0710;
# the check compares the directory with the mode it found.
# 2026-12-26, HQ 2026-12-26 (2) item 1 (finding 1): new check the-agent-run-that-restores-the-key-reports-none-of-it after the existing the-key-drifts (its node agent run). An agent run that replaces the deployed key printed a content diff of it (`puppet agent -t`), and the report it sends (the master stores it) kept it; the check reads the node's last-run report after the node's agent run and prints counts only. Before the fix it must FAIL.
