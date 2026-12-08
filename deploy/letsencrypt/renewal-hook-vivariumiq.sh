#!/bin/bash
# certbot deploy hook for the Mosquitto TLS listener.
#
# Install as /etc/letsencrypt/renewal-hooks/deploy/vivariumiq-mosquitto.sh and
# chmod +x. certbot runs it after every successful renewal, so the broker is
# never left serving a certificate that expired ~90 days ago. Without this the
# nodes fail hostname/certificate verification and stop connecting.
set -euo pipefail

DOMAIN="vivariumiq.pjmisev.com"
DEST="/etc/mosquitto/certs"

install -d -o mosquitto -g mosquitto -m 755 "$DEST"
install -o mosquitto -g mosquitto -m 644 "/etc/letsencrypt/live/${DOMAIN}/fullchain.pem" "$DEST/fullchain.pem"
install -o mosquitto -g mosquitto -m 600 "/etc/letsencrypt/live/${DOMAIN}/privkey.pem" "$DEST/privkey.pem"

systemctl restart mosquitto
