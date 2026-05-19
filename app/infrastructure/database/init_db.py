from sqlalchemy import inspect, text

from app.infrastructure.database.session import Base, engine
# Import all models here so `Base.metadata.create_all` works
from app.domain.models import customer, segment, transaction, user


def _ensure_column(table_name: str, column_name: str, ddl: str):
    inspector = inspect(engine)
    existing_columns = {column["name"] for column in inspector.get_columns(table_name)}
    if column_name in existing_columns:
        return

    with engine.begin() as connection:
        connection.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {ddl}"))


def init_db():
    Base.metadata.create_all(bind=engine)
    _ensure_column("customers", "user_id", "INTEGER")
    _ensure_column("transactions", "user_id", "INTEGER")
    _ensure_column("segmentation_runs", "user_id", "INTEGER")
    _ensure_column("segment_assignments", "user_id", "INTEGER")


if __name__ == "__main__":
    print("Creating database tables...")
    init_db()
    print("Database tables created.")
