from datetime import date
from pydantic import BaseModel, Field, field_validator
from typing import Optional


def validate_due_date(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("due_date must use the YYYY-MM-DD format and be a valid calendar date") from exc
    return value


class RecordCreate(BaseModel):
    actor: str = Field(default="Demo Operator", min_length=2, max_length=120)
    entity_type: str = Field(min_length=2, max_length=40)
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=180)
    category: str = "General"
    owner: str = "Unassigned"
    status: str = "Open"
    priority: str = "Normal"
    description: str = ""
    due_date: Optional[str] = None

    _validate_due_date = field_validator("due_date")(validate_due_date)

    @field_validator("entity_type", "code", "name", "category", "owner", "status", "priority", "description", mode="before")
    @classmethod
    def trim_record_strings(cls, value):
        return value.strip() if isinstance(value, str) else value


class RecordUpdate(BaseModel):
    expected_version: Optional[int] = Field(default=None, ge=1)
    actor: str = Field(default="Demo Operator", min_length=2, max_length=120)
    name: Optional[str] = Field(default=None, min_length=2, max_length=180)
    category: Optional[str] = None
    owner: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    description: Optional[str] = None
    due_date: Optional[str] = None

    _validate_due_date = field_validator("due_date")(validate_due_date)


class Transition(BaseModel):
    status: str
    actor: str = "Demo Operator"
    note: str = ""


class CommentCreate(BaseModel):
    author: str = "Demo Operator"
    body: str = Field(min_length=1, max_length=4000)


class SavedFilterCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    entity_type: Optional[str] = None
    status: Optional[str] = None
    query: Optional[str] = None


class BulkStatus(BaseModel):
    record_ids: list[int] = Field(min_length=1, max_length=100)
    status: str
    actor: str = "Demo Operator"
    note: str = "Bulk update"


class BulkOwner(BaseModel):
    record_ids: list[int] = Field(min_length=1, max_length=100)
    owner: str = Field(min_length=2, max_length=120)
    actor: str = Field(default="Demo Operator", min_length=2, max_length=120)


class BulkComment(BaseModel):
    record_ids: list[int] = Field(min_length=1, max_length=100)
    author: str = Field(default="Demo Operator", min_length=2, max_length=120)
    body: str = Field(min_length=1, max_length=4000)



class BulkDueDate(BaseModel):
    record_ids: list[int] = Field(min_length=1, max_length=100)
    due_date: Optional[str] = None
    actor: str = Field(default="Demo Operator", min_length=2, max_length=120)

    _validate_due_date = field_validator("due_date")(validate_due_date)



class BulkPriority(BaseModel):
    record_ids: list[int] = Field(min_length=1, max_length=100)
    priority: str = Field(min_length=1, max_length=20)
    actor: str = Field(default="Demo Operator", min_length=2, max_length=120)



class RecordDuplicate(BaseModel):
    new_code: str = Field(min_length=2, max_length=40)
    new_name: Optional[str] = Field(default=None, min_length=2, max_length=180)
    actor: str = Field(default="Demo Operator", min_length=2, max_length=120)

