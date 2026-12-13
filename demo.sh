#!/usr/bin/env sh
set -e
ACTION="$1"
NODE="${2:-node1}"
DURATION="$3"

usage() {
  cat <<'TXT'
Utilizare: ./demo.sh <comanda> [nod] [durata in citiri]

Evenimente: acid, base, mud, hot, slow_ph_drift, spike, stuck, stop
  ./demo.sh acid node1        pH scade brusc
  ./demo.sh mud node2         apa tulbure
  ./demo.sh acid node1 10     eveniment de 10 citiri (50 s)
Statii si sistem: offline <nod>, online <nod>, start, stop-all
TXT
}

case "$ACTION" in
  offline) docker kill "wq-$NODE" >/dev/null && echo "$NODE a cazut." ;;
  online) docker start "wq-$NODE" >/dev/null && echo "$NODE a pornit din nou." ;;
  start) docker compose up -d && echo "Sistem pornit. Grafana: http://localhost:3000" ;;
  stop-all) docker compose down ;;
  acid|base|mud|hot|slow_ph_drift|stuck|spike|stop)
    PAYLOAD="$ACTION"
    [ -n "$DURATION" ] && PAYLOAD="$ACTION:$DURATION"
    docker exec wq-mosquitto mosquitto_pub -q 1 -t "sim/$NODE/inject" -m "$PAYLOAD"
    echo "Trimis $PAYLOAD catre $NODE." ;;
  *) usage ;;
esac
