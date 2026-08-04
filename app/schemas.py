from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


MODULES = [
    "farm_tracking", "post_harvest", "cold_chain", "export_programs",
    "shipment_tracking", "buyers", "financial_management"
]


class CompanyCreate(BaseModel):
    name: str
    country: str | None = None
    company_type: str = "exporter"


class RecordCreate(BaseModel):
    record_type: str
    external_id: str
    data: dict[str, Any] = Field(default_factory=dict)
    status: str = "draft"
    actor: str = "system"


class RecordUpdate(BaseModel):
    data: dict[str, Any] | None = None
    status: str | None = None
    actor: str = "system"


class TransitionRequest(BaseModel):
    to_status: str
    actor: str = "system"
    notes: str | None = None


class DeviceCreate(BaseModel):
    company_id: int
    device_uid: str
    name: str
    device_type: str
    module: str
    protocol: str = "mqtt"
    endpoint: str | None = None
    credentials: dict[str, Any] = Field(default_factory=dict)


class ReadingCreate(BaseModel):
    device_uid: str
    metric: str
    value: float
    unit: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    measured_at: datetime | None = None


class IntegrationCreate(BaseModel):
    company_id: int
    name: str
    integration_type: str
    direction: str = "outbound"
    module: str = "all"
    config: dict[str, Any] = Field(default_factory=dict)
