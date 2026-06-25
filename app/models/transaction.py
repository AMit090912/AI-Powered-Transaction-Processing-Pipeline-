"""Transaction ORM model."""
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    ForeignKey,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base
from app.models._helpers import new_uuid


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(String(36), primary_key=True, default=new_uuid)
    job_id = Column(
        String(36), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    txn_id = Column(String(64), nullable=True)
    date = Column(Date, nullable=True)
    merchant = Column(String(255), nullable=False, default="")
    amount = Column(Numeric(16, 2), nullable=False, default=0)
    currency = Column(String(10), nullable=True)
    status = Column(String(20), nullable=True)
    category = Column(String(64), nullable=True)
    account_id = Column(String(64), nullable=True)
    notes = Column(Text, nullable=True)
    is_anomaly = Column(Boolean, nullable=False, default=False, index=True)
    anomaly_reason = Column(Text, nullable=True)
    llm_category = Column(String(64), nullable=True)
    llm_raw_response = Column(Text, nullable=True)
    llm_failed = Column(Boolean, nullable=False, default=False)

    job = relationship("Job", back_populates="transactions")
