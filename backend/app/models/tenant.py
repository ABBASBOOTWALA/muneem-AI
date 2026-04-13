import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    locale: Mapped[str] = mapped_column(String(10), nullable=False, default="en_IN")
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    timezone: Mapped[str] = mapped_column(String(50), nullable=False, default="Asia/Kolkata")
    date_format: Mapped[str] = mapped_column(String(20), nullable=False, default="DD/MM/YYYY")
    number_format: Mapped[str] = mapped_column(String(20), nullable=False, default="indian")
    tax_regime: Mapped[str] = mapped_column(String(20), nullable=False, default="india_gst")
    fiscal_year_start_month: Mapped[int] = mapped_column(default=4)
    plan: Mapped[str] = mapped_column(String(20), nullable=False, default="free")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    users = relationship("User", back_populates="tenant", cascade="all, delete-orphan")
    data_sources = relationship("DataSource", back_populates="tenant", cascade="all, delete-orphan")
    report_configs = relationship(
        "ReportConfig", back_populates="tenant", cascade="all, delete-orphan"
    )
    alert_logs = relationship("AlertLog", back_populates="tenant", cascade="all, delete-orphan")
    scheduled_jobs = relationship(
        "ScheduledJob", back_populates="tenant", cascade="all, delete-orphan"
    )
    audit_trail = relationship("AuditTrail", back_populates="tenant", cascade="all, delete-orphan")
