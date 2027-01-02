import logging
import time

import psycopg
import pytest
from psycopg.rows import dict_row

from app import database
from app.protection import MAX_BODY_BYTES, MAX_REQUESTS, PER_SECONDS, RateLimiter
from samples import FORMS, fields, url

URL = url("business_enquiry")


def count(admin, table="business_enquiry"):
    return admin.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


@pytest.mark.parametrize("form", FORMS)
def test_valid_entry_is_saved(client, admin, form):
    entry = FORMS[form][2] | {"full_name": "محمد Test"}
    response = client.post(url(form), json=entry | {"full_name": "  محمد Test  "})
    assert (response.status_code, response.json()) == (201, {"status": "saved"})
    saved = admin.cursor(row_factory=dict_row).execute(f"SELECT * FROM {form}").fetchall()
    assert len(saved) == 1
    for extra in ("id", "created_at", "submission_key"):
        assert saved[0].pop(extra)
    assert saved[0] == entry
    assert sum(count(admin, table) for table in FORMS) == 1


@pytest.mark.parametrize("value", ["missing", None, "", "   ", []])
@pytest.mark.parametrize("form, field", fields(required=True))
def test_required_fields(client, admin, form, field, value):
    entry = FORMS[form][2] | {field: value}
    if value == "missing":
        del entry[field]
    response = client.post(url(form), json=entry)
    assert response.status_code == 422
    assert {p["field"] for p in response.json()["detail"]} == {field}
    assert count(admin, form) == 0


@pytest.mark.parametrize("value", ["missing", None, "", "   "])
@pytest.mark.parametrize("form, field", fields(required=False))
def test_optional_fields_can_be_left_out(client, admin, form, field, value):
    entry = FORMS[form][2] | {field: value}
    if value == "missing":
        del entry[field]
    assert client.post(url(form), json=entry).status_code == 201
    assert admin.execute(f"SELECT {field} FROM {form}").fetchall() == [(None,)]


@pytest.mark.parametrize("form, change", [
    *[(form, change) for form in FORMS for change in (
        {"work_email": "not-an-email"},
        {"consent": False},
        {"consent": "yes"},
        {"full_name": "x" * 201},
        {"full_name": 123},
        {"full_name": "null \x00 character"},
        {"contact_number": "1" * 41},
        {"unexpected": "field"},
    )],
    ("business_enquiry", {"enquiry_type": "Something else"}),
    ("business_enquiry", {"message": "x" * 5001}),
    ("project_consultation", {"industry": "Something else"}),
    ("project_consultation", {"services": ["Not sure yet", "Something else"]}),
    ("project_consultation", {"services": "Not sure yet"}),
    ("project_consultation", {"services": ["Not sure yet"] * 12}),
    ("project_consultation", {"requirements": "x" * 5001}),
    ("project_consultation", {"project_stage": "Something else"}),
    ("project_consultation", {"expected_timeline": "Something else"}),
    ("project_consultation", {"estimated_budget": "Something else"}),
    ("ai_solutions_enquiry", {"ai_solutions": ["Something else"]}),
    ("ai_solutions_enquiry", {"business_challenge": "x" * 5001}),
    ("ai_solutions_enquiry", {"ai_adoption": "Something else"}),
    ("ai_solutions_enquiry", {"existing_systems": "x" * 5001}),
])
def test_invalid_values_are_rejected(client, admin, form, change):
    assert client.post(url(form), json=FORMS[form][2] | change).status_code == 422
    assert count(admin, form) == 0


def test_longest_allowed_values_are_saved(client, entry):
    entry |= {"full_name": "x" * 200, "message": "م" * 5000, "contact_number": "1" * 40}
    assert client.post(URL, json=entry).status_code == 201


def test_only_json_is_accepted(client, admin, entry):
    assert client.post(URL, data=entry | {"consent": "true"}).status_code == 422
    assert client.post(URL, content="{broken", headers={"Content-Type": "application/json"}).status_code == 422
    assert count(admin) == 0


def test_errors_do_not_repeat_what_was_typed(client, entry):
    response = client.post(URL, json=entry | {"work_email": "private-value"})
    assert "private-value" not in response.text


def test_sql_is_stored_as_plain_text(client, admin, entry):
    entry["message"] = "'); DROP TABLE business_enquiry; --"
    assert client.post(URL, json=entry).status_code == 201
    assert admin.execute("SELECT message FROM business_enquiry").fetchall() == [(entry["message"],)]


def test_repeat_is_saved_once(client, admin, entry, monkeypatch):
    monkeypatch.setattr(database.time, "time", lambda: 1_000_000)
    assert [client.post(URL, json=entry).status_code for _ in range(2)] == [201, 201]
    assert count(admin) == 1
    assert client.post(URL, json=entry | {"message": "A different message"}).status_code == 201
    assert count(admin) == 2
    monkeypatch.setattr(database.time, "time", lambda: 1_000_000 + database.REPEAT_WINDOW_SECONDS)
    assert client.post(URL, json=entry).status_code == 201
    assert count(admin) == 3


def test_large_request_is_rejected(client, admin):
    def chunks():
        for _ in range(MAX_BODY_BYTES // 1024 + 1):
            yield b"x" * 1024

    assert client.post(URL, content=b"x" * (MAX_BODY_BYTES + 1)).status_code == 413
    assert client.post(URL, content=chunks()).status_code == 413
    assert count(admin) == 0


def test_too_many_requests(client, admin, entry):
    codes = [client.post(URL, json=entry | {"message": str(i)}).status_code for i in range(MAX_REQUESTS + 1)]
    assert codes == [201] * MAX_REQUESTS + [429]
    assert count(admin) == MAX_REQUESTS


def test_rate_limit_is_per_visitor_and_expires():
    limiter = RateLimiter()
    assert all(limiter.allow("a", 0) for _ in range(MAX_REQUESTS))
    assert not limiter.allow("a", 1)
    assert limiter.allow("b", 1)
    assert limiter.allow("a", PER_SECONDS + 1)
    assert "b" not in limiter.visits


def test_database_problem_is_reported_without_details(client, entry, monkeypatch, caplog):
    def fail(*args):
        raise psycopg.OperationalError("private-value")

    monkeypatch.setattr("app.forms.save_entry", fail)
    response = client.post(URL, json=entry)
    assert response.status_code == 503
    assert "private-value" not in response.text + caplog.text


def test_stuck_database_gets_a_quick_answer_and_saves_nothing_later(client, admin, entry, monkeypatch):
    monkeypatch.setattr(database, "SAVE_SECONDS", 1)
    with admin.transaction():
        admin.execute("LOCK TABLE business_enquiry")
        started = time.monotonic()
        assert client.post(URL, json=entry).status_code == 503
        assert time.monotonic() - started < 2
    time.sleep(1)
    assert count(admin) == 0
    assert client.post(URL, json=entry).status_code == 201


def test_log_has_no_personal_data(client, entry, caplog):
    caplog.set_level(logging.DEBUG)
    client.post(URL, json=entry)
    assert f"{URL}' 201" in caplog.text
    for field in ("full_name", "organization_name", "work_email", "message"):
        assert entry[field] not in caplog.text


@pytest.mark.parametrize("table", FORMS)
@pytest.mark.parametrize("query", [
    "SELECT * FROM {}",
    "UPDATE {} SET full_name = ''",
    "DELETE FROM {}",
    "TRUNCATE {}",
    "DROP TABLE {}",
    "CREATE TABLE forms.other (id int)",
    "CREATE TABLE public.other (id int)",
])
def test_api_user_can_only_add_entries(admin, query, table):
    with psycopg.connect() as connection, pytest.raises(psycopg.errors.InsufficientPrivilege):
        connection.execute(query.format(f"forms.{table}"))


@pytest.mark.parametrize("table", FORMS)
def test_other_database_users_cannot_read_entries(admin, table):
    with admin.transaction(force_rollback=True):
        admin.execute("CREATE ROLE other_user")
        admin.execute("SET LOCAL ROLE other_user")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with admin.transaction():
                admin.execute(f"SELECT * FROM forms.{table}")


def test_only_the_expected_paths_exist(client):
    assert client.get("/health").status_code == 200
    for form in FORMS:
        assert client.get(url(form)).status_code == 405
    for path in ("/docs", "/redoc", "/openapi.json", "/muscataimarkets/forms/other"):
        assert client.get(path).status_code == 404
