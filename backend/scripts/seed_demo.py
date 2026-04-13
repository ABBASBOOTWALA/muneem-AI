"""Seed script: creates a demo tenant with sample data, mappings, and a generated report."""

import asyncio
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config import settings
from app.core.locale import get_locale_config
from app.core.security import hash_password
from app.database import async_session_factory, init_db
from app.models.column_mapping import ColumnMapping
from app.models.data_source import DataSource
from app.models.report_config import ReportConfig
from app.models.tenant import Tenant
from app.models.user import User
from app.services.data_ingestion.csv_parser import parse_csv

FIXTURES_DIR = Path(__file__).parent.parent / "tests" / "fixtures"


async def seed():
    print("Initializing database...")
    await init_db()

    async with async_session_factory() as db:
        # Create tenant
        tenant = Tenant(
            id="demo-tenant-001",
            name="Sharma Electronics",
            slug="sharma-electronics",
            locale="en_IN",
            currency="INR",
            timezone="Asia/Kolkata",
            tax_regime="india_gst",
            fiscal_year_start_month=4,
        )
        db.add(tenant)

        # Create owner user
        user = User(
            tenant_id=tenant.id,
            email="demo@sharma.in",
            password_hash=hash_password("demo1234"),
            full_name="Rahul Sharma",
            role="owner",
            phone="+919876543210",
        )
        db.add(user)
        await db.flush()

        # Upload sample data files
        files = {
            "Sales Data": ("sample_sales.csv", "csv_upload", "sales_summary"),
            "Inventory": ("sample_inventory.csv", "csv_upload", "inventory"),
            "Expenses": ("sample_expenses.csv", "csv_upload", "expenses"),
            "Payments": ("sample_payments.csv", "csv_upload", "payments"),
        }

        ds_ids = {}
        for name, (filename, src_type, module) in files.items():
            filepath = FIXTURES_DIR / filename
            if not filepath.exists():
                print(f"  Skipping {filename} (not found)")
                continue

            # Copy file to uploads
            upload_dir = Path("uploads") / tenant.id
            upload_dir.mkdir(parents=True, exist_ok=True)
            dest = upload_dir / filename
            dest.write_bytes(filepath.read_bytes())

            df, metadata = parse_csv(str(filepath))

            ds = DataSource(
                tenant_id=tenant.id,
                name=name,
                source_type=src_type,
                file_path=str(dest),
                original_filename=filename,
                file_size_bytes=filepath.stat().st_size,
                row_count=metadata["row_count"],
                status="active",
                created_by=user.id,
            )
            db.add(ds)
            await db.flush()
            ds_ids[module] = ds.id
            print(f"  Created data source: {name} ({metadata['row_count']} rows)")

        # Create column mappings for sales
        if "sales_summary" in ds_ids:
            sales_mappings = [
                ("Date", "date", "date"), ("Product Name", "product_name", "string"),
                ("Quantity", "quantity", "number"), ("Unit Price", "unit_price", "currency"),
                ("Total Amount", "total_amount", "currency"), ("Customer Name", "customer_name", "string"),
                ("Category", "category", "string"), ("Region", "region", "string"),
                ("Discount", "discount", "currency"), ("Tax Amount", "tax_amount", "currency"),
            ]
            for src, field, dtype in sales_mappings:
                db.add(ColumnMapping(
                    tenant_id=tenant.id, data_source_id=ds_ids["sales_summary"],
                    source_column=src, mapped_field=field, data_type=dtype, module="sales_summary",
                ))
            # Also map for tax_compliance
            for src, field, dtype in [("Date", "date", "date"), ("Total Amount", "total_amount", "currency"), ("Tax Amount", "tax_amount", "currency")]:
                db.add(ColumnMapping(
                    tenant_id=tenant.id, data_source_id=ds_ids["sales_summary"],
                    source_column=src, mapped_field=field, data_type=dtype, module="tax_compliance",
                ))

        # Create report config
        config = ReportConfig(
            tenant_id=tenant.id,
            name="Daily Morning Report",
            modules=["sales_summary", "tax_compliance"],
            data_source_ids=[ds_ids.get("sales_summary", "")],
            language="en",
            verbosity="medium",
            tone="professional",
            created_by=user.id,
        )
        db.add(config)
        await db.commit()

        print(f"\nDemo seed complete!")
        print(f"  Tenant: {tenant.name} ({tenant.slug})")
        print(f"  Login: demo@sharma.in / demo1234")
        print(f"  Data sources: {len(ds_ids)}")
        print(f"  Report config: {config.name}")


if __name__ == "__main__":
    asyncio.run(seed())
