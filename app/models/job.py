"""Job ORM model."""
from sqlalchemy import Column, DateTime, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base
from app.domain.enums import JobStatus
from app.models._helpers import new_uuid, utcnow


class Job(Base):
    __tablename__ = "jobs"

    id = Column(String(36), primary_key=True, default=new_uuid)
    filename = Column(String(255), nullable=False)
    status = Column(String(20), nullable=False, default=JobStatus.PENDING.value, index=True)
    row_count_raw = Column(Integer, nullable=False, default=0)
    row_count_clean = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    error_message = Column(Text, nullable=True)

    transactions = relationship(
        "Transaction", back_populates="job", cascade="all, delete-orphan"
    )
    summary = relationship(
        "JobSummary", back_populates="job", uselist=False, cascade="all, delete-orphan"
    )
