import os
from sqlalchemy import (
    Column,
    Integer,
    String,
    Table,
    MetaData,
    ForeignKey,
    Date,
    UniqueConstraint,
    CheckConstraint,
    create_engine,
)

url = os.getenv("DATABASE_URL", "sqlite:///stockflow.sqlite3")
if url.startswith(("postgres://", "postgresql://")):
    url = "postgresql+psycopg://" + url.split("://", 1)[1]
engine = create_engine(url, pool_pre_ping=True, hide_parameters=True)
schema = MetaData()
users = Table(
    "sf_users",
    schema,
    Column("id", Integer, primary_key=True),
    Column("username", String(40), nullable=False, unique=True),
    Column("password_hash", String, nullable=False),
)
sessions = Table(
    "sf_sessions",
    schema,
    Column("digest", String(64), primary_key=True),
    Column("owner", ForeignKey(users.c.id), nullable=False),
    Column("expires", Integer, nullable=False),
)
products = Table(
    "sf_products",
    schema,
    Column("id", Integer, primary_key=True),
    Column("owner", ForeignKey(users.c.id), nullable=False),
    Column("sku", String(32), nullable=False),
    Column("name", String(100), nullable=False),
    Column("quantity", Integer, nullable=False),
    Column("reorder_at", Integer, nullable=False),
    Column("created", Date, nullable=False),
    Column("version", Integer, nullable=False, default=1),
    UniqueConstraint("owner", "sku"),
    CheckConstraint("quantity >= 0 AND reorder_at >= 0"),
    sqlite_autoincrement=True,
)
sales = Table(
    "sf_sales",
    schema,
    Column("product", ForeignKey(products.c.id, ondelete="CASCADE"), primary_key=True),
    Column("day", Date, primary_key=True),
    Column("units", Integer, nullable=False),
    CheckConstraint("units > 0"),
)

if engine.dialect.name == "sqlite":
    from sqlalchemy import event

    @event.listens_for(engine, "connect")
    def enable_constraints(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
