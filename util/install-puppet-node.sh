#!/bin/bash
# Install and register an OpenVox 8 agent on a new node of infra_populi.
#
#   install-puppet-node.sh [--desktop] [--agent-version V] [--debug] NODENAME DOMAIN [MASTER] [WAITFORCERT]
#
#   NODENAME     the node's name; it becomes its hostname and its Puppet certname
#   DOMAIN       the operations domain (the master defaults to puppet.DOMAIN)
#   MASTER       the Puppet server's name (default: puppet.DOMAIN)
#   WAITFORCERT  seconds between certificate checks while the master has not signed yet (default: 10)
#   --desktop    a desktop: no swap, cloud-init or MTU changes, and the agent service runs after the first run
#                (a server keeps the agent service stopped and disabled: its runs are started from the master)
#   --agent-version V   install openvox-agent V (e.g. 8.24.2) instead of the newest openvox8 one; either way it is held
#   --debug      show every command's output
#
# Supported: Ubuntu 24.04 and 26.04 (server or desktop), RHEL 9 (server). Run it as root. It keeps the site's agent
# layout: vardir /var/lib/puppet, ssldir /var/lib/puppet/ssl, logdir /var/log/puppet, rundir /var/run/puppet, and adds
# /opt/puppetlabs/bin to sudo's secure_path. Every command's output goes to /var/log/install-puppet-node.log; when a
# step fails, its last lines are shown. A machine that had an earlier agent keeps its ssl directory and puppet.conf
# under dated names (/var/lib/puppet/ssl.before-<UTC>, /var/lib/puppet/puppet.conf.before-<UTC>), and a held
# puppet-agent older than 6 (puppet_infrastructure's Puppet 5 agent) is released so that openvox-agent replaces it.

LOG=/var/log/install-puppet-node.log
NODECONF=/etc/puppetlabs/puppet/puppet.conf
PUPPETBIN=/opt/puppetlabs/bin/puppet
SSLDIR=/var/lib/puppet/ssl
SWAPFILE=/swapfile
APT_LOCK_WAIT=900
# one date for everything this run keeps aside (the ssl directory, puppet.conf), so they read as one set
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"

###############################################################################
# 1) OUTPUT HELPERS
###############################################################################

print_usage () {
    echo "Usage: $0 [--desktop] [--agent-version V] [--debug] NODENAME DOMAIN [MASTER] [WAITFORCERT]"
}
# Every message goes to the screen and to the log.
logline ()       { [ -w "$LOG" ] && echo "$1" >> "$LOG"; return 0; }
print_status ()  { echo -e "\033[1;32m$1\033[0m"; logline "$1"; }
print_warning () { echo -e "\033[1;33m$1\033[0m"; logline "WARNING: $1"; }
print_error ()   { echo -e "\033[1;31m$1\033[0m" >&2; logline "ERROR: $1"; }

# run_cmd "<command>" "<what failed>": the command's output goes to the log (and the screen with --debug); on failure
# the last lines of its output are shown and the script stops.
run_cmd () {
    local cmd="$1" err_message="$2" rc
    echo "+ $cmd" >> "$LOG"
    if [ "$DEBUG" = "yes" ]; then
        bash -c "$cmd" 2>&1 | tee -a "$LOG"; rc=${PIPESTATUS[0]}
    else
        local out pid waited=0; out="$(mktemp)"
        bash -c "$cmd" > "$out" 2>&1 &
        pid=$!
        # a long step (a download over a slow link) shows that it is still working, once a minute
        while kill -0 "$pid" 2>/dev/null; do
            sleep 5; waited=$((waited + 5))
            [ $((waited % 60)) = "0" ] && echo "  ... still working ($((waited / 60)) min; this step's output goes to $LOG)"
        done
        wait "$pid"; rc=$?
        cat "$out" >> "$LOG"
        if [ "$rc" != "0" ]; then
            print_error "$err_message (exit $rc). Its last lines:"
            tail -n 15 "$out" >&2
        fi
        rm -f "$out"
    fi
    if [ "$rc" != "0" ]; then
        print_error "Stopped. The whole output is in $LOG."
        exit "$rc"
    fi
}

# Ubuntu: apt's lock is taken by Ubuntu's own background jobs (apt-daily / apt-daily-upgrade) after a boot, on their
# timers, and on 26.04 each time the power supply reports (apt's udev rule 61-apt.rules: a charger plugged in, or a VM's
# virtual battery, every few seconds). Stopping them is not enough: for as long as this script runs they are masked
# (--runtime: the mask goes at exit and with any reboot) and stopped, so none starts in the middle of the first agent
# run's package installs. Any other apt run is waited for.
APT_MASKED=no
unmask_apt () {
    [ "$APT_MASKED" = yes ] && systemctl unmask --runtime apt-daily.service apt-daily-upgrade.service >> "$LOG" 2>&1
    return 0
}
wait_for_apt () {
    [ "$OS_FAMILY" = "debian" ] || return 0
    if [ "$APT_MASKED" = no ]; then
        print_status "Holding Ubuntu's background apt jobs (apt-daily) for as long as this installer runs..."
        systemctl mask --runtime apt-daily.service apt-daily-upgrade.service >> "$LOG" 2>&1 || true
        systemctl stop apt-daily.service apt-daily-upgrade.service >> "$LOG" 2>&1 || true
        APT_MASKED=yes
        trap unmask_apt EXIT
    fi
    local waited=0
    while fuser /var/lib/dpkg/lock-frontend /var/lib/dpkg/lock /var/lib/apt/lists/lock >/dev/null 2>&1; do
        if [ "$waited" = "0" ]; then
            print_warning "apt is busy (another apt or dpkg run holds its lock); waiting for it..."
        elif [ $((waited % 60)) = "0" ]; then
            print_warning "  still waiting for apt ($((waited / 60)) min so far, at most $((APT_LOCK_WAIT / 60)) min)..."
        fi
        if [ "$waited" -ge "$APT_LOCK_WAIT" ]; then
            print_error "apt was still busy after $((APT_LOCK_WAIT / 60)) min. Run this installer again in a few minutes (it resumes safely); to see what holds apt: sudo fuser -v /var/lib/dpkg/lock-frontend"
            exit 1
        fi
        sleep 5; waited=$((waited + 5))
    done
}

###############################################################################
# 2) ARGUMENTS AND CHECKS
###############################################################################

DEBUG=no DESKTOP=no AGENT_VERSION=""
while [ "$1" != "" ]; do
    case $1 in
        --debug )          DEBUG=yes ;;
        --desktop )        DESKTOP=yes ;;
        --agent-version )  shift; AGENT_VERSION="$1"
                           [ -n "$AGENT_VERSION" ] || { print_error "--agent-version needs a version, e.g. 8.24.2"; exit 1; } ;;
        -h | --help )      print_usage; exit 0 ;;
        -* )               print_error "Unknown option: $1"; print_usage; exit 1 ;;
        * )                break ;;
    esac
    shift
done
NODENAME=$1 DOMAIN=$2 MASTER=$3 WAITFORCERT=$4
if [ -z "$NODENAME" ] || [ -z "$DOMAIN" ]; then
    print_error "NODENAME and DOMAIN are required."
    print_usage
    exit 1
fi
MASTER=${MASTER:-puppet.$DOMAIN}
WAITFORCERT=${WAITFORCERT:-10}
case "$WAITFORCERT" in ''|*[!0-9]*) print_error "WAITFORCERT must be a number of seconds, not '$WAITFORCERT'."; exit 1 ;; esac
[ "$WAITFORCERT" -ge 1 ] || WAITFORCERT=1
[ "$(id -u)" = "0" ] || { print_error "Run this as root (sudo -i, then run it again)."; exit 1; }

# shellcheck disable=SC1091
. /etc/os-release
case "${ID}:${VERSION_ID}" in
    ubuntu:24.04|ubuntu:26.04) OS_FAMILY=debian ;;
    rhel:9*)                   OS_FAMILY=redhat
                               [ "$DESKTOP" = "no" ] || { print_error "--desktop is for Ubuntu desktops only."; exit 1; } ;;
    *) print_error "This installer supports Ubuntu 24.04 and 26.04 and RHEL 9; this machine is ${PRETTY_NAME:-unknown}."
       exit 1 ;;
esac
if [ "${#NODENAME}" -gt 15 ]; then
    print_warning "NODENAME '$NODENAME' is ${#NODENAME} characters long: a node that joins a Samba/AD domain needs 15 or fewer."
fi
touch "$LOG"; chmod 0600 "$LOG"
echo "=== install-puppet-node.sh $* at $(date -Is) ===" >> "$LOG"
print_status "Installing an OpenVox 8 agent: node $NODENAME, master $MASTER ($PRETTY_NAME$([ "$DESKTOP" = yes ] && echo ', desktop'))"

###############################################################################
# 3) SWAP (servers in a container only), CLOUD-INIT AND MTU (servers)
###############################################################################

if [ "$DESKTOP" = "no" ]; then
    if [ -z "$(swapon --show)" ] && grep -q container /proc/1/environ 2>/dev/null; then
        print_status "No swap in this container: creating a 1 GB swap file..."
        run_cmd "dd if=/dev/zero of=$SWAPFILE bs=1M count=1024 && chmod 600 $SWAPFILE && mkswap $SWAPFILE && swapon $SWAPFILE" "Creating the swap file failed"
        grep -q "^$SWAPFILE " /etc/fstab || echo "$SWAPFILE  swap  swap  defaults  0  0" >> /etc/fstab
    fi
    if [ -d /etc/cloud ]; then
        print_status "Disabling cloud-init..."
        run_cmd "touch /etc/cloud/cloud-init.disabled" "Disabling cloud-init failed"
    fi
    if [ -f /etc/dhcp/dhclient.conf ] && ! grep -q "supersede interface-mtu 1500;" /etc/dhcp/dhclient.conf; then
        echo "supersede interface-mtu 1500;" >> /etc/dhcp/dhclient.conf
    fi
fi

###############################################################################
# 4) SUDO'S PATH AND THE HOSTNAME
###############################################################################

print_status "Adding /opt/puppetlabs/bin to sudo's secure_path..."
if ! grep -qE '^Defaults\s+secure_path\s*=.*/opt/puppetlabs/bin' /etc/sudoers; then
    run_cmd "cp -p /etc/sudoers /etc/sudoers.orig" "Backing up /etc/sudoers failed"
    run_cmd "sed -i -E 's|^(Defaults\s+secure_path\s*=\s*\"?[^\"]*)(\"?)\s*$|\1:/opt/puppetlabs/bin\2|' /etc/sudoers && visudo -c -q -f /etc/sudoers" "Editing sudo's secure_path failed"
fi

print_status "Setting the hostname to $NODENAME..."
run_cmd "hostnamectl set-hostname $NODENAME" "Setting the hostname failed"
# the node's own name with its domain, so its fqdn is NODENAME.DOMAIN: a cloud image's `127.0.1.1 NODENAME NODENAME` line
# is rewritten; otherwise a line is added unless the name is already there with its domain
if grep -q "^127\.0\.1\.1[[:space:]]" /etc/hosts; then
    run_cmd "sed -i -E 's/^127\.0\.1\.1[[:space:]].*$/127.0.1.1 ${NODENAME}.${DOMAIN} ${NODENAME}/' /etc/hosts" "Setting the node's name in /etc/hosts failed"
elif ! grep -qw "${NODENAME}.${DOMAIN}" /etc/hosts; then
    echo "127.0.0.1 ${NODENAME}.${DOMAIN} ${NODENAME}" >> /etc/hosts
fi

###############################################################################
# 5) THE OPENVOX 8 AGENT
###############################################################################

# The existing puppet.conf (an earlier agent's, e.g. puppet_infrastructure's Puppet 5 one), copied before the package
# step can touch it; section 6 keeps it under a dated name if it differs from the new one.
PRIOR_CONF="$(mktemp)"
[ -f "$NODECONF" ] && cp -p "$NODECONF" "$PRIOR_CONF" || : > "$PRIOR_CONF.none"

# puppet_infrastructure's installer holds puppet-agent 5.5, and openvox-agent conflicts with it: apt refuses to remove a
# held package. A held puppet-agent older than 6 is released, and apt then replaces it.
release_old_agent_hold () {
    local v
    apt-mark showhold 2>/dev/null | grep -qx puppet-agent || return 0
    v="$(dpkg-query -W -f='${Version}' puppet-agent 2>/dev/null)"
    [ -n "$v" ] && dpkg --compare-versions "$v" lt 6 || return 0
    run_cmd "apt-mark unhold puppet-agent" "Releasing the hold on puppet-agent failed"
    print_warning "Released the hold on puppet-agent $v (an earlier Puppet agent): openvox-agent replaces it."
}

print_status "Installing openvox-agent${AGENT_VERSION:+ $AGENT_VERSION} from the openvox8 repository..."
if [ "$OS_FAMILY" = "debian" ]; then
    export DEBIAN_FRONTEND=noninteractive
    wait_for_apt
    run_cmd "apt-get update" "apt-get update failed"
    wait_for_apt
    run_cmd "apt-get install -y curl ca-certificates" "Installing curl failed"
    RELEASE_DEB="/tmp/openvox8-release-ubuntu${VERSION_ID}.deb"
    run_cmd "curl -fsSL -o $RELEASE_DEB https://apt.voxpupuli.org/openvox8-release-ubuntu${VERSION_ID}.deb" "Downloading OpenVox's repository package failed"
    wait_for_apt
    run_cmd "dpkg -i $RELEASE_DEB && apt-get update" "Installing OpenVox's repository package failed"
    if [ -n "$AGENT_VERSION" ]; then
        PKG_VERSION="$(apt-cache madison openvox-agent | awk -v v="$AGENT_VERSION" '$3 ~ "^"v"-" {print $3; exit}')"
        [ -n "$PKG_VERSION" ] || { print_error "openvox-agent $AGENT_VERSION is not in the repository for Ubuntu $VERSION_ID."; exit 1; }
        AGENT_PKG="openvox-agent=$PKG_VERSION"
    else
        AGENT_PKG="openvox-agent"
    fi
    release_old_agent_hold
    wait_for_apt
    run_cmd "apt-mark unhold openvox-agent >/dev/null 2>&1; apt-get install -y --allow-downgrades $AGENT_PKG && apt-mark hold openvox-agent" "Installing openvox-agent failed"
else
    run_cmd "dnf install -y https://yum.voxpupuli.org/openvox8-release-el-9.noarch.rpm" "Installing OpenVox's repository package failed"
    if [ -n "$AGENT_VERSION" ]; then AGENT_PKG="openvox-agent-$AGENT_VERSION"; else AGENT_PKG="openvox-agent"; fi
    run_cmd "dnf install -y $AGENT_PKG 'dnf-command(versionlock)' && dnf versionlock add openvox-agent" "Installing openvox-agent failed"
fi
run_cmd "test -x $PUPPETBIN" "The agent's puppet binary is not at $PUPPETBIN"

###############################################################################
# 6) THE AGENT'S CONFIGURATION
###############################################################################

# The puppet.conf this machine had before this run, if it differs from the new one, is kept beside the ssl directory
# under the same dated name the ssl directory gets (going back to the earlier master needs both).
keep_prior_conf () {
    local kept
    [ -e "$PRIOR_CONF.none" ] && return 0
    cmp -s "$PRIOR_CONF" "$NODECONF" && return 0
    kept="$(dirname "$SSLDIR")/puppet.conf.before-$STAMP"
    run_cmd "cp -p $PRIOR_CONF $kept" "Keeping the earlier puppet.conf failed"
    print_warning "This machine's earlier puppet.conf is now $kept (kept for going back)."
}

print_status "Configuring the agent..."
[ -f "${NODECONF}.orig" ] || cp -p "$NODECONF" "${NODECONF}.orig" 2>/dev/null
cat > "$NODECONF" <<EOL
[main]
server = ${MASTER}
certname = ${NODENAME}
logdir = /var/log/puppet
vardir = /var/lib/puppet
ssldir = ${SSLDIR}
rundir = /var/run/puppet
EOL
mkdir -p /var/log/puppet /var/lib/puppet /var/run/puppet
keep_prior_conf
run_cmd "systemctl stop puppet; systemctl disable puppet" "Stopping the agent service failed"

###############################################################################
# 7) CERTIFICATE AND FIRST RUN
###############################################################################

# An ssl directory already there (a certificate from another master, another name, an image's leftovers) is moved
# aside under a dated name, never deleted: going back to the earlier master needs its certificate and key.
set_aside_ssldir () {
    [ -e "$SSLDIR" ] || return 0
    local aside
    aside="${SSLDIR}.before-$STAMP"
    run_cmd "mv $SSLDIR $aside" "Moving the earlier ssl directory aside failed"
    print_warning "This machine's earlier ssl directory is now $aside (its certificate and key, kept for going back); a new one is made for $MASTER."
}

print_status "Asking $MASTER for a certificate..."
CERTFILE="$SSLDIR/certs/${NODENAME}.pem"
# A request of this node that the master has not signed yet (an earlier run, interrupted while it waited) is kept: its
# key is the one the master signs. Anything else is moved aside (set_aside_ssldir).
if [ -f "$SSLDIR/private_keys/${NODENAME}.pem" ] && [ ! -f "$CERTFILE" ] && [ -f "$SSLDIR/certificate_requests/${NODENAME}.pem" ]; then
    print_warning "Keeping this node's pending certificate request from an earlier run (the master signs that one)."
else
    set_aside_ssldir
fi
asked=no
BOOTSTRAP="$(mktemp)"
until [ -f "$CERTFILE" ]; do
    $PUPPETBIN ssl bootstrap --waitforcert 0 > "$BOOTSTRAP" 2>&1
    # "not signed yet" is the expected answer while waiting: logged as such, not as the agent's Error lines
    if grep -q "waitforcert setting is set to 0" "$BOOTSTRAP"; then
        grep -v "waitforcert setting is set to 0\|might still need to sign" "$BOOTSTRAP" >> "$LOG"
        [ "$asked" = "yes" ] || logline "(the certificate request is sent; the master has not signed it yet)"
    else
        cat "$BOOTSTRAP" >> "$LOG"
    fi
    if [ ! -f "$CERTFILE" ]; then
        if [ "$asked" = "no" ]; then
            if ! getent hosts "$MASTER" >/dev/null; then
                print_error "This node cannot resolve the master's name $MASTER. Fix DNS (or /etc/hosts) for it, then run this again."
                exit 1
            fi
            if grep -q "Couldn't connect\|Connection refused\|No route to host\|timed out\|Failed to open TCP" "$BOOTSTRAP"; then
                print_error "The master $MASTER ($(getent hosts "$MASTER" | awk '{print $1; exit}')) does not answer on port 8140. Check that its firewall lets this node in, then run this again."
                tail -n 3 "$BOOTSTRAP" >&2
                exit 1
            fi
            # the request's own line (the same output also prints the CA's CRL fingerprint, which must not be taken)
            FP="$(grep -m1 "Certificate Request fingerprint" "$BOOTSTRAP" 2>/dev/null | grep -oE '([0-9A-F]{2}:){31}[0-9A-F]{2}')"
            print_warning "Waiting for the master to sign. Keep this running. On the master, run:  sudo puppetserver ca sign --certname $NODENAME"
            [ -z "$FP" ] || print_warning "(the request's fingerprint, to compare with 'sudo puppetserver ca list' on the master: $FP)"
            asked=yes
        fi
        sleep "$WAITFORCERT"
    fi
done
print_status "The certificate is signed."

print_status "Running the agent for the first time (this can take several minutes)..."
wait_for_apt
FIRSTRUN="$(mktemp)"
$PUPPETBIN agent --test > "$FIRSTRUN" 2>&1 &
pid=$! waited=0
while kill -0 "$pid" 2>/dev/null; do
    sleep 5; waited=$((waited + 5))
    [ $((waited % 60)) = "0" ] && echo "  ... still running ($((waited / 60)) min)"
done
wait "$pid"; rc=$?
cat "$FIRSTRUN" >> "$LOG"
case "$rc" in
    0|2) print_status "The first agent run finished (exit $rc: $([ "$rc" = 2 ] && echo 'it applied changes' || echo 'nothing to change'); $(sed 's/\x1b\[[0-9;]*m//g' "$FIRSTRUN" | grep -c '^Warning:') warning(s), see $LOG)." ;;
    *)   print_error "The first agent run reported failures (exit $rc). Its errors:"
         sed 's/\x1b\[[0-9;]*m//g' "$FIRSTRUN" | grep -E "^(Error|Warning: .*[Ff]ailed)" | tail -n 15 >&2
         print_warning "Fix them on the master, then run: sudo $PUPPETBIN agent --test"
         exit "$rc" ;;
esac

if [ "$DESKTOP" = "yes" ]; then
    print_status "Starting the agent service (a desktop runs its own agent)..."
    run_cmd "systemctl enable --now puppet" "Starting the agent service failed"
else
    print_status "The agent service stays stopped (a server's runs are started from the master)."
fi
print_status "Done: $NODENAME is a node of $MASTER. Reboot it, then check that 'sudo puppet agent -t' finishes cleanly."
