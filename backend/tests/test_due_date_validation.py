from pydantic import ValidationError
import pytest

from app.schemas import RecordCreate, RecordUpdate


def test_record_create_accepts_valid_iso_due_date():
    payload = RecordCreate(entity_type="vehicles", code="DATE-1", name="Service van", due_date="2027-01-15")
    assert payload.due_date == "2027-01-15"


@pytest.mark.parametrize("value", ["15-01-2027", "2027/01/15", "2027-02-30", "not-a-date"])
def test_record_create_rejects_invalid_due_date(value):
    with pytest.raises(ValidationError, match="due_date"):
        RecordCreate(entity_type="vehicles", code="DATE-2", name="Service van", due_date=value)


def test_record_update_normalizes_blank_due_date_to_none():
    payload = RecordUpdate(due_date="   ")
    assert payload.due_date is None


def test_record_update_rejects_invalid_due_date():
    with pytest.raises(ValidationError, match="due_date"):
        RecordUpdate(due_date="tomorrow")
