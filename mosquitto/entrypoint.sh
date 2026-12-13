#!/bin/sh
set -e
PW=/mosquitto/data/passwd
ACL=/mosquitto/data/acl
rm -f "$PW"
touch "$PW"

add_user() {
  if [ -z "$2" ]; then
    echo "lipseste parola pentru utilizatorul mqtt $1 (vezi .env)" >&2
    exit 1
  fi
  mosquitto_passwd -b "$PW" "$1" "$2"
}

add_user node1 "$MQTT_NODE1_PASSWORD"
add_user node2 "$MQTT_NODE2_PASSWORD"
add_user edge-ai "$MQTT_EDGE_PASSWORD"
add_user telegraf "$MQTT_TELEGRAF_PASSWORD"
add_user admin "$MQTT_ADMIN_PASSWORD"

cp /mosquitto/config/acl "$ACL"
chown mosquitto:mosquitto "$PW" "$ACL"
chmod 0700 "$PW" "$ACL"
exec /usr/sbin/mosquitto -c /mosquitto/config/mosquitto.conf
