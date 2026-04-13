import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ReportConfig(Base):
    __tablename__ = "report_configs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    modules: Mapped[dict] = mapped_column(JSON, nullable=False)
    language: Mapped[str] = mapped_column(String(10), default="en")
    verbosity: Mapped[str] = mapped_column(String(10), default="medium")
    tone: Mapped[str] = mapped_column(String(20), default="professional")
    include_charts: Mapped[bool] = mapped_column(Boolean, default=False)
    thresholds: Mapped[dict] = mapped_column(JSON, default=dict)
    data_source_ids: Mapped[dict] = mapped_column(JSON, nullable=False)
    comparison_period: Mapped[str] = mapped_column(String(20), default="previous_day")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    tenant = relationship("Tenant", back_populates="report_configs")
    delivery_configs = relationship(
        "DeliveryConfig", back_populates="report_config", cascade="all, delete-orphan"
    )
    generated_reports = relationship(
        "GeneratedReport", back_populates="report_config", cascade="all, delete-orphan"
    )
    scheduled_jobs = relationship(
        "ScheduledJob", back_populates="report_config", cascade="all, delete-orphan"
    )
