
from datetime import datetime
from decimal import Decimal

from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import text, select

from .database import Base, engine, get_db
from . import models

app = FastAPI(
    title="KopiKita Quick Order API",
    description="Backend API for KopiKita food ordering system",
    version="1.0.0"
)

# Create database tables when the application starts
Base.metadata.create_all(bind=engine)


class OrderRequest(BaseModel):
    item_id: int
    quantity: int = Field(gt=0, le=20)
    pickup_time: datetime


class AvailabilityRequest(BaseModel):
    available: bool


class StatusRequest(BaseModel):
    status: str


@app.get("/")
def home():
    return {"message": "Welcome to KopiKita Quick Order API"}


@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {
            "status": "healthy",
            "database": "connected"
        }
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database is not ready"
        )


@app.get("/menu")
def get_menu(db: Session = Depends(get_db)):
    items = db.query(models.MenuItem).all()

    # Insert the initial menu if the database is empty
    if not items:
        initial_menu = [
            models.MenuItem(
                name="Nasi Lemak",
                price=Decimal("5.00"),
                stock=10,
                available=True
            ),
            models.MenuItem(
                name="Roti Canai",
                price=Decimal("2.00"),
                stock=15,
                available=True
            ),
            models.MenuItem(
                name="Teh Tarik",
                price=Decimal("3.00"),
                stock=20,
                available=True
            ),
            models.MenuItem(
                name="Milo Ais",
                price=Decimal("3.50"),
                stock=12,
                available=True
            )
        ]

        db.add_all(initial_menu)
        db.commit()
        items = db.query(models.MenuItem).all()

    return items


@app.post("/orders")
def create_order(
    request: OrderRequest,
    db: Session = Depends(get_db)
):
    if request.pickup_time <= datetime.now():
        raise HTTPException(
            status_code=400,
            detail="Pickup time must be in the future"
        )

    # Lock the selected menu row to prevent overselling
    item = db.execute(
        select(models.MenuItem)
        .where(models.MenuItem.id == request.item_id)
        .with_for_update()
    ).scalar_one_or_none()

    if item is None:
        raise HTTPException(status_code=404, detail="Menu item not found")

    if not item.available or item.stock < request.quantity:
        raise HTTPException(
            status_code=409,
            detail="Item unavailable or insufficient stock"
        )

    total = item.price * request.quantity

    order = models.Order(
        item_id=item.id,
        item_name=item.name,
        quantity=request.quantity,
        total_price=total,
        pickup_time=request.pickup_time,
        status="Pending"
    )

    item.stock -= request.quantity

    db.add(order)
    db.commit()
    db.refresh(order)

    return order


@app.get("/orders")
def get_orders(db: Session = Depends(get_db)):
    return db.query(models.Order).all()


@app.get("/orders/{order_id}")
def get_order(order_id: int, db: Session = Depends(get_db)):
    order = db.query(models.Order).filter(
        models.Order.id == order_id
    ).first()

    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")

    return order


@app.patch("/menu/{item_id}/availability")
def update_availability(
    item_id: int,
    request: AvailabilityRequest,
    db: Session = Depends(get_db)
):
    item = db.query(models.MenuItem).filter(
        models.MenuItem.id == item_id
    ).first()

    if item is None:
        raise HTTPException(status_code=404, detail="Menu item not found")

    item.available = request.available
    db.commit()
    db.refresh(item)

    return item


@app.patch("/orders/{order_id}/status")
def update_order_status(
    order_id: int,
    request: StatusRequest,
    db: Session = Depends(get_db)
):
    allowed_statuses = [
        "Pending",
        "Preparing",
        "Ready",
        "Completed",
        "Cancelled"
    ]

    if request.status not in allowed_statuses:
        raise HTTPException(
            status_code=400,
            detail="Invalid order status"
        )

    order = db.query(models.Order).filter(
        models.Order.id == order_id
    ).first()

    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")

    order.status = request.status
    db.commit()
    db.refresh(order)

    return order
