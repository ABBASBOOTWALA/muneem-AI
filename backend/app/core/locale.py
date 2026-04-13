from dataclasses import dataclass
from datetime import datetime

from dateutil import parser as dateutil_parser


@dataclass
class LocaleConfig:
    currency_symbol: str
    currency_code: str
    date_format: str
    number_format: str  # "indian" or "western"
    tax_regime: str
    timezone: str
    fiscal_year_start_month: int
    locale_code: str  # "en_IN" or "en_US"


LOCALE_PRESETS: dict[str, LocaleConfig] = {
    "en_IN": LocaleConfig(
        currency_symbol="\u20b9",
        currency_code="INR",
        date_format="DD/MM/YYYY",
        number_format="indian",
        tax_regime="india_gst",
        timezone="Asia/Kolkata",
        fiscal_year_start_month=4,
        locale_code="en_IN",
    ),
    "en_US": LocaleConfig(
        currency_symbol="$",
        currency_code="USD",
        date_format="MM/DD/YYYY",
        number_format="western",
        tax_regime="us_quarterly",
        timezone="America/New_York",
        fiscal_year_start_month=1,
        locale_code="en_US",
    ),
}


def get_locale_config(
    locale: str = "en_IN",
    timezone: str | None = None,
    fiscal_year_start_month: int | None = None,
) -> LocaleConfig:
    """Get locale configuration, optionally overriding defaults."""
    config = LOCALE_PRESETS.get(locale, LOCALE_PRESETS["en_IN"])
    if timezone:
        config = LocaleConfig(**{**config.__dict__, "timezone": timezone})
    if fiscal_year_start_month:
        config = LocaleConfig(
            **{**config.__dict__, "fiscal_year_start_month": fiscal_year_start_month}
        )
    return config


def format_currency(amount: float, locale_config: LocaleConfig) -> str:
    """Format a number as currency based on locale."""
    symbol = locale_config.currency_symbol
    if locale_config.number_format == "indian":
        return f"{symbol}{_format_indian_number(amount)}"
    return f"{symbol}{amount:,.2f}"


def format_currency_short(amount: float, locale_config: LocaleConfig) -> str:
    """Format currency in short form (e.g., 12.5L, $1.2M)."""
    symbol = locale_config.currency_symbol
    if locale_config.number_format == "indian":
        if abs(amount) >= 1_00_00_000:
            return f"{symbol}{amount / 1_00_00_000:.1f}Cr"
        if abs(amount) >= 1_00_000:
            return f"{symbol}{amount / 1_00_000:.1f}L"
        if abs(amount) >= 1_000:
            return f"{symbol}{amount / 1_000:.1f}K"
        return f"{symbol}{amount:.0f}"
    else:
        if abs(amount) >= 1_000_000_000:
            return f"{symbol}{amount / 1_000_000_000:.1f}B"
        if abs(amount) >= 1_000_000:
            return f"{symbol}{amount / 1_000_000:.1f}M"
        if abs(amount) >= 1_000:
            return f"{symbol}{amount / 1_000:.1f}K"
        return f"{symbol}{amount:.0f}"


def _format_indian_number(number: float) -> str:
    """Format number in Indian numbering system (e.g., 1,23,456.78)."""
    is_negative = number < 0
    number = abs(number)
    integer_part = int(number)
    decimal_part = f"{number - integer_part:.2f}"[1:]  # ".78"

    s = str(integer_part)
    if len(s) <= 3:
        result = s
    else:
        result = s[-3:]
        s = s[:-3]
        while s:
            result = s[-2:] + "," + result
            s = s[:-2]

    prefix = "-" if is_negative else ""
    return f"{prefix}{result}{decimal_part}"


def parse_date(date_str: str, date_format: str = "DD/MM/YYYY") -> datetime | None:
    """Parse a date string based on the configured format."""
    if not date_str or not isinstance(date_str, str):
        return None
    date_str = date_str.strip()

    format_map = {
        "DD/MM/YYYY": "%d/%m/%Y",
        "MM/DD/YYYY": "%m/%d/%Y",
        "YYYY-MM-DD": "%Y-%m-%d",
        "DD-MM-YYYY": "%d-%m-%Y",
        "MM-DD-YYYY": "%m-%d-%Y",
    }

    py_format = format_map.get(date_format)
    if py_format:
        try:
            return datetime.strptime(date_str, py_format)
        except ValueError:
            pass

    # Fallback: try dateutil parser
    try:
        dayfirst = date_format.startswith("DD")
        return dateutil_parser.parse(date_str, dayfirst=dayfirst)
    except (ValueError, TypeError):
        return None


def parse_number(value: str, number_format: str = "indian") -> float | None:
    """Parse a number string, handling Indian (1,23,456.78) and Western (123,456.78) formats."""
    if not value or not isinstance(value, str):
        return None
    value = value.strip()

    # Remove currency symbols
    for symbol in ["\u20b9", "$", "\u00a3", "\u20ac", "Rs", "Rs.", "INR", "USD"]:
        value = value.replace(symbol, "")
    value = value.strip()

    if not value:
        return None

    # Remove commas and parse
    try:
        return float(value.replace(",", ""))
    except ValueError:
        return None
