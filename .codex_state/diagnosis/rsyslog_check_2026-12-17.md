# util/rsyslog-check.sh, measured in the lab (HQ 2026-12-17 ruling 3)
The script was copied to each machine and run with sudo through lab_exec.sh. Harness applies, nothing else changed.

1. **Server, end to end on itself:** rsyslog_server on puppet8node (24.04 v7, harness GREEN), `--self-test`: every check
   `ok` (service, TLS files, the certificate signed by the Puppet CA, a listener on 6514, the host tree), the test line
   sent over TLS with the node's own certificate found in /var/log/hosts/puppet8node/rsyslog-check.log; exit 0.
   `--show` read role server, port 6514, log_root /var/log and the TLS paths from the rendered listener.
2. **Server, broken:** with rsyslog stopped, `--self-test` printed three FAIL lines (not running; nothing listens on 6514;
   the line not found), each naming what to look at; exit 1.
3. **Client, server missing:** rsyslog_client on puppet8node with target p8lab-ubuntu2 while that machine was down: the
   name resolved, then FAIL for the established connection and for the TLS session (`connect:errno=113`), the test line
   sent, the command for the server printed; exit 1.
4. **Client and server:** rsyslog_server on p8lab-ubuntu2 (harness GREEN), the client's check again: the connection
   established, the TLS handshake verified against the Puppet CA, the test line sent; exit 0. On the server, `--find`
   with the client's tag: the line found in /var/log/hosts/puppet8node/rsyslog-check.log; exit 0.
