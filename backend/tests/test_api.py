
import os
import tempfile

# Use a separate SQLite database for automated tests.
test_db = os.path.join(tempfile.gettempdir(), "kopikita_test.db")
test_db = test_db.replace("\\", "/")
os.environ["DATABASE_URL"] = f"sqlite:///{test_db}"

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_menu_endpoint():
    response = client.get("/menu")

    assert response.status_code == 200
    assert isinstance(response.json(), list)
    assert len(response.json()) > 0


def test_create_order():
    # Get an available menu item.
    menu_response = client.get("/menu")
    menu = menu_response.json()

    available_item = next(
        (item for item in menu if item["available"] and item["stock"] > 0),
        None
    )

    assert available_item is not None

    # Create an order.
    order_response = client.post(
        "/orders",
        json={
            "item_id": available_item["id"],
            "quantity": 1,
            "pickup_time": "2030-01-01T12:00:00"
        }
    )

    assert order_response.status_code in (200, 201)
