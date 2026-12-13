import argparse
import csv
import json
import os
import random
import signal
import threading
import time
from datetime import datetime, timezone

from node_model import ALL_EVENTS, LEGACY_EVENTS, METRICS, VirtualNode

DEFAULT_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
LOCAL_CA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "certs", "ca.crt")


def env(name, default):
    return os.environ.get(name, default)


def node_rng(seed, name):
    return random.Random(f"{seed}-{name}") if seed is not None else random.Random()


def open_ground_truth(data_dir, node, run_id):
    path = os.path.join(data_dir, "ground_truth", f"{node}-{run_id}.csv")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    f = open(path, "w", newline="")
    w = csv.writer(f)
    w.writerow(["seq", "ts", "event", "label"])
    return f, w


class MqttNode:
    def __init__(self, model: VirtualNode, args, run_id):
        import paho.mqtt.client as mqtt

        self.model = model
        self.name = model.name
        self.seq = 0
        self.qos = args.qos
        self.status_topic = f"water/{self.name}/status"
        self.inject_topic = f"sim/{self.name}/inject"
        self.pending_inject = None
        self.connected = threading.Event()
        self.gt_file, self.gt = open_ground_truth(args.data_dir, self.name, run_id)

        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=self.name)
        if args.username:
            self.client.username_pw_set(args.username, args.password)
        if args.ca:
            self.client.tls_set(ca_certs=args.ca)
        self.client.will_set(self.status_topic, "offline", qos=1, retain=True)
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_message = self.on_inject
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)
        self.client.connect_async(args.host, args.port, keepalive=args.keepalive)
        self.client.loop_start()

    def on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            print(f"{self.name}: conectare refuzata ({reason_code})")
            return
        client.publish(self.status_topic, "online", qos=1, retain=True)
        client.subscribe(self.inject_topic, qos=1)
        self.connected.set()
        print(f"{self.name}: online")

    def on_inject(self, client, userdata, msg):
        text = msg.payload.decode(errors="ignore").strip().lower()
        event, _, duration = text.partition(":")
        if event != "stop" and event not in ALL_EVENTS:
            print(f"{self.name}: comanda necunoscuta '{text}'", flush=True)
            return
        self.pending_inject = (event, int(duration) if duration.isdigit() else None)

    def on_disconnect(self, client, userdata, flags, reason_code, properties):
        self.connected.clear()
        print(f"{self.name}: deconectat ({reason_code})")

    def step(self, sim_t, anomaly_prob):
        inject, self.pending_inject = self.pending_inject, None
        if inject:
            event, duration = inject
            if event == "stop":
                self.model.stop_event()
            else:
                self.model.start_event(event, duration)
            print(f"{self.name}: injectat {event}" + (f" pentru {duration} citiri" if duration else ""), flush=True)
        self.model.maybe_start_event(anomaly_prob)
        r = self.model.read(sim_t)
        ts = int(time.time() * 1000)
        for metric in METRICS:
            payload = json.dumps({"value": r[metric], "ts": ts, "seq": self.seq}, separators=(",", ":"))
            self.client.publish(f"water/{self.name}/{metric}", payload, qos=self.qos)
        self.gt.writerow([self.seq, ts, r["event"], r["label"]])
        self.gt_file.flush()
        mark = f"  [{r['event']}]" if r["label"] else ""
        print(f"{self.name} #{self.seq}: pH={r['ph']:.2f} T={r['temperature']:.1f}C "
              f"NTU={r['turbidity']:.1f}{mark}", flush=True)
        self.seq += 1

    def close(self):
        if self.client.is_connected():
            self.client.publish(self.status_topic, "offline", qos=1, retain=True).wait_for_publish(timeout=3)
        self.client.disconnect()
        self.client.loop_stop()
        self.gt_file.close()


def run_live(args, events):
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    nodes = [MqttNode(VirtualNode.create(n, node_rng(args.seed, n), events), args, run_id) for n in args.node_ids]
    print(f"broker {args.host}:{args.port} {'tls' if args.ca else 'fara tls'}, noduri {', '.join(args.node_ids)}, interval {args.interval}s")

    stop = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, lambda *_: stop.set())

    sim_t = time.time()
    next_tick = time.monotonic()
    try:
        while not stop.is_set():
            sim_t += args.sim_step
            for node in nodes:
                node.step(sim_t, args.anomaly_prob)
            next_tick += args.interval
            stop.wait(max(0.0, next_tick - time.monotonic()))
    finally:
        for node in nodes:
            node.close()
        print("oprit")


def run_offline(args, events):
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    start_ms = int(datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
    with open(args.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["node", "seq", "ts", "ph", "temperature", "turbidity", "event", "label"])
        for name in args.node_ids:
            model = VirtualNode.create(name, node_rng(args.seed, name), events)
            sim_t = start_ms / 1000
            for seq in range(args.steps):
                sim_t += args.sim_step
                model.maybe_start_event(args.anomaly_prob)
                r = model.read(sim_t)
                ts = start_ms + int(seq * args.interval * 1000)
                w.writerow([name, seq, ts, r["ph"], r["temperature"], r["turbidity"], r["event"], r["label"]])
    print(f"scris: {args.out} ({len(args.node_ids)} noduri x {args.steps} citiri)")


def main():
    ap = argparse.ArgumentParser(description="nod virtual esp32 pentru calitatea apei")
    ap.add_argument("--node-ids", default=env("NODE_IDS", "node1,node2"))
    ap.add_argument("--host", default=env("MQTT_HOST", "localhost"))
    ap.add_argument("--port", type=int, default=int(env("MQTT_PORT", "8883")))
    ap.add_argument("--ca", default=env("MQTT_CA", LOCAL_CA if os.path.exists(LOCAL_CA) else ""))
    ap.add_argument("--username", default=env("MQTT_USERNAME", ""))
    ap.add_argument("--password", default=env("MQTT_PASSWORD", ""))
    ap.add_argument("--qos", type=int, default=1)
    ap.add_argument("--keepalive", type=int, default=15)
    ap.add_argument("--interval", type=float, default=float(env("SIM_INTERVAL", "5")))
    ap.add_argument("--sim-step", type=float, default=float(env("SIM_STEP", "60")))
    ap.add_argument("--anomaly-prob", type=float, default=float(env("SIM_ANOMALY_PROB", "0.01")))
    ap.add_argument("--events", choices=["all", "legacy"], default=env("SIM_EVENTS", "all"))
    ap.add_argument("--seed", type=int, default=int(os.environ["SIM_SEED"]) if os.environ.get("SIM_SEED") else None)
    ap.add_argument("--data-dir", default=env("DATA_DIR", DEFAULT_DATA_DIR))
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--steps", type=int, default=5000)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    args.node_ids = [n.strip() for n in args.node_ids.split(",") if n.strip()]
    events = ALL_EVENTS if args.events == "all" else LEGACY_EVENTS
    if args.offline:
        args.out = args.out or os.path.join(args.data_dir, "offline", f"raw_seed{args.seed}.csv")
        run_offline(args, events)
    else:
        run_live(args, events)


if __name__ == "__main__":
    main()
