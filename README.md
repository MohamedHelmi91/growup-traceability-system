# Grow Up Traceability & Export Platform

A runnable multi-company MVP for agricultural traceability from farm to European buyer.

## Included modules

1. Farm Tracking
2. Post-Harvest
3. Cold Chain
4. Export Programs
5. Shipment Tracking
6. Buyers
7. Financial Management

Every module supports:
- input/create
- edit/update
- retrieve/search
- workflow transitions
- audit hashes
- CSV reports
- tenant/company dashboard

## Integration channels

- REST API
- MQTT telemetry
- Webhook configuration
- ERP/API configuration
- SFTP configuration
- IoT protocols recorded per device: MQTT, REST, LoRaWAN, Modbus, OPC-UA

## Run quickly with SQLite

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open: http://localhost:8000

API docs: http://localhost:8000/docs

## Run with Docker, PostgreSQL and MQTT

```bash
docker compose up --build
```

Open: http://localhost:8000

## MQTT message format

Topic example:

```text
growup/1/TEMP-001/telemetry
```

Payload:

```json
{
  "device_uid": "TEMP-001",
  "metric": "temperature",
  "value": 3.8,
  "unit": "C",
  "latitude": 30.0444,
  "longitude": 31.2357,
  "measured_at": "2026-08-04T12:00:00"
}
```

## REST IoT ingestion example

```bash
curl -X POST http://localhost:8000/api/iot/readings \
  -H "Content-Type: application/json" \
  -d '{"device_uid":"TEMP-001","metric":"temperature","value":4.1,"unit":"C"}'
```

## Architecture note

This repository is an MVP foundation, not a production-complete ERP. Before production deployment, add:
- authentication and SSO
- fine-grained permissions
- encrypted secrets management
- background jobs and retry queues
- real blockchain network integration
- GS1/EPCIS event model
- PDF/Excel document generation
- automated tests and CI/CD
- device certificate management
- regulatory validation for target EU markets
