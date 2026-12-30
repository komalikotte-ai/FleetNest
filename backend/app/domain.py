ENTITY_TYPES = ["vehicles", "drivers", "trips", "workorders", "fuel_logs"]
PRIORITIES = ["Low", "Normal", "High", "Critical"]
STATUSES = ["Open","Submitted","In Review","In Progress","Scheduled","Approved","Completed","Rejected","Blocked","On Hold","Available","In Service","Active","On Leave","Planned","In Transit","Recorded","Verified"]
RULES = ["A vehicle under maintenance cannot be dispatched.", "Unavailable drivers cannot be assigned to new trips.", "A trip needs a driver, vehicle and destination before dispatch.", "Completed work orders remain available as service history."]
TRANSITIONS = {
    "Open":["Submitted","In Progress","Blocked","On Hold"],
    "Submitted":["In Review","Rejected","Blocked"],
    "In Review":["Approved","Rejected","In Progress","On Hold"],
    "In Progress":["Scheduled","Completed","Blocked","On Hold"],
    "Scheduled":["Completed","In Progress","Blocked"],
    "Planned":["In Transit","Blocked"],
    "In Transit":["Completed","Blocked"],
    "Available":["In Service","On Hold"],
    "In Service":["Available","Blocked"],
    "Active":["On Leave","On Hold"],
    "On Leave":["Active"],
    "On Hold":["Open","In Progress","Available"],
    "Blocked":["Open","In Progress","Submitted"],
    "Recorded":["Verified"],
    "Verified":["Approved","Rejected"]
}
def validate_entity(value):
    if value not in ENTITY_TYPES:
        raise ValueError(f"Unsupported entity type: {value}")
def validate_transition(current, target):
    if target not in STATUSES:
        raise ValueError(f"Unknown status: {target}")
    if target != current and target not in TRANSITIONS.get(current, []):
        raise ValueError(f"Invalid status transition: {current} -> {target}")


def validate_priority(value):
    if value not in PRIORITIES:
        raise ValueError(f"Unknown priority: {value}")
