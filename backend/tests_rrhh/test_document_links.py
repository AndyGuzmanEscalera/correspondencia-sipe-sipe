"""Vinculación por CI: coincidencia exacta e idempotencia; no toca RAW."""
import importlib.util
import uuid
from datetime import datetime
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.modules.organization.employee import Employee
from app.modules.rrhh.document_links import link_employees_by_document
from app.modules.rrhh.models import Device, EmployeeLink, Record


def _load_cli_module():
    path = Path(__file__).resolve().parents[1] / "app/scripts/link_biometric_employees_by_document.py"
    spec = importlib.util.spec_from_file_location("link_biometric_employees_by_document", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _device(db, device_id="test-clock"):
    if db.get(Device, device_id) is None:
        db.add(Device(device_id=device_id, ip="127.0.0.1", port=4370))
        db.commit()


def _record(db, user_id, device_id="test-clock", stamp="2026-11-11T08:00:00"):
    db.add(Record(
        id=uuid.uuid4(),
        record_id=uuid.uuid4().hex,
        device_id=device_id,
        user_id=user_id,
        timestamp=datetime.fromisoformat(stamp),
        status=15,
        punch=255,
        source="SOURCE_API",
    ))


def test_cli_help():
    module = _load_cli_module()
    with pytest.raises(SystemExit) as exit_info:
        module.main(["--help"])
    assert exit_info.value.code == 0


def test_link_by_exact_document_number(db):
    _device(db)
    employee = Employee(first_name="Ana", last_name="Test", document_number="12970173")
    db.add(employee)
    _record(db, "12970173")
    _record(db, "99999999")
    db.commit()

    before = db.scalar(select(func.count()).select_from(Record))
    result = link_employees_by_document(db)
    db.commit()

    assert result.biometric_ids_found == 2
    assert result.employees_found == 1
    assert result.links_created == 1
    assert result.links_already_existing == 0
    assert result.unmatched == 1
    assert result.unmatched_ids == ("99999999",)

    link = db.get(EmployeeLink, ("test-clock", "12970173"))
    assert link is not None and link.funcionario_id == employee.id
    assert db.scalar(select(func.count()).select_from(Record)) == before
    assert db.scalar(select(Record).where(Record.user_id == "12970173")).funcionario_id is None


def test_link_by_document_is_idempotent(db):
    _device(db)
    employee = Employee(first_name="Ana", last_name="Test", document_number="3818357")
    db.add(employee)
    _record(db, "3818357")
    db.commit()

    first = link_employees_by_document(db)
    db.commit()
    second = link_employees_by_document(db)
    db.commit()

    assert first.links_created == 1
    assert second.links_created == 0
    assert second.links_already_existing == 1
    assert db.scalar(select(func.count()).select_from(EmployeeLink)) == 1


def test_ambiguous_document_is_unmatched(db):
    _device(db)
    db.add(Employee(first_name="A", last_name="One", document_number="007"))
    db.add(Employee(first_name="B", last_name="Two", document_number="007"))
    _record(db, "007")
    db.commit()

    result = link_employees_by_document(db)
    db.commit()
    assert result.links_created == 0
    assert result.unmatched == 1
    assert db.scalar(select(func.count()).select_from(EmployeeLink)) == 0
