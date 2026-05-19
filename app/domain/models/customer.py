from sqlalchemy import Column, Integer, String, DateTime, func
from app.infrastructure.database.session import Base

class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=True, index=True)
    customer_ref = Column(String(100), unique=True, nullable=False, index=True)
    age = Column(Integer, nullable=True)
    gender = Column(String(20), nullable=True)
    region = Column(String(100), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
