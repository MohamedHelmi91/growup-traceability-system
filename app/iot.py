import json
import threading
from datetime import datetime
import paho.mqtt.client as mqtt
from .config import settings
from .database import SessionLocal
from .models import IoTDevice, IoTReading


def ingest_payload(payload: dict):
    device_uid = payload.get("device_uid")
    metric = payload.get("metric")
    value = payload.get("value")
    if not device_uid or not metric or value is None:
        return
    with SessionLocal() as db:
        device = db.query(IoTDevice).filter(IoTDevice.device_uid == device_uid).first()
        if not device:
            return
        reading = IoTReading(
            device_id=device.id,
            metric=metric,
            value=float(value),
            unit=payload.get("unit"),
            latitude=payload.get("latitude"),
            longitude=payload.get("longitude"),
            payload=payload,
            measured_at=datetime.fromisoformat(payload["measured_at"]) if payload.get("measured_at") else datetime.utcnow(),
        )
        device.last_seen_at = datetime.utcnow()
        db.add(reading)
        db.commit()


def _run_mqtt():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

    def on_connect(client, userdata, flags, reason_code, properties):
        client.subscribe(settings.mqtt_topic)

    def on_message(client, userdata, msg):
        try:
            ingest_payload(json.loads(msg.payload.decode("utf-8")))
        except Exception:
            pass

    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(settings.mqtt_broker, settings.mqtt_port, 60)
    client.loop_forever()


def start_mqtt_listener():
    if settings.mqtt_enabled:
        threading.Thread(target=_run_mqtt, daemon=True).start()
