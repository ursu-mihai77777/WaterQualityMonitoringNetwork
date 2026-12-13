import json
import os
import threading
import time

import paho.mqtt.client as mqtt

from baseline import METRICS
from detector import EdgeDetector

MQTT_HOST = os.environ.get("MQTT_HOST", "localhost")
MQTT_PORT = int(os.environ.get("MQTT_PORT", "8883"))
MQTT_CA = os.environ.get("MQTT_CA", "")
MQTT_USERNAME = os.environ.get("MQTT_USERNAME", "")
MQTT_PASSWORD = os.environ.get("MQTT_PASSWORD", "")
MODEL_DIR = os.environ.get("MODEL_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "model"))
USE_AE = os.environ.get("EDGE_USE_AE", "1") == "1"
AE_BACKEND = os.environ.get("EDGE_AE_BACKEND") or None
GROUP_TIMEOUT = float(os.environ.get("EDGE_GROUP_TIMEOUT", "15"))
REBOOT_GAP = int(os.environ.get("EDGE_REBOOT_GAP", "10"))
STATS_EVERY = float(os.environ.get("EDGE_STATS_EVERY", "60"))
STATUS_TOPIC = "edge/status"


class EdgeService:
    def __init__(self):
        self.detector = EdgeDetector(MODEL_DIR, use_ae=USE_AE, ae_backend=AE_BACKEND)
        self.pending: dict[str, dict[int, dict]] = {}
        self.last_seq: dict[str, int] = {}
        self.lock = threading.Lock()
        self.stats = {"readings": 0, "anomalies": 0, "dropped_incomplete": 0, "dropped_stale": 0, "resets": 0}

        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="edge-ai", clean_session=False)
        if MQTT_USERNAME:
            self.client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)
        if MQTT_CA:
            self.client.tls_set(ca_certs=MQTT_CA)
        self.client.will_set(STATUS_TOPIC, "offline", qos=1, retain=True)
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)

    def on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            print(f"conectare refuzata: {reason_code}", flush=True)
            return
        client.subscribe([(f"water/+/{m}", 1) for m in METRICS])
        client.publish(STATUS_TOPIC, "online", qos=1, retain=True)
        print(f"edge-ai conectat la {MQTT_HOST}:{MQTT_PORT} ({'tls' if MQTT_CA else 'fara tls'}), "
              f"autoencoder: {self.detector.ae_backend}", flush=True)

    def on_message(self, client, userdata, msg):
        try:
            _, node, metric = msg.topic.split("/")
            data = json.loads(msg.payload)
            seq, ts, value = int(data["seq"]), int(data["ts"]), float(data["value"])
        except (ValueError, KeyError, TypeError) as exc:
            print(f"mesaj invalid pe {msg.topic}: {exc}", flush=True)
            return
        with self.lock:
            group = self.add(node, metric, seq, ts, value)
            if group is not None:
                self.handle(node, seq, group)

    def add(self, node, metric, seq, ts, value):
        last = self.last_seq.get(node, -1)
        if seq <= last:
            if last - seq > REBOOT_GAP:
                self.detector.reset(node)
                self.pending.pop(node, None)
                self.last_seq[node] = -1
                self.stats["resets"] += 1
                print(f"{node}: seq a revenit de la {last} la {seq}, stare resetata", flush=True)
            else:
                self.stats["dropped_stale"] += 1
                return None
        groups = self.pending.setdefault(node, {})
        g = groups.setdefault(seq, {"ts": ts, "values": {}, "arrived": time.monotonic()})
        g["values"][metric] = value
        if len(g["values"]) < len(METRICS):
            return None
        return groups.pop(seq)

    def handle(self, node, seq, group):
        received_ms = int(time.time() * 1000)
        result = self.detector.process(node, seq, group["ts"], group["values"])
        self.last_seq[node] = seq
        for older in [s for s in self.pending.get(node, {}) if s < seq]:
            self.pending[node].pop(older)
            self.stats["dropped_incomplete"] += 1
        self.stats["readings"] += 1

        now_ms = int(time.time() * 1000)
        result["edge_ts"] = now_ms
        result["latency_ms"] = now_ms - group["ts"]
        result["transport_ms"] = received_ms - group["ts"]
        self.client.publish(f"water/{node}/score", json.dumps(result, separators=(",", ":")), qos=0)

        if result["anomaly"]:
            self.stats["anomalies"] += 1
            alarm = {k: result[k] for k in ("seq", "ts", "edge_ts", "latency_ms", "anomaly", "methods", "metrics")}
            if "ae_score" in result:
                alarm["ae_score"] = result["ae_score"]
            self.client.publish(f"water/{node}/anomaly", json.dumps(alarm, separators=(",", ":")), qos=1)
            print(f"{node} #{seq}: ANOMALIE metode={result['methods']} marimi={result['metrics']} "
                  f"ae={result.get('ae_score', '-')}", flush=True)

    def sweep(self):
        now = time.monotonic()
        with self.lock:
            for node, groups in self.pending.items():
                for seq in [s for s, g in groups.items() if now - g["arrived"] > GROUP_TIMEOUT]:
                    groups.pop(seq)
                    self.stats["dropped_incomplete"] += 1

    def run(self):
        self.client.connect_async(MQTT_HOST, MQTT_PORT, keepalive=15)
        self.client.loop_start()
        stop = threading.Event()
        try:
            import signal
            signal.signal(signal.SIGINT, lambda *_: stop.set())
            signal.signal(signal.SIGTERM, lambda *_: stop.set())
        except (AttributeError, ValueError):
            pass
        last_stats = time.monotonic()
        while not stop.wait(1.0):
            self.sweep()
            if time.monotonic() - last_stats >= STATS_EVERY:
                last_stats = time.monotonic()
                print(f"statistici: {self.stats}", flush=True)
        if self.client.is_connected():
            self.client.publish(STATUS_TOPIC, "offline", qos=1, retain=True).wait_for_publish(timeout=3)
        self.client.disconnect()
        self.client.loop_stop()


if __name__ == "__main__":
    EdgeService().run()
