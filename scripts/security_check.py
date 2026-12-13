import os
import socket
import ssl
import sys
import time
import uuid

import paho.mqtt.client as mqtt

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
HOST = os.environ.get("MQTT_HOST", "localhost")
PORT = int(os.environ.get("MQTT_PORT", "8883"))
CA = os.path.join(ROOT, "certs", "ca.crt")


def load_env():
    env = {}
    with open(os.path.join(ROOT, ".env"), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k] = v
    return env


ENV = load_env()
PASSWORDS = {
    "node1": ENV.get("MQTT_NODE1_PASSWORD"),
    "node2": ENV.get("MQTT_NODE2_PASSWORD"),
    "edge-ai": ENV.get("MQTT_EDGE_PASSWORD"),
    "telegraf": ENV.get("MQTT_TELEGRAF_PASSWORD"),
    "admin": ENV.get("MQTT_ADMIN_PASSWORD"),
}


def connect(user=None, password=None, tls=True, ca=CA, timeout=5):
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"sec-{uuid.uuid4().hex[:8]}")
    result = {"rc": None, "messages": []}
    c.on_connect = lambda cl, u, f, rc, p: result.__setitem__("rc", rc)
    c.on_message = lambda cl, u, m: result["messages"].append((m.topic, m.payload.decode(errors="ignore")))
    if user:
        c.username_pw_set(user, password)
    if tls:
        if ca:
            c.tls_set(ca_certs=ca)
        else:
            c.tls_set()
    try:
        c.connect(HOST, PORT, keepalive=10)
    except (ssl.SSLError, OSError) as exc:
        return None, f"{type(exc).__name__}: {exc}"
    c.loop_start()
    end = time.time() + timeout
    while result["rc"] is None and time.time() < end:
        time.sleep(0.05)
    if result["rc"] is None:
        c.loop_stop()
        return None, "fara raspuns de la broker"
    if result["rc"].is_failure:
        c.loop_stop()
        return None, str(result["rc"])
    c.result = result
    return c, "ok"


def close(c):
    if c:
        c.disconnect()
        c.loop_stop()


def delivered(publisher_user, topic, listener_user="admin", listener_topic=None):
    listener, _ = connect(listener_user, PASSWORDS[listener_user])
    listener.subscribe(listener_topic or topic, qos=1)
    time.sleep(0.5)
    pub, _ = connect(publisher_user, PASSWORDS[publisher_user])
    marker = f"sec-{uuid.uuid4().hex[:6]}"
    pub.publish(topic, marker, qos=1)
    time.sleep(1.5)
    got = any(payload == marker for _, payload in listener.result["messages"])
    close(pub)
    close(listener)
    return got


checks = []


def check(name, ok, detail=""):
    checks.append(ok)
    print(f"[{'OK  ' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""))


def main():
    print(f"broker {HOST}:{PORT}, ca {os.path.relpath(CA, ROOT)}\n")

    s = socket.socket()
    s.settimeout(2)
    plain_closed = s.connect_ex((HOST, 1883)) != 0
    s.close()
    check("portul 1883 (mqtt necriptat) este inchis", plain_closed)

    c, why = connect("node1", PASSWORDS["node1"], tls=False)
    check("mqtt fara tls pe 8883 este refuzat", c is None, why)
    close(c)

    c, why = connect("node1", PASSWORDS["node1"], ca=None)
    check("certificatul nu e acceptat fara ca-ul proiectului", c is None, why[:80])
    close(c)

    c, why = connect()
    check("conectarea anonima este refuzata", c is None, why)
    close(c)

    c, why = connect("node1", "parola-gresita")
    check("parola gresita este refuzata", c is None, why)
    close(c)

    for user in PASSWORDS:
        c, why = connect(user, PASSWORDS[user])
        check(f"utilizatorul {user} se conecteaza cu tls si parola", c is not None, why)
        close(c)

    check("node1 poate publica pe water/node1/ph", delivered("node1", "water/node1/ph"))
    check("node1 NU poate publica pe water/node2/ph (impersonare)", not delivered("node1", "water/node2/ph"))
    check("node1 NU poate publica alarme false pe water/node1/anomaly", not delivered("node1", "water/node1/anomaly"))
    check("node1 NU poate trimite comenzi demo altui nod (sim/node2/inject)", not delivered("node1", "sim/node2/inject"))
    check("edge-ai NU poate falsifica citiri (water/node1/ph)", not delivered("edge-ai", "water/node1/ph"))
    check("edge-ai poate publica pe water/node1/anomaly", delivered("edge-ai", "water/node1/anomaly"))
    check("telegraf NU poate publica nimic (water/node1/ph)", not delivered("telegraf", "water/node1/ph"))
    check("node2 NU poate citi datele lui node1",
          not delivered("admin", "water/node1/ph", listener_user="node2", listener_topic="water/#"))
    check("node1 primeste comenzi demo doar pe sim/node1/inject",
          delivered("admin", "sim/node1/inject", listener_user="node1"))

    print(f"\n{sum(checks)}/{len(checks)} verificari trecute")
    sys.exit(0 if all(checks) else 1)


if __name__ == "__main__":
    main()
