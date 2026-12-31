import hashlib
import secrets
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from random import Random
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi import FastAPI, Depends, HTTPException, Header
from pydantic import BaseModel, Field, computed_field, ConfigDict
from sqlalchemy import select, delete, update, insert
from sqlalchemy.exc import IntegrityError

from database import engine, schema, products, users, sessions, sales
from insights import analyze


@asynccontextmanager
async def lifespan(app):
    schema.create_all(engine)
    yield
    engine.dispose()


app = FastAPI(title="StockFlow", lifespan=lifespan)
hasher = PasswordHasher()
dummy_hash = hasher.hash(secrets.token_hex(24))


@app.exception_handler(RequestValidationError)
async def invalid_input(request, exc):
    # Do not echo submitted credentials in validation errors.
    return JSONResponse(status_code=422, content={"detail": "Check your input values."})


def today():
    return datetime.now(timezone.utc).date()


class Credentials(BaseModel):
    username: str = Field(pattern=r"^[a-zA-Z0-9_.-]{3,40}$")
    password: str = Field(min_length=10, max_length=128)


class Product(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    sku: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,32}$")
    name: str = Field(min_length=1, max_length=100)
    quantity: int = Field(ge=0, le=1000000, strict=True)
    reorder_at: int = Field(ge=0, le=1000000, strict=True)

    @computed_field
    @property
    def status(self) -> Literal["Out of stock", "Low stock", "In stock"]:
        if self.quantity == 0:
            return "Out of stock"
        return "Low stock" if self.quantity <= self.reorder_at else "In stock"

    def values(self):
        return {**self.model_dump(exclude={"status"}), "sku": self.sku.upper()}


class ProductRow(Product):
    id: int
    version: int


class Sale(BaseModel):
    units: int = Field(gt=0, le=1000000, strict=True)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(conn, owner):
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    conn.execute(delete(sessions).where(sessions.c.expires <= now))
    conn.execute(
        insert(sessions).values(owner=owner, digest=digest(token), expires=now + 43200)
    )
    return {"token": token}


@app.post("/api/register", status_code=201)
def register(data: Credentials):
    hashed = hasher.hash(data.password)
    try:
        with engine.begin() as conn:
            uid = conn.scalar(
                insert(users)
                .values(username=data.username.lower(), password_hash=hashed)
                .returning(users.c.id)
            )
            return start_session(conn, uid)
    except IntegrityError:
        raise HTTPException(409, "Username already taken")


@app.post("/api/login")
def login(data: Credentials):
    with engine.connect() as conn:
        row = conn.execute(
            select(users).where(users.c.username == data.username.lower())
        ).first()
    try:
        hasher.verify(row.password_hash if row else dummy_hash, data.password)
    except VerifyMismatchError:
        raise HTTPException(401, "Incorrect username or password")
    if not row:
        raise HTTPException(401, "Incorrect username or password")
    with engine.begin() as conn:
        return start_session(conn, row.id)


def current(authorization: str = Header(default="")):
    if authorization.startswith("Bearer "):
        key = digest(authorization[7:])
        with engine.connect() as conn:
            uid = conn.scalar(
                select(sessions.c.owner).where(
                    sessions.c.digest == key, sessions.c.expires > int(time.time())
                )
            )
            if uid:
                return uid, key
    raise HTTPException(401, "Please sign in again")


@app.post("/api/logout", status_code=204)
def logout(user=Depends(current)):
    with engine.begin() as conn:
        conn.execute(delete(sessions).where(sessions.c.digest == user[1]))


@app.get("/api/products", response_model=list[ProductRow])
def inventory(user=Depends(current)):
    with engine.connect() as conn:
        return (
            conn.execute(
                select(products)
                .where(products.c.owner == user[0])
                .order_by(products.c.id)
            )
            .mappings()
            .all()
        )


@app.post("/api/products", status_code=201)
def add(item: Product, user=Depends(current)):
    try:
        with engine.begin() as conn:
            return {
                "id": conn.scalar(
                    insert(products)
                    .values(**item.values(), owner=user[0], created=today())
                    .returning(products.c.id)
                )
            }
    except IntegrityError:
        raise HTTPException(409, "SKU already exists")


def target(uid, pid, version):
    return (
        (products.c.owner == uid)
        & (products.c.id == pid)
        & (products.c.version == version)
    )


def check(result):
    if result.rowcount != 1:
        raise HTTPException(
            409, "Product changed or unavailable. Refresh and try again."
        )


@app.put("/api/products/{pid}", status_code=204)
def edit(pid: int, version: int, item: Product, user=Depends(current)):
    try:
        with engine.begin() as conn:
            check(
                conn.execute(
                    update(products)
                    .where(target(user[0], pid, version))
                    .values(**item.values(), version=version + 1)
                )
            )
    except IntegrityError:
        raise HTTPException(409, "SKU already exists")


@app.delete("/api/products/{pid}", status_code=204)
def remove(pid: int, version: int, user=Depends(current)):
    with engine.begin() as conn:
        with_owner = target(user[0], pid, version)
        check(conn.execute(delete(products).where(with_owner)))


@app.post("/api/products/{pid}/sales", status_code=204)
def sell(pid: int, version: int, sale: Sale, user=Depends(current)):
    day = today()
    with engine.begin() as conn:
        result = conn.execute(
            update(products)
            .where(target(user[0], pid, version), products.c.quantity >= sale.units)
            .values(quantity=products.c.quantity - sale.units, version=version + 1)
        )
        if result.rowcount != 1:
            raise HTTPException(
                409, "Insufficient stock or outdated product. Refresh and try again."
            )
        result = conn.execute(
            update(sales)
            .where(sales.c.product == pid, sales.c.day == day)
            .values(units=sales.c.units + sale.units)
        )
        if not result.rowcount:
            conn.execute(insert(sales).values(day=day, product=pid, units=sale.units))


@app.get("/api/insights")
def insights(user=Depends(current)):
    day = today()
    with engine.connect() as conn:
        items = conn.execute(
            select(products).where(products.c.owner == user[0]).order_by(products.c.id)
        ).all()
        records = conn.execute(
            select(sales)
            .join(products)
            .where(
                products.c.owner == user[0],
                sales.c.day >= day - timedelta(days=56),
                sales.c.day < day,
            )
        ).all()
    return analyze(items, records, day)


PRODUCTS = [
    Product(sku="KB-101", name="Mechanical keyboard", quantity=42, reorder_at=10),
    Product(sku="MS-203", name="Wireless mouse", quantity=6, reorder_at=8),
    Product(sku="CB-305", name="USB-C cable", quantity=0, reorder_at=20),
    Product(sku="ST-412", name="Laptop stand", quantity=26, reorder_at=5),
    Product(sku="HB-502", name="USB hub", quantity=8, reorder_at=8),
    Product(sku="HP-601", name="Studio headphones", quantity=31, reorder_at=10),
]


@app.post("/api/demo", status_code=201)
def demo(user=Depends(current)):
    day = today()
    rng = Random(7)
    try:
        with engine.begin() as conn:
            if conn.scalar(select(products.c.id).where(products.c.owner == user[0])):
                raise HTTPException(409, "Load samples only into an empty inventory")
            for item, rate in zip(PRODUCTS, [2, 7, 13, 1, 5, 3]):
                pid = conn.scalar(
                    insert(products)
                    .values(
                        **item.values(), owner=user[0], created=day - timedelta(days=56)
                    )
                    .returning(products.c.id)
                )
                conn.execute(
                    insert(sales),
                    [
                        dict(
                            product=pid,
                            day=day - timedelta(days=i),
                            units=40
                            if i == 1 and rate == 7
                            else rate + rng.randint(0, 2),
                        )
                        for i in range(1, 57)
                    ],
                )
    except IntegrityError:
        raise HTTPException(409, "Sample products already loaded")
    return {"count": len(PRODUCTS)}
