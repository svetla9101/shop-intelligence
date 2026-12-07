from sqlalchemy import JSON, create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import get_settings

settings = get_settings()

from sqlalchemy.pool import StaticPool

# File-based SQLite uses SQLAlchemy's default pool (QueuePool): every request
# checks out its own connection, so independent requests never share one
# connection. StaticPool (single shared connection) is used only for the
# in-memory test database, which is single-threaded in the test suite.
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {},
    poolclass=StaticPool if "memory" in settings.database_url else None,
    pool_pre_ping=True,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def _ensure_columns() -> None:
    """Idempotently add any model columns missing from an existing products table.

    Safe for SQLite: existing rows and data are preserved; only missing
    columns are added via ALTER TABLE. No-op on a freshly created schema.
    """
    from app.database.models import Product

    inspector = inspect(engine)
    if "products" not in inspector.get_table_names():
        return
    existing = {col["name"] for col in inspector.get_columns("products")}
    missing = [c for c in Product.__table__.columns if c.name not in existing]
    if not missing:
        return
    with engine.begin() as conn:
        for col in missing:
            if isinstance(col.type, JSON):
                coltype = "TEXT"
            else:
                coltype = col.type.compile(dialect=engine.dialect)
            conn.execute(text("ALTER TABLE products ADD COLUMN " + col.name + " " + coltype))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    _ensure_columns()
