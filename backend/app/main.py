import csv, io
from datetime import date, datetime, time
from fastapi import FastAPI, Depends, HTTPException, Query, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy import select, or_, desc
from sqlalchemy.orm import Session
from .database import Base, engine, get_db
from .models import Record, Activity, Comment, SavedFilter, Notification
from .schemas import RecordCreate, RecordUpdate, Transition, CommentCreate, SavedFilterCreate, BulkStatus, BulkOwner, BulkComment, BulkDueDate, BulkPriority, RecordDuplicate
from .domain import ENTITY_TYPES, STATUSES, RULES, TRANSITIONS
from .services import create_record, update_record, transition, overdue
from .seed import seed

MAX_CSV_IMPORT_ROWS = 5000

app = FastAPI(title="FleetNest API", version="1.0.0", description="Fleet, dispatch, driver, maintenance and operating-cost management.")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://192.168.6.80:5173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)
@app.on_event("startup")
def startup():
    Base.metadata.create_all(engine)
    seed()

def serial(row):
    return {"id":row.id,"entity_type":row.entity_type,"code":row.code,"name":row.name,"category":row.category,"owner":row.owner,"status":row.status,"priority":row.priority,"description":row.description,"due_date":row.due_date,"archived":row.archived,"version":row.version,"created_at":row.created_at.isoformat(),"updated_at":row.updated_at.isoformat()}

@app.get("/api/health")
def health():
    return {"status":"ok","service":"fleetnest","version":"1.0.0"}

@app.get("/api/health/ready")
def readiness(db: Session = Depends(get_db)):
    """Check that the API process can execute a database query."""
    from sqlalchemy.exc import SQLAlchemyError
    try:
        db.execute(select(1))
    except SQLAlchemyError:
        raise HTTPException(503, "Database is not ready")
    return {"status": "ready", "service": "fleetnest", "database": "available"}


@app.get("/api/meta")
def meta():
    return {"name":"FleetNest","entities":ENTITY_TYPES,"rules":RULES}

@app.get("/api/dashboard")
def dashboard(db: Session = Depends(get_db)):
    rows = db.scalars(select(Record).where(Record.archived == False)).all()
    statuses, types = {}, {}
    for row in rows:
        statuses[row.status] = statuses.get(row.status,0)+1
        types[row.entity_type] = types.get(row.entity_type,0)+1
    late = [r for r in rows if overdue(r)]
    return {"total_records":len(rows),"overdue":len(late),"by_status":statuses,"by_type":types,"attention":[{"id":r.id,"code":r.code,"name":r.name,"due_date":r.due_date} for r in late[:10]]}

@app.get("/api/records")
def records(entity_type: str|None=None, status: str|None=None, q: str|None=None, include_archived: bool=False, created_after: date | None = None, created_before: date | None = None, limit: int=Query(100,ge=1,le=500), offset: int=Query(0,ge=0), db: Session=Depends(get_db)):
    stmt=select(Record)
    if not include_archived: stmt=stmt.where(Record.archived == False)
    if entity_type: stmt=stmt.where(Record.entity_type==entity_type)
    if status: stmt=stmt.where(Record.status==status)
    if created_after and created_before and created_after > created_before:
        raise HTTPException(400, "created_after cannot be later than created_before")
    if created_after:
        stmt = stmt.where(Record.created_at >= datetime.combine(created_after, time.min))
    if created_before:
        stmt = stmt.where(Record.created_at <= datetime.combine(created_before, time.max))
    if q:
        term=f"%{q.strip()}%"
        stmt=stmt.where(or_(Record.name.ilike(term),Record.code.ilike(term),Record.owner.ilike(term),Record.description.ilike(term)))
    return [serial(r) for r in db.scalars(stmt.order_by(desc(Record.updated_at)).limit(limit).offset(offset)).all()]

@app.post("/api/records",status_code=201)
def add_record(payload: RecordCreate, db: Session=Depends(get_db)):
    try: return serial(create_record(db,payload))
    except ValueError as exc: raise HTTPException(400,str(exc))

@app.post("/api/records/bulk-get")
def bulk_get_records(record_ids: list[int], db: Session = Depends(get_db)):
    """Fetch a bounded selection of records in the caller's requested order."""
    if not record_ids or len(record_ids) > 100:
        raise HTTPException(400, "Provide between 1 and 100 record IDs")
    if len(set(record_ids)) != len(record_ids):
        raise HTTPException(400, "Duplicate record IDs are not allowed")
    rows = {row.id: row for row in db.scalars(select(Record).where(Record.id.in_(record_ids))).all()}
    missing = [record_id for record_id in record_ids if record_id not in rows]
    if missing:
        raise HTTPException(404, {"message": "One or more records were not found", "missing_ids": missing})
    return [serial(rows[record_id]) for record_id in record_ids]


@app.patch("/api/records/bulk-due-date")
def bulk_due_date(payload: BulkDueDate, db: Session = Depends(get_db)):
    """Set or clear the due date on selected records and audit actual changes."""
    if len(set(payload.record_ids)) != len(payload.record_ids):
        raise HTTPException(400, "Duplicate record IDs are not allowed")
    rows = [db.get(Record, record_id) for record_id in payload.record_ids]
    if any(row is None for row in rows):
        raise HTTPException(404, "One or more records were not found")
    changed = 0
    for row in rows:
        if row.due_date != payload.due_date:
            previous = row.due_date or "None"
            row.due_date = payload.due_date
            row.version += 1
            db.add(Activity(
                record_id=row.id, actor=payload.actor, action="due_date_changed",
                details=f"Due date changed from {previous} to {payload.due_date or 'None'}",
            ))
            changed += 1
    db.commit()
    return {"updated": changed, "unchanged": len(rows) - changed, "due_date": payload.due_date}

@app.patch("/api/records/bulk-priority")
def bulk_priority(payload: BulkPriority, db: Session = Depends(get_db)):
    """Update priority for selected records with validation and audit events."""
    if payload.priority not in {"Low", "Normal", "High", "Critical"}:
        raise HTTPException(400, "Priority must be Low, Normal, High, or Critical")
    if len(set(payload.record_ids)) != len(payload.record_ids):
        raise HTTPException(400, "Duplicate record IDs are not allowed")
    rows = [db.get(Record, record_id) for record_id in payload.record_ids]
    if any(row is None for row in rows):
        raise HTTPException(404, "One or more records were not found")
    changed = 0
    for row in rows:
        if row.priority != payload.priority:
            previous = row.priority
            row.priority = payload.priority
            row.version += 1
            db.add(Activity(
                record_id=row.id, actor=payload.actor, action="priority_changed",
                details=f"Priority changed from {previous} to {payload.priority}",
            ))
            changed += 1
    db.commit()
    return {"updated": changed, "unchanged": len(rows) - changed, "priority": payload.priority}

@app.get("/api/records/{record_id}")
def get_record(record_id:int,db:Session=Depends(get_db)):
    row=db.get(Record,record_id)
    if not row: raise HTTPException(404,"Record not found")
    return serial(row)

@app.patch("/api/records/bulk-due-date")
def bulk_due_date(payload: BulkDueDate, db: Session = Depends(get_db)):
    """Set or clear the due date on selected records and audit actual changes."""
    if len(set(payload.record_ids)) != len(payload.record_ids):
        raise HTTPException(400, "Duplicate record IDs are not allowed")
    rows = [db.get(Record, record_id) for record_id in payload.record_ids]
    if any(row is None for row in rows):
        raise HTTPException(404, "One or more records were not found")
    changed = 0
    for row in rows:
        if row.due_date != payload.due_date:
            previous = row.due_date or "None"
            row.due_date = payload.due_date
            row.version += 1
            db.add(Activity(
                record_id=row.id, actor=payload.actor, action="due_date_changed",
                details=f"Due date changed from {previous} to {payload.due_date or 'None'}",
            ))
            changed += 1
    db.commit()
    return {"updated": changed, "unchanged": len(rows) - changed, "due_date": payload.due_date}



@app.patch("/api/records/{record_id}")
def edit_record(record_id:int,payload:RecordUpdate,db:Session=Depends(get_db)):
    row=db.get(Record,record_id)
    if not row: raise HTTPException(404,"Record not found")
    try:
        return serial(update_record(db, row, payload))
    except ValueError as exc:
        raise HTTPException(409, str(exc))

@app.post("/api/records/{record_id}/duplicate", status_code=201)
def duplicate_record(record_id: int, payload: RecordDuplicate, db: Session = Depends(get_db)):
    """Create a new draft record from an existing record without copying its lifecycle state."""
    source = db.get(Record, record_id)
    if not source:
        raise HTTPException(404, "Source record not found")
    code = payload.new_code.strip()
    if db.scalar(select(Record.id).where(Record.code == code)):
        raise HTTPException(409, "Reference code already exists")
    duplicate = Record(
        entity_type=source.entity_type,
        code=code,
        name=(payload.new_name or source.name).strip(),
        category=source.category,
        owner="Unassigned",
        status="Open",
        priority=source.priority,
        description=source.description,
        due_date=None,
        archived=False,
        version=1,
    )
    db.add(duplicate)
    db.flush()
    db.add(Activity(
        record_id=duplicate.id, actor=payload.actor, action="duplicated",
        details=f"Created from record {source.code}",
    ))
    db.commit()
    db.refresh(duplicate)
    return serial(duplicate)


@app.get("/api/records/{record_id}/allowed-transitions")
def allowed_transitions(record_id: int, db: Session = Depends(get_db)):
    """Expose valid next statuses so clients can render safe workflow actions."""
    row = db.get(Record, record_id)
    if not row:
        raise HTTPException(404, "Record not found")
    return {
        "record_id": row.id,
        "current_status": row.status,
        "allowed_transitions": TRANSITIONS.get(row.status, []),
    }


@app.post("/api/records/{record_id}/transition")
def change_status(record_id:int,payload:Transition,db:Session=Depends(get_db)):
    row=db.get(Record,record_id)
    if not row: raise HTTPException(404,"Record not found")
    try: return serial(transition(db,row,payload.status,payload.actor,payload.note))
    except ValueError as exc: raise HTTPException(409,str(exc))

@app.post("/api/records/{record_id}/archive")
def archive(record_id:int, actor: str = Query("Demo Operator", min_length=2, max_length=120), db:Session=Depends(get_db)):
    row=db.get(Record,record_id)
    if not row: raise HTTPException(404,"Record not found")
    row.archived=True; row.version+=1
    db.add(Activity(record_id=row.id, actor=actor.strip(), action="archived", details=f"Archived {row.code}"))
    db.commit()
    return {"success":True,"id":record_id}

@app.post("/api/records/{record_id}/restore")
def restore_record(record_id: int, actor: str = Query("Demo Operator", min_length=2, max_length=120), db: Session = Depends(get_db)):
    row = db.get(Record, record_id)
    if not row:
        raise HTTPException(404, "Record not found")
    if not row.archived:
        raise HTTPException(409, "Record is not archived")
    row.archived = False
    row.version += 1
    db.add(Activity(record_id=row.id, actor=actor.strip(), action="restored", details=f"Restored {row.code}"))
    db.commit()
    db.refresh(row)
    return {"success": True, "id": row.id, "archived": row.archived, "version": row.version}


@app.post("/api/records/bulk-restore")
def bulk_restore(record_ids: list[int], actor: str = Query("Demo Operator", min_length=2, max_length=120), db: Session = Depends(get_db)):
    """Restore selected archived records and audit each actual state change."""
    if not record_ids or len(record_ids) > 100:
        raise HTTPException(400, "Provide between 1 and 100 record IDs")
    if len(set(record_ids)) != len(record_ids):
        raise HTTPException(400, "Duplicate record IDs are not allowed")
    rows = [db.get(Record, record_id) for record_id in record_ids]
    if any(row is None for row in rows):
        raise HTTPException(404, "One or more records were not found")
    restored = [row for row in rows if row.archived]
    for row in restored:
        row.archived = False
        row.version += 1
        db.add(Activity(
            record_id=row.id, actor=actor.strip(), action="restored",
            details=f"Bulk restored {row.code}",
        ))
    db.commit()
    return {"restored": len(restored), "already_active": len(rows) - len(restored)}


@app.post("/api/records/bulk-archive")
def bulk_archive(record_ids: list[int], db: Session = Depends(get_db)):
    if not record_ids or len(record_ids) > 100:
        raise HTTPException(400, "Provide between 1 and 100 record IDs")
    if len(set(record_ids)) != len(record_ids):
        raise HTTPException(400, "Duplicate record IDs are not allowed")
    rows = [db.get(Record, record_id) for record_id in record_ids]
    if any(row is None for row in rows):
        raise HTTPException(404, "One or more records were not found")
    active_rows = [row for row in rows if not row.archived]
    for row in active_rows:
        row.archived = True
        row.version += 1
        db.add(Activity(record_id=row.id, action="archived", details=f"Bulk archived {row.code}"))
    db.commit()
    return {"archived": len(active_rows), "already_archived": len(rows) - len(active_rows)}


@app.get("/api/activity/export.csv")
def export_activity_csv(
    actor: str | None = None,
    action: str | None = None,
    record_id: int | None = None,
    db: Session = Depends(get_db),
):
    """Export filtered audit events with spreadsheet formula protection."""
    stmt = select(Activity)
    if actor:
        stmt = stmt.where(Activity.actor.ilike(f"%{actor.strip()}%"))
    if action:
        stmt = stmt.where(Activity.action == action.strip())
    if record_id is not None:
        stmt = stmt.where(Activity.record_id == record_id)
    rows = db.scalars(stmt.order_by(Activity.created_at, Activity.id)).all()
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["id", "record_id", "actor", "action", "details", "created_at"])
    for row in rows:
        writer.writerow([
            row.id, row.record_id,
            _safe_csv_cell(row.actor), _safe_csv_cell(row.action),
            _safe_csv_cell(row.details), row.created_at.isoformat(),
        ])
    out.seek(0)
    return StreamingResponse(
        iter([out.getvalue()]), media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=fleetnest-activity.csv"},
    )


@app.get("/api/activity")
def activity(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    record_id: int | None = None,
    action: str | None = Query(None, min_length=1, max_length=80),
    actor: str | None = Query(None, min_length=1, max_length=120),
    created_after: date | None = None,
    created_before: date | None = None,
    db: Session = Depends(get_db),
):
    stmt = select(Activity)
    if record_id is not None:
        stmt = stmt.where(Activity.record_id == record_id)
    if action:
        stmt = stmt.where(Activity.action == action.strip())
    if actor:
        stmt = stmt.where(Activity.actor.ilike(f"%{actor.strip()}%"))
    if created_after and created_before and created_after > created_before:
        raise HTTPException(400, "created_after cannot be later than created_before")
    if created_after:
        stmt = stmt.where(Activity.created_at >= datetime.combine(created_after, time.min))
    if created_before:
        stmt = stmt.where(Activity.created_at <= datetime.combine(created_before, time.max))
    rows = db.scalars(stmt.order_by(desc(Activity.created_at), desc(Activity.id)).limit(limit).offset(offset)).all()
    return [{"id":r.id,"record_id":r.record_id,"actor":r.actor,"action":r.action,"details":r.details,"created_at":r.created_at.isoformat()} for r in rows]

def _safe_csv_cell(value):
    """Neutralize spreadsheet formulas in untrusted text before CSV export."""
    if not isinstance(value, str):
        return value
    candidate = value.lstrip(" \t\r\n")
    if candidate.startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


@app.get("/api/reports/export.csv")
def export_csv(
    entity_type: str | None = None,
    status: str | None = None,
    q: str | None = None,
    include_archived: bool = False,
    db: Session = Depends(get_db),
):
    stmt = select(Record)
    if not include_archived:
        stmt = stmt.where(Record.archived == False)
    if entity_type:
        if entity_type not in ENTITY_TYPES:
            raise HTTPException(400, f"Unsupported entity type: {entity_type}")
        stmt = stmt.where(Record.entity_type == entity_type)
    if status:
        stmt = stmt.where(Record.status == status)
    if q:
        term = f"%{q.strip()}%"
        stmt = stmt.where(or_(
            Record.name.ilike(term), Record.code.ilike(term),
            Record.owner.ilike(term), Record.description.ilike(term),
        ))
    rows = db.scalars(stmt.order_by(Record.id)).all()
    out=io.StringIO(); writer=csv.writer(out)
    writer.writerow(["id","entity_type","code","name","category","owner","status","priority","due_date","description"])
    for r in rows:
        writer.writerow([r.id] + [_safe_csv_cell(value) for value in
            [r.entity_type,r.code,r.name,r.category,r.owner,r.status,r.priority,r.due_date,r.description]])
    out.seek(0)
    return StreamingResponse(iter([out.getvalue()]),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=fleetnest-report.csv"})


@app.post("/api/records/bulk-comments", status_code=201)
def bulk_comments(payload: BulkComment, db: Session = Depends(get_db)):
    """Add the same operational note to a bounded set of records."""
    if len(set(payload.record_ids)) != len(payload.record_ids):
        raise HTTPException(400, "Duplicate record IDs are not allowed")
    rows = [db.get(Record, record_id) for record_id in payload.record_ids]
    if any(row is None for row in rows):
        raise HTTPException(404, "One or more records were not found")
    body = payload.body.strip()
    if not body:
        raise HTTPException(400, "Comment cannot be blank")
    created = []
    for row in rows:
        comment = Comment(record_id=row.id, author=payload.author, body=body)
        db.add(comment)
        db.add(Activity(
            record_id=row.id, actor=payload.author,
            action="commented", details="Added a bulk operational comment",
        ))
        created.append(row.id)
    db.commit()
    return {"created": len(created), "record_ids": created}


@app.get("/api/records/{record_id}/comments")
def list_comments(
    record_id: int,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    if not db.get(Record, record_id):
        raise HTTPException(404, "Record not found")
    rows = db.scalars(
        select(Comment).where(Comment.record_id == record_id)
        .order_by(Comment.created_at, Comment.id).limit(limit).offset(offset)
    ).all()
    return [{"id":x.id,"record_id":x.record_id,"author":x.author,"body":x.body,"created_at":x.created_at.isoformat()} for x in rows]

@app.post("/api/records/{record_id}/comments", status_code=201)
def add_comment(record_id: int, payload: CommentCreate, db: Session = Depends(get_db)):
    if not db.get(Record, record_id):
        raise HTTPException(404, "Record not found")
    row = Comment(record_id=record_id, author=payload.author, body=payload.body.strip())
    db.add(row)
    db.add(Activity(record_id=record_id, actor=payload.author, action="commented", details="Added a record comment"))
    db.commit()
    db.refresh(row)
    return {"id":row.id,"record_id":row.record_id,"author":row.author,"body":row.body,"created_at":row.created_at.isoformat()}

@app.get("/api/records/{record_id}/timeline")
def record_timeline(
    record_id: int,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    if not db.get(Record, record_id):
        raise HTTPException(404, "Record not found")
    rows = db.scalars(
        select(Activity).where(Activity.record_id == record_id)
        .order_by(desc(Activity.created_at), desc(Activity.id)).limit(limit).offset(offset)
    ).all()
    return [{"id":x.id,"actor":x.actor,"action":x.action,"details":x.details,"created_at":x.created_at.isoformat()} for x in rows]

@app.post("/api/records/bulk-status/preview")
def preview_bulk_status(payload: BulkStatus, db: Session = Depends(get_db)):
    """Validate a proposed bulk status change without modifying records."""
    if len(set(payload.record_ids)) != len(payload.record_ids):
        raise HTTPException(400, "Duplicate record IDs are not allowed")
    rows = [db.get(Record, record_id) for record_id in payload.record_ids]
    if any(row is None for row in rows):
        raise HTTPException(404, "One or more records were not found")
    from .domain import validate_transition
    results = []
    for row in rows:
        try:
            validate_transition(row.status, payload.status)
            results.append({
                "record_id": row.id, "code": row.code, "current_status": row.status,
                "target_status": payload.status, "valid": True, "error": None,
            })
        except ValueError as exc:
            results.append({
                "record_id": row.id, "code": row.code, "current_status": row.status,
                "target_status": payload.status, "valid": False, "error": str(exc),
            })
    return {
        "valid": all(item["valid"] for item in results),
        "total": len(results),
        "valid_count": sum(1 for item in results if item["valid"]),
        "invalid_count": sum(1 for item in results if not item["valid"]),
        "items": results,
    }


@app.post("/api/records/bulk-status")
def bulk_status(payload: BulkStatus, db: Session = Depends(get_db)):
    if len(set(payload.record_ids)) != len(payload.record_ids):
        raise HTTPException(400, "Duplicate record IDs are not allowed")
    rows = [db.get(Record, rid) for rid in payload.record_ids]
    if any(row is None for row in rows):
        raise HTTPException(404, "One or more records were not found")
    from .domain import validate_transition
    try:
        for row in rows:
            validate_transition(row.status, payload.status)
        for row in rows:
            before = row.status
            row.status = payload.status
            row.version += 1
            db.add(Activity(record_id=row.id, actor=payload.actor, action="bulk_status_changed",
                            details=f"{before} -> {payload.status}. {payload.note}"))
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(409, str(exc))
    return {"updated":len(rows),"status":payload.status}

@app.post("/api/records/bulk-owner")
def bulk_owner(payload: BulkOwner, db: Session = Depends(get_db)):
    """Assign one owner to a bounded set of records and audit every change."""
    if len(set(payload.record_ids)) != len(payload.record_ids):
        raise HTTPException(400, "Duplicate record IDs are not allowed")
    owner = payload.owner.strip()
    if not owner:
        raise HTTPException(400, "Owner cannot be blank")
    rows = [db.get(Record, record_id) for record_id in payload.record_ids]
    if any(row is None for row in rows):
        raise HTTPException(404, "One or more records were not found")
    changed = 0
    for row in rows:
        if row.owner != owner:
            previous = row.owner
            row.owner = owner
            row.version += 1
            db.add(Activity(
                record_id=row.id,
                actor=payload.actor,
                action="owner_changed",
                details=f"Owner changed from {previous} to {owner}",
            ))
            changed += 1
    db.commit()
    return {"updated": changed, "unchanged": len(rows) - changed, "owner": owner}


@app.get("/api/saved-filters")
def list_saved_filters(db: Session = Depends(get_db)):
    rows = db.scalars(select(SavedFilter).order_by(SavedFilter.name)).all()
    return [{"id":x.id,"name":x.name,"entity_type":x.entity_type,"status":x.status,"query":x.query} for x in rows]

@app.get("/api/saved-filters/{filter_id}/records")
def apply_saved_filter(
    filter_id: int,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Apply a saved filter and return its matching active records."""
    saved = db.get(SavedFilter, filter_id)
    if not saved:
        raise HTTPException(404, "Saved filter not found")
    stmt = select(Record).where(Record.archived == False)
    if saved.entity_type:
        stmt = stmt.where(Record.entity_type == saved.entity_type)
    if saved.status:
        stmt = stmt.where(Record.status == saved.status)
    if saved.query:
        term = f"%{saved.query.strip()}%"
        stmt = stmt.where(or_(
            Record.name.ilike(term), Record.code.ilike(term),
            Record.owner.ilike(term), Record.description.ilike(term),
        ))
    rows = db.scalars(stmt.order_by(desc(Record.updated_at), desc(Record.id)).limit(limit).offset(offset)).all()
    return {
        "filter": {"id": saved.id, "name": saved.name},
        "count": len(rows),
        "limit": limit,
        "offset": offset,
        "records": [serial(row) for row in rows],
    }


@app.post("/api/saved-filters", status_code=201)
def create_saved_filter(payload: SavedFilterCreate, db: Session = Depends(get_db)):
    name = payload.name.strip()
    if not name:
        raise HTTPException(400, "Filter name cannot be blank")
    if payload.entity_type and payload.entity_type not in ENTITY_TYPES:
        raise HTTPException(400, f"Unsupported entity type: {payload.entity_type}")
    if payload.status and payload.status not in STATUSES:
        raise HTTPException(400, f"Unsupported status: {payload.status}")
    if db.scalar(select(SavedFilter).where(SavedFilter.name.ilike(name))):
        raise HTTPException(400, "A filter with this name already exists")
    row = SavedFilter(
        name=name,
        entity_type=payload.entity_type,
        status=payload.status,
        query=payload.query.strip() if payload.query else None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id":row.id,"name":row.name,"entity_type":row.entity_type,"status":row.status,"query":row.query}

@app.delete("/api/saved-filters/{filter_id}")
def delete_saved_filter(filter_id: int, db: Session = Depends(get_db)):
    row = db.get(SavedFilter, filter_id)
    if not row:
        raise HTTPException(404, "Saved filter not found")
    db.delete(row)
    db.commit()
    return {"success":True}

@app.get("/api/notifications")
def list_notifications(
    unread_only: bool = False,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(Notification)
    if unread_only:
        stmt = stmt.where(Notification.read == False)
    rows = db.scalars(
        stmt.order_by(desc(Notification.created_at), desc(Notification.id)).limit(limit).offset(offset)
    ).all()
    return [{"id":x.id,"title":x.title,"message":x.message,"read":x.read,"created_at":x.created_at.isoformat()} for x in rows]

@app.post("/api/notifications/{notification_id}/read")
def mark_notification_read(notification_id: int, db: Session = Depends(get_db)):
    row = db.get(Notification, notification_id)
    if not row:
        raise HTTPException(404, "Notification not found")
    row.read = True
    db.commit()
    return {"success":True}

@app.get("/api/reports/overdue")
def overdue_report(
    entity_type: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Return actionable overdue records, ordered by earliest due date."""
    stmt = select(Record).where(Record.archived == False)
    if entity_type:
        if entity_type not in ENTITY_TYPES:
            raise HTTPException(400, f"Unsupported entity type: {entity_type}")
        stmt = stmt.where(Record.entity_type == entity_type)
    candidates = db.scalars(stmt.order_by(Record.due_date, Record.id)).all()
    late = [row for row in candidates if overdue(row)]
    return {
        "total": len(late),
        "items": [serial(row) for row in late[offset:offset + limit]],
        "limit": limit,
        "offset": offset,
    }


@app.post("/api/notifications/bulk-read")
def bulk_mark_notifications_read(notification_ids: list[int], db: Session = Depends(get_db)):
    """Mark a selected set of notifications read without changing already-read rows."""
    if not notification_ids or len(notification_ids) > 100:
        raise HTTPException(400, "Provide between 1 and 100 notification IDs")
    if len(set(notification_ids)) != len(notification_ids):
        raise HTTPException(400, "Duplicate notification IDs are not allowed")
    rows = [db.get(Notification, notification_id) for notification_id in notification_ids]
    if any(row is None for row in rows):
        raise HTTPException(404, "One or more notifications were not found")
    changed = 0
    for row in rows:
        if not row.read:
            row.read = True
            changed += 1
    db.commit()
    return {"updated": changed, "already_read": len(rows) - changed}


@app.post("/api/notifications/read-all")
def mark_all_notifications_read(db: Session = Depends(get_db)):
    unread = db.scalars(select(Notification).where(Notification.read == False)).all()
    for notification in unread:
        notification.read = True
    db.commit()
    return {"updated": len(unread)}


@app.get("/api/reports/aging")
def record_aging_report(entity_type: str | None = None, db: Session = Depends(get_db)):
    """Group active operational records into actionable due-date aging buckets."""
    from datetime import date, timedelta

    stmt = select(Record).where(Record.archived == False)
    if entity_type:
        if entity_type not in ENTITY_TYPES:
            raise HTTPException(400, f"Unsupported entity type: {entity_type}")
        stmt = stmt.where(Record.entity_type == entity_type)
    rows = db.scalars(stmt.order_by(Record.due_date, Record.id)).all()
    today = date.today()
    buckets = {
        "overdue": [], "due_today": [], "due_within_7_days": [],
        "due_within_30_days": [], "due_later": [], "no_due_date": [],
    }
    for row in rows:
        if not row.due_date:
            buckets["no_due_date"].append(row)
            continue
        try:
            due = date.fromisoformat(row.due_date)
        except ValueError:
            buckets["no_due_date"].append(row)
            continue
        if row.status in ("Approved", "Completed", "Rejected"):
            buckets["due_later"].append(row)
        elif due < today:
            buckets["overdue"].append(row)
        elif due == today:
            buckets["due_today"].append(row)
        elif due <= today + timedelta(days=7):
            buckets["due_within_7_days"].append(row)
        elif due <= today + timedelta(days=30):
            buckets["due_within_30_days"].append(row)
        else:
            buckets["due_later"].append(row)
    return {
        "total": len(rows),
        "counts": {key: len(value) for key, value in buckets.items()},
        "items": {key: [serial(row) for row in value] for key, value in buckets.items()},
    }


@app.get("/api/reports/owner-workload")
def owner_workload(db: Session = Depends(get_db)):
    """Summarize active workload by owner, including overdue and priority counts."""
    rows = db.scalars(select(Record).where(Record.archived == False)).all()
    grouped = {}
    for row in rows:
        owner = row.owner.strip() or "Unassigned"
        item = grouped.setdefault(owner, {
            "owner": owner, "total": 0, "overdue": 0,
            "high_priority": 0, "by_status": {},
        })
        item["total"] += 1
        item["overdue"] += int(overdue(row))
        item["high_priority"] += int(row.priority in ("High", "Critical"))
        item["by_status"][row.status] = item["by_status"].get(row.status, 0) + 1
    return sorted(grouped.values(), key=lambda item: (-item["total"], item["owner"].casefold()))


@app.get("/api/reports/status-summary")
def status_summary(db: Session = Depends(get_db)):
    """Return active record counts and percentages grouped by workflow status."""
    rows = db.scalars(select(Record).where(Record.archived == False)).all()
    counts = {}
    for row in rows:
        counts[row.status] = counts.get(row.status, 0) + 1
    total = len(rows)
    return {
        "total": total,
        "statuses": [
            {"status": status, "count": count, "percentage": round(count * 100 / total, 2) if total else 0.0}
            for status, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
        ],
    }


@app.get("/api/reports/priority-summary")
def priority_summary(db: Session = Depends(get_db)):
    """Summarize active workload and overdue exposure by priority."""
    rows = db.scalars(select(Record).where(Record.archived == False)).all()
    priorities = ("Critical", "High", "Normal", "Low")
    result = []
    for priority in priorities:
        selected = [row for row in rows if row.priority == priority]
        result.append({
            "priority": priority,
            "total": len(selected),
            "overdue": sum(1 for row in selected if overdue(row)),
            "completed": sum(1 for row in selected if row.status == "Completed"),
        })
    unknown = sorted({row.priority for row in rows} - set(priorities))
    for priority in unknown:
        selected = [row for row in rows if row.priority == priority]
        result.append({
            "priority": priority, "total": len(selected),
            "overdue": sum(1 for row in selected if overdue(row)),
            "completed": sum(1 for row in selected if row.status == "Completed"),
        })
    return {"total": len(rows), "priorities": result}


@app.get("/api/records/by-code/{code}")
def record_by_code(code: str, db: Session = Depends(get_db)):
    """Find one operational record by its unique reference code."""
    normalized = code.strip()
    if not normalized:
        raise HTTPException(400, "Reference code cannot be blank")
    row = db.scalar(select(Record).where(Record.code.ilike(normalized)))
    if not row:
        raise HTTPException(404, "Record not found")
    return serial(row)


@app.get("/api/notifications/unread-count")
def notification_unread_count(db: Session = Depends(get_db)):
    """Return the number of unread notifications without loading message bodies."""
    count = db.scalar(select(Notification.id).where(Notification.read == False).count()) if False else None
    unread = db.scalars(select(Notification).where(Notification.read == False)).all()
    return {"unread": len(unread)}


@app.get("/api/reports/owner-performance")
def owner_performance(db: Session = Depends(get_db)):
    """Compare each owner's active, completed, and overdue record workload."""
    rows = db.scalars(select(Record).where(Record.archived == False)).all()
    grouped = {}
    for row in rows:
        owner = row.owner.strip() or "Unassigned"
        item = grouped.setdefault(owner, {"owner": owner, "active": 0, "completed": 0, "overdue": 0, "total": 0})
        item["total"] += 1
        if row.status == "Completed":
            item["completed"] += 1
        else:
            item["active"] += 1
        item["overdue"] += int(overdue(row))
    return sorted(grouped.values(), key=lambda item: (-item["overdue"], -item["active"], item["owner"].casefold()))


@app.get("/api/reports/completeness")
def record_completeness(db: Session = Depends(get_db)):
    """Identify active records missing operational fields needed for follow-up."""
    rows = db.scalars(select(Record).where(Record.archived == False)).all()
    fields = ("category", "owner", "description", "due_date")
    missing = {field: [] for field in fields}
    for row in rows:
        values = {
            "category": row.category,
            "owner": row.owner,
            "description": row.description,
            "due_date": row.due_date,
        }
        for field, value in values.items():
            if value is None or not str(value).strip() or (field == "owner" and value == "Unassigned"):
                missing[field].append({"id": row.id, "code": row.code, "entity_type": row.entity_type})
    return {
        "total_records": len(rows),
        "complete_records": sum(1 for row in rows if all(
            value is not None and str(value).strip() and not (field == "owner" and value == "Unassigned")
            for field, value in {
                "category": row.category, "owner": row.owner,
                "description": row.description, "due_date": row.due_date,
            }.items()
        )),
        "missing": {field: {"count": len(items), "records": items} for field, items in missing.items()},
    }


@app.get("/api/reports/maintenance-schedule")
def maintenance_schedule(db: Session = Depends(get_db)):
    """List active work orders grouped by overdue and upcoming due dates."""
    from datetime import date, timedelta

    rows = db.scalars(select(Record).where(
        Record.archived == False, Record.entity_type == "workorders"
    ).order_by(Record.due_date, Record.id)).all()
    today = date.today()
    buckets = {"overdue": [], "due_today": [], "due_soon": [], "scheduled_later": [], "unscheduled": []}
    for row in rows:
        if not row.due_date:
            buckets["unscheduled"].append(row)
            continue
        try:
            due = date.fromisoformat(row.due_date)
        except ValueError:
            buckets["unscheduled"].append(row)
            continue
        if row.status in ("Completed", "Rejected"):
            buckets["scheduled_later"].append(row)
        elif due < today:
            buckets["overdue"].append(row)
        elif due == today:
            buckets["due_today"].append(row)
        elif due <= today + timedelta(days=14):
            buckets["due_soon"].append(row)
        else:
            buckets["scheduled_later"].append(row)
    return {
        "total_workorders": len(rows),
        "counts": {key: len(value) for key, value in buckets.items()},
        "items": {key: [serial(row) for row in value] for key, value in buckets.items()},
    }


@app.get("/api/reports/driver-availability")
def driver_availability_report(db: Session = Depends(get_db)):
    """Summarize driver records by availability status."""
    rows = db.scalars(select(Record).where(
        Record.archived == False, Record.entity_type == "drivers"
    )).all()
    counts = {}
    for row in rows:
        counts[row.status] = counts.get(row.status, 0) + 1
    unavailable_statuses = {"On Leave", "On Hold", "Blocked", "In Service"}
    unavailable = sum(count for status, count in counts.items() if status in unavailable_statuses)
    return {
        "total_drivers": len(rows),
        "available": counts.get("Available", 0) + counts.get("Active", 0),
        "unavailable": unavailable,
        "by_status": dict(sorted(counts.items())),
    }


@app.get("/api/reports/trip-pipeline")
def trip_pipeline_report(db: Session = Depends(get_db)):
    """Summarize active trip records by planning and execution status."""
    rows = db.scalars(select(Record).where(
        Record.archived == False, Record.entity_type == "trips"
    )).all()
    counts = {}
    for row in rows:
        counts[row.status] = counts.get(row.status, 0) + 1
    completed = counts.get("Completed", 0)
    in_transit = counts.get("In Transit", 0)
    planned = counts.get("Planned", 0) + counts.get("Scheduled", 0)
    blocked = counts.get("Blocked", 0)
    return {
        "total_trips": len(rows),
        "planned": planned,
        "in_transit": in_transit,
        "completed": completed,
        "blocked": blocked,
        "by_status": dict(sorted(counts.items())),
    }


@app.get("/api/reports/fuel-verification")
def fuel_verification_report(db: Session = Depends(get_db)):
    """Track recorded, verified, approved, and rejected fuel log records."""
    rows = db.scalars(select(Record).where(
        Record.archived == False, Record.entity_type == "fuel_logs"
    )).all()
    counts = {}
    for row in rows:
        counts[row.status] = counts.get(row.status, 0) + 1
    verified = counts.get("Verified", 0) + counts.get("Approved", 0)
    pending = counts.get("Recorded", 0) + counts.get("Submitted", 0) + counts.get("In Review", 0)
    rejected = counts.get("Rejected", 0)
    return {
        "total_fuel_logs": len(rows),
        "verified_or_approved": verified,
        "pending_verification": pending,
        "rejected": rejected,
        "by_status": dict(sorted(counts.items())),
    }


@app.get("/api/reports/entity-overview")
def entity_overview_report(db: Session = Depends(get_db)):
    """Compare operational volume and risk indicators across entity types."""
    rows = db.scalars(select(Record).where(Record.archived == False)).all()
    grouped = {}
    for row in rows:
        item = grouped.setdefault(row.entity_type, {
            "entity_type": row.entity_type, "total": 0, "overdue": 0,
            "completed": 0, "high_priority": 0,
        })
        item["total"] += 1
        item["overdue"] += int(overdue(row))
        item["completed"] += int(row.status == "Completed")
        item["high_priority"] += int(row.priority in ("High", "Critical"))
    return sorted(grouped.values(), key=lambda item: item["entity_type"])


@app.get("/api/reports/archived-records")
def archived_records_report(db: Session = Depends(get_db)):
    """Summarize archived records by entity and last known workflow status."""
    rows = db.scalars(select(Record).where(Record.archived == True).order_by(Record.entity_type, Record.status, Record.id)).all()
    grouped = {}
    for row in rows:
        key = (row.entity_type, row.status)
        grouped[key] = grouped.get(key, 0) + 1
    return {
        "total_archived": len(rows),
        "by_entity": {
            entity: sum(1 for row in rows if row.entity_type == entity)
            for entity in sorted({row.entity_type for row in rows})
        },
        "by_status": [
            {"entity_type": entity, "status": status, "count": count}
            for (entity, status), count in sorted(grouped.items())
        ],
        "items": [serial(row) for row in rows],
    }


@app.get("/api/reports/due-soon")
def due_soon_report(
    days: int = Query(7, ge=0, le=90),
    entity_type: str | None = None,
    db: Session = Depends(get_db),
):
    """Return non-terminal records due between today and the requested horizon."""
    from datetime import date, timedelta

    if entity_type and entity_type not in ENTITY_TYPES:
        raise HTTPException(400, f"Unsupported entity type: {entity_type}")
    today = date.today()
    cutoff = today + timedelta(days=days)
    stmt = select(Record).where(Record.archived == False, Record.due_date.is_not(None))
    if entity_type:
        stmt = stmt.where(Record.entity_type == entity_type)
    rows = db.scalars(stmt.order_by(Record.due_date, Record.id)).all()
    due = []
    for row in rows:
        if row.status in ("Approved", "Completed", "Rejected"):
            continue
        try:
            target = date.fromisoformat(row.due_date)
        except ValueError:
            continue
        if today <= target <= cutoff:
            due.append(row)
    return {"days": days, "total": len(due), "items": [serial(row) for row in due]}


@app.get("/api/reports/summary")
def report_summary(db: Session = Depends(get_db)):
    rows = db.scalars(select(Record).where(Record.archived == False)).all()
    return {"total":len(rows),"overdue":sum(1 for x in rows if overdue(x)),
            "high_priority":sum(1 for x in rows if x.priority in ("High","Critical")),
            "archived":len(db.scalars(select(Record).where(Record.archived == True)).all())}

@app.post("/api/reports/import.csv")
async def import_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(400, "Upload a .csv file")
    raw = await file.read()
    if len(raw) > 2_000_000:
        raise HTTPException(413, "CSV file must be 2 MB or smaller")
    try:
        text = raw.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        fieldnames = reader.fieldnames
        import_rows = list(reader)
        if len(import_rows) > MAX_CSV_IMPORT_ROWS:
            raise HTTPException(413, f"CSV cannot contain more than {MAX_CSV_IMPORT_ROWS} data rows")
        required = {"entity_type","code","name"}
        if not fieldnames or not required.issubset(set(fieldnames)):
            raise ValueError("CSV must contain entity_type, code and name columns")
        created, errors = 0, []
        for line, item in enumerate(import_rows, start=2):
            try:
                payload = RecordCreate(**{key:item.get(key) or default for key,default in {
                    "entity_type":"","code":"","name":"","category":"General","owner":"Unassigned",
                    "status":"Open","priority":"Normal","description":"","due_date":None}.items()})
                create_record(db, payload)
                created += 1
            except Exception as exc:
                errors.append({"line":line,"error":str(exc)})
        return {"created":created,"errors":errors}
    except UnicodeDecodeError:
        raise HTTPException(400, "CSV must be UTF-8 encoded")
    except ValueError as exc:
        raise HTTPException(400, str(exc))

@app.post("/api/reports/import.csv/preview")
async def preview_csv_import(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Validate an import file without writing records to the database."""
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(400, "Upload a .csv file")
    raw = await file.read()
    if len(raw) > 2_000_000:
        raise HTTPException(413, "CSV file must be 2 MB or smaller")
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        fieldnames = reader.fieldnames
        preview_rows = list(reader)
        if len(preview_rows) > MAX_CSV_IMPORT_ROWS:
            raise HTTPException(413, f"CSV cannot contain more than {MAX_CSV_IMPORT_ROWS} data rows")
    except UnicodeDecodeError:
        raise HTTPException(400, "CSV must be UTF-8 encoded")
    required = {"entity_type", "code", "name"}
    if not fieldnames or not required.issubset(set(fieldnames)):
        raise HTTPException(400, "CSV must contain entity_type, code and name columns")

    seen_codes = set()
    valid_rows, errors = [], []
    defaults = {
        "entity_type": "", "code": "", "name": "", "category": "General",
        "owner": "Unassigned", "status": "Open", "priority": "Normal",
        "description": "", "due_date": None,
    }
    for line, item in enumerate(preview_rows, start=2):
        try:
            payload = RecordCreate(**{
                key: (item.get(key) if item.get(key) not in (None, "") else default)
                for key, default in defaults.items()
            })
            if payload.entity_type not in ENTITY_TYPES:
                raise ValueError(f"Unsupported entity type: {payload.entity_type}")
            normalized_code = payload.code.casefold()
            if normalized_code in seen_codes or db.scalar(select(Record.id).where(Record.code.ilike(payload.code))):
                raise ValueError("Reference code already exists")
            seen_codes.add(normalized_code)
            valid_rows.append({"line": line, **payload.model_dump()})
        except Exception as exc:
            errors.append({"line": line, "error": str(exc)})
    return {"valid_count": len(valid_rows), "error_count": len(errors),
            "valid_rows": valid_rows, "errors": errors}

