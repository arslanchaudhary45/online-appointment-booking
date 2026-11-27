"""Unit tests for appointments core logic."""
import pytest

import appointments as core


@pytest.fixture
def empty_store(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "DATA_FILE", str(tmp_path / "appointments.json"))
    return tmp_path


def _sample(**overrides):
    data = {'customer': 'Test User', 'email': 'test@example.com', 'phone': '03000000000', 'service': 'Haircut', 'date': '2026-12-05', 'time': '10:00', 'status': 'booked'}
    data.update(overrides)
    return data


def test_add_and_list(empty_store):
    record = core.add_record(_sample())
    assert record["id"] == 1
    records = core.list_records()
    assert len(records) == 1
    assert records[0]["id"] == record["id"]


def test_add_requires_required_fields(empty_store):
    with pytest.raises(core.AppointmentError):
        core.add_record(_sample(customer=""))


def test_search_finds_matching_text(empty_store):
    core.add_record(_sample())
    needle = str(_sample()["customer"])[:4]
    assert len(core.list_records(search=needle)) == 1
    assert core.list_records(search="zzzz-no-match") == []


def test_update_and_delete(empty_store):
    record = core.add_record(_sample())
    updated = core.update_record(record["id"], {"status": "confirmed"})
    assert updated["id"] == record["id"]
    assert core.delete_record(record["id"])["id"] == record["id"]
    assert core.list_records() == []
    with pytest.raises(core.AppointmentError):
        core.get_record(record["id"])


def test_stats_counts(empty_store):
    core.add_record(_sample())
    core.add_record(_sample(time="11:00"))
    assert core.stats()["total"] == 2


def test_update_missing_record_raises(empty_store):
    with pytest.raises(core.AppointmentError):
        core.update_record(999, {"status": "confirmed"})



def test_double_booking_rejected(empty_store):
    core.add_record(_sample())
    with pytest.raises(core.AppointmentError):
        core.add_record(_sample(customer="Someone Else",
                                email="other@example.com"))


def test_available_slots_and_confirm(empty_store):
    core.add_record(_sample())
    free = core.available_slots("Haircut", "2026-12-05")
    assert "10:00" not in free
    assert "11:00" in free
    record = core.set_status(1, "confirmed")
    assert record["status"] == "confirmed"
    assert record["code"].startswith("APT-")

