import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.main import app, limiter
from samples import FORMS


@pytest.fixture
def admin():
    """The database administrator, used to check what was really saved."""
    with psycopg.connect(
        user="root", password=os.environ["TEST_ADMIN_PASSWORD"], autocommit=True,
        options="-c search_path=forms",
    ) as connection:
        connection.execute("TRUNCATE " + ", ".join(FORMS))
        yield connection


@pytest.fixture
def client(admin):
    limiter.visits.clear()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def entry():
    """A dummy business enquiry, for tests of what all forms share."""
    return dict(FORMS["business_enquiry"][2])
