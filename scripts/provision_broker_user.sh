#!/bin/bash
# Provision a broker user for the authenticated MQTT listener.
#
# The production broker sets `allow_anonymous false` and checks a password file
# plus the ACL in mosquitto/acl. Create the backend listener user once, and one
# user per enclosure whose username is the node id:
#
#   sudo ./scripts/provision_broker_user.sh vivariumiq-api <api-password>
#   sudo ./scripts/provision_broker_user.sh 1 <node-password>
#
# The ACL gives vivariumiq-api read access to vivariumiq/# and each node write
# access to its own vivariumiq/<node_id>/# namespace.
set -euo pipefail

PASSWD_FILE="${MOSQUITTO_PASSWD:-/etc/mosquitto/passwd}"

if [ "$#" -ne 2 ]; then
    echo "usage: $0 <username> <password>" >&2
    echo "  username is 'vivariumiq-api' for the backend listener or the node id for an enclosure" >&2
    exit 1
fi

USERNAME="$1"
PASSWORD="$2"

touch "$PASSWD_FILE"
# mosquitto runs as the "mosquitto" user, so the file must stay group readable
# by it while being root-owned and not world readable
chown root:mosquitto "$PASSWD_FILE"
chmod 0640 "$PASSWD_FILE"
mosquitto_passwd -b "$PASSWD_FILE" "$USERNAME" "$PASSWORD"
# mosquitto_passwd can reset the mode; re-apply
chown root:mosquitto "$PASSWD_FILE"
chmod 0640 "$PASSWD_FILE"
systemctl restart mosquitto

echo "provisioned broker user '${USERNAME}' and restarted mosquitto"
