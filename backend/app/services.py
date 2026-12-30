from sqlalchemy import select
from sqlalchemy.orm import Session
from datetime import date
from .models import Record, Activity
from .domain import validate_entity, validate_transition, validate_priority, STATUSES

def audit(db: Session, action: str, details: str, record_id=None, actor="Demo Operator"):
    db.add(Activity(record_id=record_id, action=action, details=details, actor=actor))

def create_record(db: Session, payload):
    validate_entity(payload.entity_type)
    if payload.status not in STATUSES:
        raise ValueError(f"Unknown status: {payload.status}")
    validate_priority(payload.priority)
    if db.scalar(select(Record).where(Record.code.ilike(payload.code))):
        raise ValueError("Reference code already exists")
    values = payload.model_dump()
    actor = values.pop("actor", "Demo Operator").strip()
    row = Record(**values)
    db.add(row)
    db.flush()
    audit(db, "created", f"Created {row.code}: {row.name}", row.id, actor)
    db.commit()
    db.refresh(row)
    return row

def update_record(db: Session, row, payload):
    changes = payload.model_dump(exclude_unset=True)
    expected_version = changes.pop("expected_version", None)
    actor = changes.pop("actor", "Demo Operator").strip()
    if expected_version is not None and row.version != expected_version:
        raise ValueError(f"Record version conflict: expected {expected_version}, current version is {row.version}")
    changes = {key: value for key, value in changes.items()
               if value is not None and getattr(row, key) != value}
    if not changes:
        return row
    requested_status = changes.get("status")
    requested_priority = changes.get("priority")
    if requested_priority is not None:
        validate_priority(requested_priority)
    if requested_status is not None:
        validate_transition(row.status, requested_status)
    for key, value in changes.items():
        setattr(row, key, value)
    row.version += 1
    details = "Updated " + row.code + ": " + ", ".join(changes)
    audit(db, "updated", details, row.id, actor)
    db.commit()
    db.refresh(row)
    return row

def transition(db: Session, row, target, actor, note):
    validate_transition(row.status, target)
    before = row.status
    row.status = target
    row.version += 1
    audit(db, "status_changed", f"{before} -> {target}. {note}".strip(), row.id, actor)
    db.commit()
    db.refresh(row)
    return row

def overdue(row):
    if not row.due_date or row.status in ("Approved","Completed","Rejected"):
        return False
    try:
        return date.fromisoformat(row.due_date) < date.today()
    except ValueError:
        return False
