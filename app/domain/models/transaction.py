from sqlalchemy import Column, Integer, String, Numeric, DateTime, Date, func
from app.infrastructure.database.session import Base

class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=True, index=True)
    customer_ref = Column(String(100), nullable=False, index=True)
    transaction_date = Column(Date, nullable=False)
    transaction_amount = Column(Numeric(12, 2), nullable=False)
    product_category = Column(String(100), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
