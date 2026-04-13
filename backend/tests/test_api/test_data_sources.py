"""Tests for data sources API."""

import pytest


@pytest.mark.asyncio
async def test_list_empty(client):
    response = await client.get("/api/v1/data-sources")
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_upload_csv(client, sample_sales_csv):
    with open(sample_sales_csv, "rb") as f:
        response = await client.post(
            "/api/v1/data-sources/upload",
            files={"file": ("sample_sales.csv", f, "text/csv")},
        )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "sample_sales"
    assert data["source_type"] == "csv_upload"
    assert data["row_count"] == 30
    assert data["status"] == "active"


@pytest.mark.asyncio
async def test_upload_and_preview(client, sample_sales_csv):
    # Upload
    with open(sample_sales_csv, "rb") as f:
        upload = await client.post(
            "/api/v1/data-sources/upload",
            files={"file": ("sales.csv", f, "text/csv")},
        )
    ds_id = upload.json()["id"]

    # Preview
    response = await client.get(f"/api/v1/data-sources/{ds_id}/preview?rows=5")
    assert response.status_code == 200
    data = response.json()
    assert len(data["rows"]) == 5
    assert "Date" in data["columns"]


@pytest.mark.asyncio
async def test_upload_and_columns(client, sample_sales_csv):
    with open(sample_sales_csv, "rb") as f:
        upload = await client.post(
            "/api/v1/data-sources/upload",
            files={"file": ("sales.csv", f, "text/csv")},
        )
    ds_id = upload.json()["id"]

    response = await client.get(f"/api/v1/data-sources/{ds_id}/columns")
    assert response.status_code == 200
    columns = response.json()["columns"]
    col_names = [c["name"] for c in columns]
    assert "Date" in col_names
    assert "Total Amount" in col_names


@pytest.mark.asyncio
async def test_upload_invalid_type(client):
    response = await client.post(
        "/api/v1/data-sources/upload",
        files={"file": ("test.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_delete_data_source(client, sample_sales_csv):
    with open(sample_sales_csv, "rb") as f:
        upload = await client.post(
            "/api/v1/data-sources/upload",
            files={"file": ("sales.csv", f, "text/csv")},
        )
    ds_id = upload.json()["id"]

    response = await client.delete(f"/api/v1/data-sources/{ds_id}")
    assert response.status_code == 200

    response = await client.get(f"/api/v1/data-sources/{ds_id}")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_auto_detect_mapping(client, sample_sales_csv):
    with open(sample_sales_csv, "rb") as f:
        upload = await client.post(
            "/api/v1/data-sources/upload",
            files={"file": ("sales.csv", f, "text/csv")},
        )
    ds_id = upload.json()["id"]

    response = await client.post(
        f"/api/v1/data-sources/{ds_id}/auto-detect-mapping",
        json={"module": "sales"},
    )
    assert response.status_code == 200
    suggestions = response.json()
    assert len(suggestions) > 0
    fields = {s["mapped_field"] for s in suggestions}
    assert "date" in fields
    assert "total_amount" in fields
