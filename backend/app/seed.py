from sqlalchemy import select
from .database import SessionLocal
from .models import Record, Activity

SEED = [["vehicles", "VH-001", "Tata Ace - TS09AB1234", "Light commercial", "Fleet Team", "Available", "2026-12-30"], ["vehicles", "VH-002", "Ashok Leyland - TS10CD5678", "Heavy truck", "Fleet Team", "In Service", "2026-12-29"], ["vehicles", "VH-003", "Mahindra Bolero - TS11EF9012", "Utility", "Fleet Team", "Available", "2026-12-31"], ["drivers", "DRV-001", "Arjun Kumar", "Driver", "Operations", "Active", "2026-12-30"], ["drivers", "DRV-002", "Priya Sharma", "Driver", "Operations", "On Leave", "2026-12-31"], ["trips", "TRP-001", "Hyderabad to Vijayawada", "Delivery", "Arjun Kumar", "In Transit", "2026-12-29"], ["trips", "TRP-002", "Warehouse replenishment", "Internal", "Priya Sharma", "Planned", "2026-12-31"], ["workorders", "WO-001", "Brake inspection - VH-002", "Preventive", "Technician 01", "Open", "2026-12-30"], ["fuel_logs", "FUEL-001", "Diesel refill - VH-001", "Fuel", "Arjun Kumar", "Recorded", "2026-12-30"]]
def seed():
    db = SessionLocal()
    try:
        if db.scalar(select(Record.id).limit(1)):
            return
        for entity, code, name, category, owner, status, due in SEED:
            row = Record(entity_type=entity, code=code, name=name, category=category, owner=owner, status=status, due_date=due, description=f"Demo record for {name}")
            db.add(row)
            db.flush()
            db.add(Activity(record_id=row.id, action="seeded", details=f"Created sample {code}", actor="System"))
        db.commit()
    finally:
        db.close()
