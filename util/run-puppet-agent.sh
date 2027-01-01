#!/bin/bash
# Run the Puppet agent on a node from the master, over SSH (page: Launching agent runs from the puppet master using SSH).
#
#   run-puppet-agent.sh --user USER [--domain DOMAIN] [--port PORT] NODE
#
#   NODE      the node's certname (the name it was registered with). A name without a dot is reached as NODE.DOMAIN; a
#             name with a dot is reached as it is. It must have a certificate signed by this master's CA.
#   --user    the account that logs in to the node with its SSH key from this master and runs the agent with sudo,
#             without a password (the page sets it up)
#   --domain  the operations domain (needed for a NODE without a dot)
#   --port    the nodes' SSH port (default 22)
#
# Run it on the master as root. The node's host key is accepted on the first connection and checked afterwards
# (StrictHostKeyChecking accept-new, in USER's known_hosts). The agent's exit code is shown: 0 no changes, 2 changes
# applied (both a success: this script then exits 0), 4 or 6 failures (this script exits with that code).

CA_SIGNED=${CA_SIGNED:-/etc/puppetlabs/puppetserver/ca/signed}  # the CA's signed certificates (the tests point it elsewhere)
REMOTE_PUPPET=/opt/puppetlabs/bin/puppet

print_usage () { echo "Usage: $0 --user USER [--domain DOMAIN] [--port PORT] NODE"; }
print_error () { echo -e "\033[1;31m$1\033[0m" >&2; }
need_value () { [ -n "$2" ] || { print_error "$1 needs a value."; print_usage >&2; exit 1; }; }

REMOTE_USER="" DOMAIN="" PORT=22 NODE=""
while [ $# -gt 0 ]; do
    case $1 in
        --user )    need_value "$1" "$2"; REMOTE_USER=$2; shift ;;
        --domain )  need_value "$1" "$2"; DOMAIN=$2; shift ;;
        --port )    need_value "$1" "$2"; PORT=$2; shift ;;
        -h | --help ) print_usage; exit 0 ;;
        -* )        print_error "Unknown option: $1"; print_usage >&2; exit 1 ;;
        * )         [ -z "$NODE" ] || { print_error "One node at a time (given: '$NODE' and '$1')."; exit 1; }
                    NODE=$1 ;;
    esac
    shift
done

[ -n "$NODE" ] || { print_usage >&2; exit 1; }
[ -n "$REMOTE_USER" ] || { print_error "--user is required: the account that runs the agent on the nodes."; exit 1; }
[[ "$REMOTE_USER" =~ ^[a-z_][a-z0-9_-]*$ ]] || { print_error "--user takes a user name, not '$REMOTE_USER'."; exit 1; }
[[ "$NODE" =~ ^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$ ]] || { print_error "'$NODE' is not a node name."; exit 1; }
[[ "$PORT" =~ ^[0-9]{1,5}$ ]] && [ "$PORT" -ge 1 ] && [ "$PORT" -le 65535 ] || { print_error "--port takes a port number, not '$PORT'."; exit 1; }
if [[ "$NODE" == *.* ]]; then
    HOST=$NODE
else
    [ -n "$DOMAIN" ] || { print_error "'$NODE' has no domain: give --domain (the node is reached as $NODE.DOMAIN)."; exit 1; }
    [[ "$DOMAIN" =~ ^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$ ]] || { print_error "--domain takes a domain name, not '$DOMAIN'."; exit 1; }
    HOST=$NODE.$DOMAIN
fi

[ "$(id -u)" = "0" ] || { print_error "Run this as root (sudo bash $0 ...)."; exit 1; }
[ -d "$CA_SIGNED" ] || { print_error "$CA_SIGNED is missing: run this on the Puppet master."; exit 1; }
if [ ! -f "$CA_SIGNED/$NODE.pem" ]; then
    print_error "No signed certificate for '$NODE' on this master ($CA_SIGNED/$NODE.pem). The signed nodes: $(find "$CA_SIGNED" -maxdepth 1 -name '*.pem' -printf '%f\n' | sed 's/\.pem$//' | sort | tr '\n' ' ')"
    exit 1
fi
id "$REMOTE_USER" >/dev/null 2>&1 || { print_error "There is no user '$REMOTE_USER' on this master: see the page's setup."; exit 1; }

echo "Running the agent on $NODE ($HOST) as $REMOTE_USER..."
sudo -u "$REMOTE_USER" ssh -p "$PORT" -o BatchMode=yes -o StrictHostKeyChecking=accept-new "$HOST" \
    "sudo -n $REMOTE_PUPPET agent -t" </dev/null
rc=$?
case $rc in
    0) echo "$NODE: the agent run finished, no changes (exit 0)." ;;
    2) echo "$NODE: the agent run finished, changes applied (exit 2)."; rc=0 ;;
    4|6) print_error "$NODE: the agent run reported failures (exit $rc): see its Error: lines above." ;;
    255) print_error "$NODE: SSH to $REMOTE_USER@$HOST failed (exit 255): see the message above." ;;
    *) print_error "$NODE: the remote command failed (exit $rc): see the message above." ;;
esac
exit "$rc"
