import pytest
from pydantic import ValidationError
from uuid import uuid4
from datetime import datetime, timezone
from app.schemas.calculation import (
    CalculationCreate,
    CalculationUpdate,
    CalculationResponse
)

def test_calculation_create_valid():
    """Test creating a valid CalculationCreate schema."""
    data = {
        "type": "addition",
        "inputs": [10.5, 3.0],
        "user_id": uuid4()
    }
    calc = CalculationCreate(**data)
    assert calc.type == "addition"
    assert calc.inputs == [10.5, 3.0]
    assert calc.user_id is not None

def test_calculation_create_missing_type():
    """Test CalculationCreate fails if 'type' is missing."""
    data = {
        "inputs": [10.5, 3.0],
        "user_id": uuid4()
    }
    with pytest.raises(ValidationError) as exc_info:
        CalculationCreate(**data)
    # Look for a substring that indicates a missing required field.
    assert "required" in str(exc_info.value).lower()

def test_calculation_create_missing_inputs():
    """Test CalculationCreate fails if 'inputs' is missing."""
    data = {
        "type": "multiplication",
        "user_id": uuid4()
    }
    with pytest.raises(ValidationError) as exc_info:
        CalculationCreate(**data)
    assert "required" in str(exc_info.value).lower()

def test_calculation_create_invalid_inputs():
    """Test CalculationCreate fails if 'inputs' is not a list of floats."""
    data = {
        "type": "division",
        "inputs": "not-a-list",
        "user_id": uuid4()
    }
    with pytest.raises(ValidationError) as exc_info:
        CalculationCreate(**data)
    error_message = str(exc_info.value)
    # Ensure that our custom error message is present (case-insensitive)
    assert "input should be a valid list" in error_message.lower(), error_message

def test_calculation_create_unsupported_type():
    """Test CalculationCreate fails if an unsupported calculation type is provided."""
    data = {
        "type": "square_root",  # Unsupported type
        "inputs": [25],
        "user_id": uuid4()
    }
    with pytest.raises(ValidationError) as exc_info:
        CalculationCreate(**data)
    error_message = str(exc_info.value).lower()
    # Check that the error message indicates the value is not permitted.
    assert "one of" in error_message or "not a valid" in error_message

def test_calculation_update_valid():
    """Test a valid partial update with CalculationUpdate."""
    data = {
        "inputs": [42.0, 7.0]
    }
    calc_update = CalculationUpdate(**data)
    assert calc_update.inputs == [42.0, 7.0]

def test_calculation_update_no_fields():
    """Test that an empty update is allowed (i.e., no fields)."""
    calc_update = CalculationUpdate()
    assert calc_update.inputs is None

def test_calculation_response_valid():
    """Test creating a valid CalculationResponse schema."""
    data = {
        "id": uuid4(),
        "user_id": uuid4(),
        "type": "subtraction",
        "inputs": [20, 5],
        "result": 15.5,
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }
    calc_response = CalculationResponse(**data)
    assert calc_response.id is not None
    assert calc_response.user_id is not None
    assert calc_response.type == "subtraction"
    assert calc_response.inputs == [20, 5]
    assert calc_response.result == 15.5

@pytest.mark.parametrize("bad_value", [float("inf"), float("-inf"), float("nan")])
def test_calculation_create_rejects_non_finite_inputs(bad_value):
    """
    inf, -inf and nan are rejected. (Python's JSON parser turns 1e400, Infinity and NaN
    in a request body into these values.)
    """
    with pytest.raises(ValidationError) as exc_info:
        CalculationCreate(type="addition", inputs=[bad_value, 1], user_id=uuid4())
    assert "inputs must be finite numbers" in str(exc_info.value).lower()

@pytest.mark.parametrize("bad_value", [float("inf"), float("-inf"), float("nan")])
def test_calculation_update_rejects_non_finite_inputs(bad_value):
    """The same check applies when the inputs are updated."""
    with pytest.raises(ValidationError) as exc_info:
        CalculationUpdate(inputs=[2, bad_value])
    assert "inputs must be finite numbers" in str(exc_info.value).lower()

def test_calculation_response_marks_naive_times_as_utc():
    """
    The calculations table stores naive UTC times; the response must send them as UTC
    (with "Z"), or browsers read them as local time.
    """
    naive = datetime(2026, 12, 11, 15, 30, 0)
    calc_response = CalculationResponse(
        id=uuid4(), user_id=uuid4(), type="addition", inputs=[1, 2], result=3,
        created_at=naive, updated_at=naive,
    )
    assert calc_response.created_at == naive.replace(tzinfo=timezone.utc)
    assert calc_response.updated_at.tzinfo == timezone.utc
    assert calc_response.model_dump(mode="json")["created_at"] == "2026-12-11T15:30:00Z"

def test_calculation_response_keeps_aware_times():
    """Times that already carry a timezone are left unchanged."""
    aware = datetime(2026, 12, 11, 10, 30, 0, tzinfo=timezone.utc)
    calc_response = CalculationResponse(
        id=uuid4(), user_id=uuid4(), type="addition", inputs=[1, 2], result=3,
        created_at=aware, updated_at=aware,
    )
    assert calc_response.created_at == aware
