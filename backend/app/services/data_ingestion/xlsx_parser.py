import logging
from pathlib import Path

import pandas as pd

from app.core.exceptions import ValidationError
from app.services.data_ingestion.csv_parser import _extract_column_metadata

logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 50 * 1024 * 1024


def parse_xlsx(
    file_path: str, sheet_name: str | None = None
) -> tuple[pd.DataFrame, dict]:
    """Parse an XLSX file and return a DataFrame with column metadata.

    Args:
        file_path: Path to the XLSX file.
        sheet_name: Specific sheet tab to parse. If None, uses the first sheet.

    Returns:
        Tuple of (DataFrame, metadata dict with column info).
    """
    path = Path(file_path)
    if not path.exists():
        raise ValidationError(f"File not found: {file_path}")

    if path.stat().st_size > MAX_FILE_SIZE:
        raise ValidationError("File exceeds maximum size of 50 MB")

    try:
        xlsx = pd.ExcelFile(file_path, engine="openpyxl")
    except Exception as e:
        raise ValidationError(f"Failed to open XLSX file: {str(e)}")

    available_sheets = xlsx.sheet_names

    if sheet_name and sheet_name not in available_sheets:
        raise ValidationError(
            f"Sheet '{sheet_name}' not found. Available sheets: {available_sheets}"
        )

    target_sheet = sheet_name or available_sheets[0]

    try:
        df = pd.read_excel(
            xlsx, sheet_name=target_sheet, dtype=str, keep_default_na=False
        )
    except Exception as e:
        raise ValidationError(f"Failed to parse sheet '{target_sheet}': {str(e)}")

    # Clean up column names
    df.columns = [str(col).strip() for col in df.columns]

    # Remove completely empty rows
    df = df.dropna(how="all").reset_index(drop=True)

    metadata = _extract_column_metadata(df)
    metadata["row_count"] = len(df)
    metadata["file_name"] = path.name
    metadata["file_size_bytes"] = path.stat().st_size
    metadata["available_sheets"] = available_sheets
    metadata["parsed_sheet"] = target_sheet

    logger.info(
        "Parsed XLSX %s (sheet: %s): %d rows, %d columns",
        path.name,
        target_sheet,
        len(df),
        len(df.columns),
    )
    return df, metadata


def get_sheet_names(file_path: str) -> list[str]:
    """Return list of sheet names in an XLSX file."""
    path = Path(file_path)
    if not path.exists():
        raise ValidationError(f"File not found: {file_path}")
    try:
        xlsx = pd.ExcelFile(file_path, engine="openpyxl")
        return xlsx.sheet_names
    except Exception as e:
        raise ValidationError(f"Failed to read XLSX file: {str(e)}")
