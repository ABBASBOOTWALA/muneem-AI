"""Tests for auth API."""

import pytest


@pytest.mark.asyncio
async def test_register(client):
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": "Test Business",
            "email": "test@example.com",
            "password": "password123",
            "full_name": "Test User",
            "locale": "en_IN",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_register_duplicate_email(client):
    body = {
        "tenant_name": "Biz 1",
        "email": "dup@example.com",
        "password": "password123",
        "full_name": "User One",
        "locale": "en_IN",
    }
    await client.post("/api/v1/auth/register", json=body)

    response = await client.post(
        "/api/v1/auth/register",
        json={**body, "tenant_name": "Biz 2", "full_name": "User Two"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_login_success(client):
    await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": "Login Test",
            "email": "login@example.com",
            "password": "securepass1",
            "full_name": "Login User",
            "locale": "en_US",
        },
    )

    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "login@example.com", "password": "securepass1"},
    )
    assert response.status_code == 200
    assert "access_token" in response.json()


@pytest.mark.asyncio
async def test_login_wrong_password(client):
    await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": "Wrong PW",
            "email": "wrong@example.com",
            "password": "correctpw1",
            "full_name": "Wrong User",
            "locale": "en_IN",
        },
    )

    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "wrong@example.com", "password": "wrongpassword"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_refresh_token(client):
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": "Refresh Test",
            "email": "refresh@example.com",
            "password": "password123",
            "full_name": "Refresh User",
            "locale": "en_IN",
        },
    )
    refresh_token = reg.json()["refresh_token"]

    response = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert response.status_code == 200
    assert "access_token" in response.json()
