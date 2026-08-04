import csv
import hashlib
import io
import json
from datetime import datetime, timedelta
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException, Request, Query
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlalchemy.orm import Session

from .config import settings
from .database import Base, engine, get_db, SessionLocal
from .models import Company, ModuleRecord, WorkflowEvent, IoTDevice, IoTReading, IntegrationEndpoint
from .schemas import CompanyCreate, RecordCreate, RecordUpdate, TransitionRequest, DeviceCreate, ReadingCreate, IntegrationCreate, MODULES
from .workflows import WORKFLOWS, validate_transition
from .iot import start_mqtt_listener

BASE_DIR = Path(__file__).resolve().parent
app = FastAPI(title=settings.app_name, version="1.0.0")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")


@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if not db.query(Company).first():
            db.add(Company(name="Grow Up Demo Exporter", country="Egypt", company_type="exporter"))
            db.commit()
    start_mqtt_listener()


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    companies = db.query(Company).order_by(Company.name).all()
    return templates.TemplateResponse("dashboard.html", {"request": request, "modules": MODULES, "companies": companies})


@app.get("/api/health")
def health():
    return {"status": "ok", "app": settings.app_name, "time": datetime.utcnow().isoformat()}


@app.post("/api/companies")
def create_company(body: CompanyCreate, db: Session = Depends(get_db)):
    company = Company(**body.model_dump())
    db.add(company); db.commit(); db.refresh(company)
    return company


@app.get("/api/companies")
def list_companies(db: Session = Depends(get_db)):
    return db.query(Company).order_by(Company.name).all()


@app.post("/api/companies/{company_id}/modules/{module}/records")
def create_record(company_id: int, module: str, body: RecordCreate, db: Session = Depends(get_db)):
    if module not in MODULES:
        raise HTTPException(404, "Unknown module")
    if not db.get(Company, company_id):
        raise HTTPException(404, "Company not found")
    record = ModuleRecord(company_id=company_id, module=module, **body.model_dump(exclude={"actor"}), created_by=body.actor, updated_by=body.actor)
    db.add(record); db.commit(); db.refresh(record)
    event_hash = hashlib.sha256(f"{record.id}|None|{record.status}|{body.actor}|{datetime.utcnow().isoformat()}".encode()).hexdigest()
    db.add(WorkflowEvent(record_id=record.id, from_status=None, to_status=record.status, actor=body.actor, event_hash=event_hash))
    db.commit()
    return record


@app.get("/api/companies/{company_id}/modules/{module}/records")
def list_records(company_id: int, module: str, status: str | None = None, q: str | None = None, limit: int = Query(100, le=500), db: Session = Depends(get_db)):
    query = db.query(ModuleRecord).filter(ModuleRecord.company_id == company_id, ModuleRecord.module == module)
    if status:
        query = query.filter(ModuleRecord.status == status)
    if q:
        query = query.filter((ModuleRecord.external_id.contains(q)) | (ModuleRecord.record_type.contains(q)))
    return query.order_by(ModuleRecord.updated_at.desc()).limit(limit).all()


@app.get("/api/records/{record_id}")
def get_record(record_id: int, db: Session = Depends(get_db)):
    record = db.get(ModuleRecord, record_id)
    if not record: raise HTTPException(404, "Record not found")
    history = db.query(WorkflowEvent).filter(WorkflowEvent.record_id == record_id).order_by(WorkflowEvent.created_at).all()
    return {"record": record, "history": history}


@app.put("/api/records/{record_id}")
def update_record(record_id: int, body: RecordUpdate, db: Session = Depends(get_db)):
    record = db.get(ModuleRecord, record_id)
    if not record: raise HTTPException(404, "Record not found")
    if body.data is not None: record.data = body.data
    if body.status is not None: record.status = body.status
    record.updated_by = body.actor
    record.updated_at = datetime.utcnow()
    db.commit(); db.refresh(record)
    return record


@app.post("/api/records/{record_id}/transition")
def transition_record(record_id: int, body: TransitionRequest, db: Session = Depends(get_db)):
    record = db.get(ModuleRecord, record_id)
    if not record: raise HTTPException(404, "Record not found")
    if not validate_transition(record.module, record.status, body.to_status):
        raise HTTPException(400, f"Invalid transition for {record.module}")
    old = record.status
    record.status = body.to_status
    record.updated_by = body.actor
    record.updated_at = datetime.utcnow()
    event_hash = hashlib.sha256(f"{record.id}|{old}|{body.to_status}|{body.actor}|{datetime.utcnow().isoformat()}".encode()).hexdigest()
    db.add(WorkflowEvent(record_id=record.id, from_status=old, to_status=body.to_status, actor=body.actor, notes=body.notes, event_hash=event_hash))
    db.commit(); db.refresh(record)
    return record


@app.get("/api/workflows")
def workflows():
    return WORKFLOWS


@app.post("/api/iot/devices")
def create_device(body: DeviceCreate, db: Session = Depends(get_db)):
    device = IoTDevice(**body.model_dump())
    db.add(device); db.commit(); db.refresh(device)
    return device


@app.get("/api/iot/devices")
def list_devices(company_id: int | None = None, module: str | None = None, db: Session = Depends(get_db)):
    q = db.query(IoTDevice)
    if company_id: q = q.filter(IoTDevice.company_id == company_id)
    if module: q = q.filter(IoTDevice.module == module)
    return q.order_by(IoTDevice.created_at.desc()).all()


@app.post("/api/iot/readings")
def ingest_reading(body: ReadingCreate, db: Session = Depends(get_db)):
    device = db.query(IoTDevice).filter(IoTDevice.device_uid == body.device_uid).first()
    if not device: raise HTTPException(404, "Device not found")
    reading = IoTReading(device_id=device.id, metric=body.metric, value=body.value, unit=body.unit, latitude=body.latitude, longitude=body.longitude, payload=body.payload, measured_at=body.measured_at or datetime.utcnow())
    device.last_seen_at = datetime.utcnow()
    db.add(reading); db.commit(); db.refresh(reading)
    return reading


@app.get("/api/iot/readings")
def list_readings(device_uid: str | None = None, metric: str | None = None, hours: int = 24, limit: int = Query(1000, le=5000), db: Session = Depends(get_db)):
    q = db.query(IoTReading).join(IoTDevice)
    if device_uid: q = q.filter(IoTDevice.device_uid == device_uid)
    if metric: q = q.filter(IoTReading.metric == metric)
    q = q.filter(IoTReading.measured_at >= datetime.utcnow() - timedelta(hours=hours))
    return q.order_by(IoTReading.measured_at.desc()).limit(limit).all()


@app.post("/api/integrations")
def create_integration(body: IntegrationCreate, db: Session = Depends(get_db)):
    item = IntegrationEndpoint(**body.model_dump())
    db.add(item); db.commit(); db.refresh(item)
    return item


@app.get("/api/integrations")
def list_integrations(company_id: int | None = None, db: Session = Depends(get_db)):
    q = db.query(IntegrationEndpoint)
    if company_id: q = q.filter(IntegrationEndpoint.company_id == company_id)
    return q.order_by(IntegrationEndpoint.created_at.desc()).all()


@app.get("/api/dashboard/{company_id}")
def company_dashboard(company_id: int, db: Session = Depends(get_db)):
    module_counts = dict(db.query(ModuleRecord.module, func.count(ModuleRecord.id)).filter(ModuleRecord.company_id == company_id).group_by(ModuleRecord.module).all())
    status_counts = dict(db.query(ModuleRecord.status, func.count(ModuleRecord.id)).filter(ModuleRecord.company_id == company_id).group_by(ModuleRecord.status).all())
    device_count = db.query(func.count(IoTDevice.id)).filter(IoTDevice.company_id == company_id).scalar() or 0
    latest_readings = db.query(IoTReading, IoTDevice).join(IoTDevice).filter(IoTDevice.company_id == company_id).order_by(IoTReading.measured_at.desc()).limit(10).all()
    return {
        "module_counts": {m: module_counts.get(m, 0) for m in MODULES},
        "status_counts": status_counts,
        "device_count": device_count,
        "latest_readings": [{"device_uid": d.device_uid, "metric": r.metric, "value": r.value, "unit": r.unit, "measured_at": r.measured_at} for r, d in latest_readings],
    }


@app.get("/api/reports/{company_id}/{module}.csv")
def export_module_csv(company_id: int, module: str, db: Session = Depends(get_db)):
    rows = db.query(ModuleRecord).filter(ModuleRecord.company_id == company_id, ModuleRecord.module == module).order_by(ModuleRecord.updated_at.desc()).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "record_type", "external_id", "status", "data", "created_at", "updated_at"])
    for r in rows:
        writer.writerow([r.id, r.record_type, r.external_id, r.status, json.dumps(r.data, ensure_ascii=False), r.created_at, r.updated_at])
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename={module}-report.csv"})
