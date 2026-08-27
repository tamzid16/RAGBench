import os
os.environ["RAGBENCH_DATABASE_URL"] = "sqlite:///./test-ragbench.db"
os.environ["RAGBENCH_ENVIRONMENT"] = "test"

import pytest
from fastapi.testclient import TestClient
from ragbench.main import app
from ragbench.db import Base, engine

@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def client():
    return TestClient(app)
