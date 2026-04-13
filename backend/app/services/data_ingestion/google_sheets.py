"""Google Sheets connector using Sheets API v4."""

import logging

import pandas as pd

from app.config import settings
from app.core.exceptions import ExternalServiceError, ValidationError

logger = logging.getLogger(__name__)


def build_auth_url() -> str:
    """Generate the Google OAuth2 consent URL."""
    from google_auth_oauthlib.flow import Flow

    if not settings.google_client_id:
        raise ValidationError("Google OAuth is not configured (GOOGLE_CLIENT_ID missing)")

    client_config = {
        "web": {
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret.get_secret_value(),
            "redirect_uris": [settings.google_redirect_uri],
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    }

    flow = Flow.from_client_config(
        client_config,
        scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"],
        redirect_uri=settings.google_redirect_uri,
    )

    auth_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    return auth_url


def exchange_code_for_tokens(code: str) -> dict:
    """Exchange the OAuth authorization code for access + refresh tokens."""
    from google_auth_oauthlib.flow import Flow

    client_config = {
        "web": {
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret.get_secret_value(),
            "redirect_uris": [settings.google_redirect_uri],
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    }

    flow = Flow.from_client_config(
        client_config,
        scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"],
        redirect_uri=settings.google_redirect_uri,
    )

    flow.fetch_token(code=code)
    credentials = flow.credentials

    return {
        "access_token": credentials.token,
        "refresh_token": credentials.refresh_token,
        "token_expiry": credentials.expiry.isoformat() if credentials.expiry else None,
        "scopes": list(credentials.scopes) if credentials.scopes else [],
    }


def fetch_sheet_data(
    access_token: str,
    refresh_token: str,
    spreadsheet_id: str,
    sheet_name: str | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Fetch data from a Google Sheet and return as DataFrame.

    Args:
        access_token: OAuth access token.
        refresh_token: OAuth refresh token.
        spreadsheet_id: The Google Spreadsheet ID.
        sheet_name: Specific sheet tab. If None, fetches the first sheet.

    Returns:
        Tuple of (DataFrame, metadata).
    """
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    credentials = Credentials(
        token=access_token,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret.get_secret_value(),
    )

    # Refresh token if expired
    if credentials.expired:
        credentials.refresh(Request())

    try:
        service = build("sheets", "v4", credentials=credentials)
        spreadsheet = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
    except Exception as e:
        raise ExternalServiceError(f"Failed to access Google Sheet: {str(e)}")

    available_sheets = [s["properties"]["title"] for s in spreadsheet["sheets"]]

    if sheet_name and sheet_name not in available_sheets:
        raise ValidationError(
            f"Sheet '{sheet_name}' not found. Available: {available_sheets}"
        )

    target_sheet = sheet_name or available_sheets[0]

    try:
        result = (
            service.spreadsheets()
            .values()
            .get(spreadsheetId=spreadsheet_id, range=f"'{target_sheet}'")
            .execute()
        )
    except Exception as e:
        raise ExternalServiceError(f"Failed to fetch sheet data: {str(e)}")

    values = result.get("values", [])
    if not values:
        raise ValidationError("Sheet is empty")

    # First row is headers
    headers = [str(h).strip() for h in values[0]]
    rows = values[1:]

    # Pad rows to match header length
    padded_rows = []
    for row in rows:
        padded = row + [""] * (len(headers) - len(row))
        padded_rows.append(padded[: len(headers)])

    df = pd.DataFrame(padded_rows, columns=headers)

    # Remove completely empty rows
    df = df.dropna(how="all").reset_index(drop=True)
    df = df[(df.astype(str).apply(lambda x: x.str.strip()) != "").any(axis=1)].reset_index(
        drop=True
    )

    from app.services.data_ingestion.csv_parser import _extract_column_metadata

    metadata = _extract_column_metadata(df)
    metadata["row_count"] = len(df)
    metadata["available_sheets"] = available_sheets
    metadata["parsed_sheet"] = target_sheet
    metadata["spreadsheet_title"] = spreadsheet.get("properties", {}).get("title", "")

    logger.info(
        "Fetched Google Sheet '%s' (tab: %s): %d rows, %d columns",
        metadata["spreadsheet_title"],
        target_sheet,
        len(df),
        len(df.columns),
    )
    return df, metadata
