#!/bin/bash
# Check infra_populi's central logging on this machine: a client (rsyslog_client) or the log server (rsyslog_server).
#
#   rsyslog-check.sh [--tag TAG]          on a client: check, then send a tagged test line to the server
#   rsyslog-check.sh --find TAG           on the server: find a client's tagged line in the host tree
#   rsyslog-check.sh --self-test          on the server: send a line to its own listener over TLS and find it
#   rsyslog-check.sh --show               print what was read from the rendered configuration, check nothing
#
# It reads everything from the configuration Puppet rendered (/etc/rsyslog.d/40-forward.conf on a client,
# /etc/rsyslog.d/30-listener.conf on the server) and asks for nothing else. Run it as root (it reads the TLS key).
# Exit: 0 every check passed, 1 a check failed (each failure says what to look at), 2 usage, or not a client or server.
# P8_RSYSLOG_DIR replaces /etc/rsyslog.d (tests).

RSYSLOG_DIR="${P8_RSYSLOG_DIR:-/etc/rsyslog.d}"
CLIENT_CONF="$RSYSLOG_DIR/40-forward.conf"
SERVER_CONF="$RSYSLOG_DIR/30-listener.conf"
TLS_DIR="$RSYSLOG_DIR/tls"
failed=0

ok ()   { echo "  ok    $1"; }
bad ()  { echo "  FAIL  $1"; failed=1; }
info () { echo "  ..    $1"; }
usage () { sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; }

MODE=client TAG="" FIND=""
while [ $# -gt 0 ]; do
    case "$1" in
        --tag)       TAG="$2"; [ -n "$TAG" ] || { echo "--tag needs a value" >&2; exit 2; }; shift ;;
        --find)      MODE="find"; FIND="$2"; [ -n "$FIND" ] || { echo "--find needs the tag a client printed" >&2; exit 2; }; shift ;;
        --self-test) MODE=selftest ;;
        --show)      MODE=show ;;
        -h|--help)   usage; exit 0 ;;
        *)           echo "unknown argument: $1" >&2; usage >&2; exit 2 ;;
    esac
    shift
done

# --- the rendered configuration ------------------------------------------------------------------------------------
ROLE=""
if [ -f "$SERVER_CONF" ]; then
    ROLE=server
    PORT="$(sed -n -E 's/^[[:space:]]*port="([0-9]+)".*/\1/p' "$SERVER_CONF" | head -1)"
    LOG_ROOT="$(sed -n -E 's|^[[:space:]]*constant\(value="(.*)/hosts/"\).*|\1|p' "$SERVER_CONF" | head -1)"
    CERT="$(sed -n -E 's/.*DefaultNetstreamDriverCertFile="([^"]+)".*/\1/p' "$SERVER_CONF" | head -1)"
    KEY="$(sed -n -E 's/.*DefaultNetstreamDriverKeyFile="([^"]+)".*/\1/p' "$SERVER_CONF" | head -1)"
elif [ -f "$CLIENT_CONF" ]; then
    ROLE=client
    read -r TARGET PORT < <(sed -n -E 's/^\*\.\*[[:space:]]+@@([^:]+):([0-9]+).*/\1 \2/p' "$CLIENT_CONF" | head -1)
    FAILOVER="$(sed -n -E 's/^\*\.\*[[:space:]]+@@([^:]+):([0-9]+).*/\1/p' "$CLIENT_CONF" | sed -n 2p)"
    # shellcheck disable=SC2016  # the pattern's $ is rsyslog's legacy directive prefix, a literal
    CERT="$(sed -n -E 's/^\$DefaultNetstreamDriverCertFile[[:space:]]+(.+)$/\1/p' "$CLIENT_CONF" | head -1)"
    # shellcheck disable=SC2016
    KEY="$(sed -n -E 's/^\$DefaultNetstreamDriverKeyFile[[:space:]]+(.+)$/\1/p' "$CLIENT_CONF" | head -1)"
else
    echo "Neither $SERVER_CONF (a log server) nor $CLIENT_CONF (a client) is here: this machine declares neither" \
         "infra_populi::rsyslog_server nor infra_populi::rsyslog_client (or its agent has not run yet)." >&2
    exit 2
fi
CA="$TLS_DIR/ca.pem"

if [ "$MODE" = show ]; then
    echo "role=$ROLE"
    echo "port=$PORT"
    [ "$ROLE" = server ] && echo "log_root=$LOG_ROOT"
    [ "$ROLE" = client ] && echo "target=$TARGET" && echo "failover=${FAILOVER:-none}"
    echo "cert=$CERT"
    echo "key=$KEY"
    exit 0
fi
case "$ROLE:$MODE" in
    client:find|client:selftest) echo "--find and --self-test run on the log server; this machine is a client." >&2; exit 2 ;;
    server:client) [ -z "$TAG" ] || { echo "--tag is for a client; on the server use --find TAG or --self-test." >&2; exit 2; }
                   MODE=server ;;
esac
[ "$(id -u)" = "0" ] || { echo "Run it as root (sudo $0 ...): it reads the TLS key." >&2; exit 2; }

# --- common checks ---------------------------------------------------------------------------------------------------
echo "rsyslog $ROLE on $(hostname -s)"
if systemctl is-active --quiet rsyslog; then ok "rsyslog is running"; else bad "rsyslog is not running: systemctl status rsyslog"; fi
for f in "$CA" "$CERT" "$KEY"; do
    if [ -s "$f" ]; then ok "TLS file $f"; else bad "TLS file $f is missing or empty (rsyslog_base copies it from the agent's ssldir at each run)"; fi
done
if [ -s "$CERT" ] && [ -s "$CA" ]; then
    if openssl verify -CAfile "$CA" "$CERT" >/dev/null 2>&1; then
        ok "the certificate is signed by the Puppet CA ($(openssl x509 -noout -subject -in "$CERT" | sed 's/^subject= *//'); $(openssl x509 -noout -enddate -in "$CERT" | sed 's/^notAfter=/expires /'))"
    else
        bad "the certificate does not verify against $CA: was the CA renewed without re-signing this machine?"
    fi
fi

# --- a client --------------------------------------------------------------------------------------------------------
if [ "$ROLE" = client ]; then
    info "forwards to $TARGET:$PORT${FAILOVER:+ (failover $FAILOVER)}"
    addrs="$(getent ahosts "$TARGET" | awk '{print $1}' | sort -u | paste -sd' ')"
    if [ -n "$addrs" ]; then ok "$TARGET resolves ($addrs)"; else bad "$TARGET does not resolve: check DNS or /etc/hosts"; fi
    est=0
    for a in $addrs; do
        n="$(ss -Htn state established "( dport = :$PORT )" 2>/dev/null | awk -v a="$a" '$4 ~ "^\\[?"a"\\]?:" {c++} END {print c+0}')"
        est=$((est + n))
    done
    if [ "$est" -gt 0 ]; then ok "rsyslog holds an established connection to $TARGET:$PORT"
    else bad "no established connection to $TARGET:$PORT: is the server's port open to this machine (firewall), and is rsyslog_server's listener up?"; fi
    hs="$(timeout 15 openssl s_client -connect "$TARGET:$PORT" -CAfile "$CA" -cert "$CERT" -key "$KEY" </dev/null 2>&1)"
    if grep -q "Verify return code: 0" <<<"$hs"; then ok "TLS with $TARGET:$PORT: the server presents a certificate of the Puppet CA"
    else bad "no TLS session with $TARGET:$PORT ($(grep -m1 -E 'Verify return code|errno|refused|timed out' <<<"$hs" || echo 'no answer'))"; fi
    TAG="${TAG:-$(hostname -s)-$(date +%Y%m%dT%H%M%S)}"
    logger -t rsyslog-check "rsyslog-check $TAG"
    ok "sent a test line tagged $TAG"
    echo
    # the installed copy (the rsyslog classes' install_check_script) has the same path on the server; a downloaded copy
    # is run with bash (script change 1, HQ 2026-12-19 part B)
    if [[ "$0" == /*/bin/rsyslog-check.sh ]]; then run_as="sudo $0"; else run_as="sudo bash rsyslog-check.sh"; fi
    echo "On the log server ($TARGET), run:  $run_as --find $TAG"
    echo "(it looks for the line in <log_root>/hosts/$(hostname -s)/rsyslog-check.log)"
    exit "$failed"
fi

# --- the server ------------------------------------------------------------------------------------------------------
info "listens on $PORT, writes under $LOG_ROOT/hosts/<host>/<program>.log"
if ss -Htln "( sport = :$PORT )" 2>/dev/null | grep -q .; then ok "a listener on port $PORT"
else bad "nothing listens on port $PORT: journalctl -u rsyslog -n 50"; fi
if [ -d "$LOG_ROOT/hosts" ]; then ok "$LOG_ROOT/hosts holds $(find "$LOG_ROOT/hosts" -mindepth 1 -maxdepth 1 -type d | wc -l) host director(y/ies)"
else bad "$LOG_ROOT/hosts does not exist yet (no message has arrived, or rsyslog may not write there: a log_root outside /var/log needs the AppArmor exception)"; fi

if [ "$MODE" = selftest ]; then
    FIND="selftest-$(date +%Y%m%dT%H%M%S)"
    { printf '<14>%s %s rsyslog-check: rsyslog-check %s\n' "$(LC_ALL=C date '+%b %e %H:%M:%S')" "$(hostname -s)" "$FIND"; sleep 2; } |
        timeout 15 openssl s_client -quiet -connect "127.0.0.1:$PORT" -CAfile "$CA" -cert "$CERT" -key "$KEY" >/dev/null 2>&1
    sleep 2
    info "sent a test line over TLS to 127.0.0.1:$PORT with this machine's own certificate"
fi
if [ -n "$FIND" ]; then
    hits="$(grep -rlF -- "rsyslog-check $FIND" "$LOG_ROOT"/hosts/*/rsyslog-check.log 2>/dev/null)"
    if [ -n "$hits" ]; then ok "the line tagged $FIND is in $hits"
    else bad "no line tagged $FIND under $LOG_ROOT/hosts/*/rsyslog-check.log: run the client's check again (it says what failed there)"; fi
fi
exit "$failed"
