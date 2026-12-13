#!/usr/bin/env sh
set -e
ACTION="$1"
NODE="${2:-node1}"
DURATION="$3"
MQ='--cafile /mosquitto/certs/ca.crt -h localhost -p 8883 -u admin -P $MQTT_ADMIN_PASSWORD'

usage() {
  cat <<'TXT'
Utilizare: ./demo.sh <comanda> [nod] [durata in citiri]

Evenimente: acid, base, mud, hot, slow_ph_drift, spike, stuck, stop
  ./demo.sh acid node1        pH scade brusc
  ./demo.sh mud node2         apa tulbure
  ./demo.sh acid node1 10     eveniment de 10 citiri (50 s)
Statii si sistem: offline <nod>, online <nod>, status, watch, start, stop-all
TXT
}

case "$ACTION" in
  offline) docker kill "wq-$NODE" >/dev/null && echo "$NODE a cazut." ;;
  online) docker start "wq-$NODE" >/dev/null && echo "$NODE a pornit din nou." ;;
  start) docker compose up -d && echo "Sistem pornit. Grafana: http://localhost:3000" ;;
  stop-all) docker compose down ;;
  watch) docker exec -it wq-mosquitto sh -c "mosquitto_sub $MQ -v -t 'water/#' -t 'edge/status'" ;;
  status) docker exec wq-mosquitto sh -c "mosquitto_sub $MQ -v -W 2 -t 'water/+/status' -t 'edge/status' 2>/dev/null" || true ;;
  acid|base|mud|hot|slow_ph_drift|stuck|spike|stop)
    PAYLOAD="$ACTION"
    [ -n "$DURATION" ] && PAYLOAD="$ACTION:$DURATION"
    docker exec wq-mosquitto sh -c "mosquitto_pub $MQ -q 1 -t sim/$NODE/inject -m $PAYLOAD"
    echo "Trimis $PAYLOAD catre $NODE." ;;
  *) usage ;;
esac
