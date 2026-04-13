import logging
from pathlib import Path

import pandas as pd

from app.core.exceptions import ValidationError

logger = logging.getLogger(__name__)

# Max file size: 50 MB
MAX_FILE_SIZE = 50 * 1024 * 1024


def parse_csv(file_path: str, encoding: str = "utf-8") -> tuple[pd.DataFrame, dict]:
    """Parse a CSV file and return a DataFrame with column metadata.

    Returns:
        Tuple of (DataFrame, metadata dict with column info).
    """
    path = Path(file_path)
    if not path.exists():
        raise ValidationError(f"File not found: {file_path}")

    if path.stat().st_size > MAX_FILE_SIZE:
        raise ValidationError("File exceeds maximum size of 50 MB")

    # Try multiple encodings
    encodings = [encoding, "utf-8", "utf-8-sig", "latin-1", "cp1252"]
    df = None
    for enc in encodings:
        try:
            df = pd.read_csv(file_path, encoding=enc, dtype=str, keep_default_na=False)
            break
        except (UnicodeDecodeError, UnicodeError):
            continue
        except Exception as e:
            raise ValidationError(f"Failed to parse CSV: {str(e)}")

    if df is None:
        raise ValidationError("Could not decode file with any supported encoding")

    # Clean up column names
    df.columns = [str(col).strip() for col in df.columns]

    # Remove completely empty rows
    df = df.dropna(how="all").reset_index(drop=True)

    metadata = _extract_column_metadata(df)
    metadata["row_count"] = len(df)
    metadata["file_name"] = path.name
    metadata["file_size_bytes"] = path.stat().st_size

    logger.info("Parsed CSV %s: %d rows, %d columns", path.name, len(df), len(df.columns))
    return df, metadata


def _extract_column_metadata(df: pd.DataFrame) -> dict:
    """Extract metadata about each column: detected type, sample values, null count."""
    columns = []
    for col in df.columns:
        series = df[col]
        non_empty = series[series.astype(str).str.strip() != ""]
        sample_values = non_empty.head(5).tolist() if len(non_empty) > 0 else []
        null_count = len(series) - len(non_empty)

        detected_type = _detect_column_type(non_empty)

        columns.append({
            "name": col,
            "detected_type": detected_type,
            "sample_values": sample_values,
            "null_count": null_count,
            "unique_count": non_empty.nunique(),
            "total_count": len(series),
        })

    return {"columns": columns}


def _detect_column_type(series: pd.Series) -> str:
    """Detect the likely data type of a column from its string values."""
    if len(series) == 0:
        return "string"

    sample = series.head(100)

    # Check for dates
    date_patterns = [
        r"^\d{1,2}[/-]\d{1,2}[/-]\d{2,4}$",
        r"^\d{4}[/-]\d{1,2}[/-]\d{1,2}$",
        r"^\d{1,2}\s\w+\s\d{4}$",
    ]
    for pattern in date_patterns:
        match_rate = sample.str.match(pattern, na=False).mean()
        if match_rate > 0.7:
            return "date"

    # Check for currency / numbers with currency symbols
    currency_pattern = r"^[\$\u20b9\u00a3\u20ac]?\s*-?[\d,]+\.?\d*$|^-?[\d,]+\.?\d*\s*[\$\u20b9\u00a3\u20ac]?$"
    if sample.str.match(currency_pattern, na=False).mean() > 0.7:
        return "currency"

    # Check for pure numbers
    numeric_pattern = r"^-?[\d,]+\.?\d*$"
    if sample.str.match(numeric_pattern, na=False).mean() > 0.7:
        return "number"

    # Check for boolean
    bool_values = {"true", "false", "yes", "no", "y", "n", "1", "0"}
    if sample.str.lower().isin(bool_values).mean() > 0.8:
        return "boolean"

    return "string"
