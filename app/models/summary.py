"""JobSummary ORM model (one-to-one with Job)."""
from sqlalchemy import Boolean, Column, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models._helpers import JSONType, new_uuid


class JobSummary(Base):
    __tablename__ = "job_summaries"

    id = Column(String(36), primary_key=True, default=new_uuid)
    job_id = Column(
        String(36),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    total_spend_inr = Column(Numeric(18, 2), nullable=False, default=0)
    total_spend_usd = Column(Numeric(18, 2), nullable=False, default=0)
    top_merchants = Column(JSONType, nullable=False, default=list)
    anomaly_count = Column(Integer, nullable=False, default=0)
    narrative = Column(Text, nullable=True)
    risk_level = Column(String(10), nullable=True)
    llm_failed = Column(Boolean, nullable=False, default=False)

    job = relationship("Job", back_populates="summary")
