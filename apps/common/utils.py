"""
Utility functions for the Car Scraper Pro application.

This module provides common utility functions that are used across different
parts of the application. These functions handle text processing, data conversion,
random generation, and other commonly needed operations.

Function Categories:
    - Text Processing: Functions for cleaning and normalizing text data
    - Random Generation: Functions for generating random values for scraping
    - Data Conversion: Functions for converting between different data types
    - Date/Time Utilities: Functions for handling datetime operations
    - Network Utilities: Functions for handling network-related operations
"""

import hashlib
import random
import re
import time
import unicodedata
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Union
from urllib.parse import urljoin, urlparse

from django.conf import settings
from django.utils import timezone

# =============================================================================
# TEXT PROCESSING UTILITIES
# =============================================================================

def clean_text(text: str) -> str:
    """
    Clean and normalize text data from web scraping.

    This function removes extra whitespace, normalizes unicode characters,
    and strips unwanted characters that commonly appear in scraped text.

    Args:
        text (str): The text to clean

    Returns:
        str: Cleaned and normalized text

    Example:
        >>> clean_text("  Hello\\n\\tWorld!  ")
        "Hello World!"
    """
    if not text:
        return ""

    # Convert to string if not already
    text = str(text)

    # Normalize unicode characters
    text = unicodedata.normalize('NFKD', text)

    # Remove extra whitespace and normalize spaces
    text = re.sub(r'\s+', ' ', text.strip())

    # Remove common unwanted characters
    text = text.replace('\u00a0', ' ')  # Non-breaking space
    text = text.replace('\u200b', '')   # Zero-width space
    text = text.replace('\ufeff', '')   # Byte order mark

    return text.strip()


def normalize_brand_name(brand_name: str) -> str:
    """
    Normalize car brand names for consistency.

    This function standardizes various representations of car brand names
    to ensure consistency in the database and improve matching accuracy.

    Args:
        brand_name (str): The brand name to normalize

    Returns:
        str: Normalized brand name

    Example:
        >>> normalize_brand_name("mercedes benz")
        "Mercedes-Benz"
    """
    if not brand_name:
        return ""

    # Clean the text first
    brand_name = clean_text(brand_name)

    # Define brand name mappings for standardization
    brand_mappings = {
        # Mercedes variations
        'mercedes': 'Mercedes-Benz',
        'mercedes benz': 'Mercedes-Benz',
        'mercedes-benz': 'Mercedes-Benz',
        'merc': 'Mercedes-Benz',

        # BMW variations
        'bmw': 'BMW',
        'b.m.w': 'BMW',
        'b m w': 'BMW',

        # Volkswagen variations
        'volkswagen': 'Volkswagen',
        'vw': 'Volkswagen',
        'v.w': 'Volkswagen',

        # Land Rover variations
        'land rover': 'Land Rover',
        'landrover': 'Land Rover',
        'land-rover': 'Land Rover',

        # Range Rover (should stay as is, not converted to Land Rover)
        'range rover': 'Range Rover',
        'rangerover': 'Range Rover',

        # Jaguar Land Rover
        'jaguar land rover': 'Jaguar Land Rover',

        # Other common variations
        'jeep': 'Jeep',
        'ford': 'Ford',
        'toyota': 'Toyota',
        'honda': 'Honda',
        'nissan': 'Nissan',
        'hyundai': 'Hyundai',
        'kia': 'Kia',
        'audi': 'Audi',
        'porsche': 'Porsche',
        'lexus': 'Lexus',
        'infiniti': 'Infiniti',
        'acura': 'Acura',
        'chevrolet': 'Chevrolet',
        'chevy': 'Chevrolet',
        'gmc': 'GMC',
        'cadillac': 'Cadillac',
        'buick': 'Buick',
        'dodge': 'Dodge',
        'chrysler': 'Chrysler',
        'ram': 'RAM',
        'fiat': 'FIAT',
        'alfa romeo': 'Alfa Romeo',
        'maserati': 'Maserati',
        'ferrari': 'Ferrari',
        'lamborghini': 'Lamborghini',
        'bentley': 'Bentley',
        'rolls royce': 'Rolls-Royce',
        'rolls-royce': 'Rolls-Royce',
        'mclaren': 'McLaren',
        'aston martin': 'Aston Martin',
        'jaguar': 'Jaguar',
        'mini': 'MINI',
        'smart': 'Smart',
        'tesla': 'Tesla',
        'peugeot': 'Peugeot',
        'citroën': 'Citroën',
        'citroen': 'Citroën',
        'renault': 'Renault',
        'skoda': 'Škoda',
        'seat': 'SEAT',
        'volvo': 'Volvo',
        'saab': 'Saab',
        'subaru': 'Subaru',
        'mazda': 'Mazda',
        'mitsubishi': 'Mitsubishi',
        'suzuki': 'Suzuki',
        'isuzu': 'Isuzu',
        'daewoo': 'Daewoo',
        'ssangyong': 'SsangYong',
        'tata': 'Tata',
        'mahindra': 'Mahindra',
        'geely': 'Geely',
        'byd': 'BYD',
        'mg': 'MG',
        'great wall': 'Great Wall',
        'haval': 'Haval',
        'chery': 'Chery',
        'dongfeng': 'Dongfeng',
        'jac': 'JAC',
        'lifan': 'Lifan'
    }

    # Normalize to lowercase for lookup
    brand_lower = brand_name.lower().strip()

    # Convert MERCEDES-BENZ style to mercedes-benz for lookup
    if not brand_lower in brand_mappings and '-' in brand_lower:
        brand_lower = brand_lower.replace('-', ' ')

    # Return mapped brand name or title case version if no mapping exists
    return brand_mappings.get(brand_lower, brand_name.title())
#TODO: not a useful util mostly hard-coded



# API UTILITY FUNCTIONS

def format_currency(amount, currency='OMR'):
    """
    Format currency amount with symbol.

    Args:
        amount: Decimal or float amount
        currency: Currency code (default: OMR)

    Returns:
        str: Formatted currency string

    Example:
        >>> format_currency(15000, 'OMR')
        'OMR 15,000.00'
    """
    if amount is None:
        return None

    currency_symbols = {
        'OMR': 'OMR',
        'USD': '$',
        'EUR': '€',
        'GBP': '£',
        'AED': 'AED'
    }

    symbol = currency_symbols.get(currency, currency)

    try:
        # Format with thousands separator
        formatted_amount = f"{float(amount):,.2f}"
        return f"{symbol} {formatted_amount}"
    except (ValueError, TypeError):
        return f"{symbol} {amount}"


def calculate_price_change(current_price, previous_price):
    """
    Calculate price change percentage.

    Args:
        current_price: Current price
        previous_price: Previous price

    Returns:
        dict: Price change information with amount and percentage

    Example:
        >>> calculate_price_change(15000, 16000)
        {'amount': -1000, 'percentage': -6.25, 'direction': 'down'}
    """
    if not current_price or not previous_price or previous_price == 0:
        return None

    try:
        amount_change = float(current_price) - float(previous_price)
        percentage_change = (amount_change / float(previous_price)) * 100

        return {
            'amount': round(amount_change, 2),
            'percentage': round(percentage_change, 2),
            'direction': 'up' if amount_change > 0 else 'down' if amount_change < 0 else 'stable'
        }
    except (ValueError, TypeError, ZeroDivisionError):
        return None


def extract_numeric_value(text: str) -> Optional[float]:
    """
    Extract numeric value from text containing numbers.

    This function extracts the first numeric value found in a string,
    handling common formatting like commas, currency symbols, and units.

    Args:
        text (str): Text containing numeric value

    Returns:
        Optional[float]: Extracted numeric value or None if not found

    Example:
        >>> extract_numeric_value("Price: $12,500.00")
        12500.0
    """
    if not text:
        return None

    # Remove common currency symbols and units
    text = str(text).replace(',', '').replace('$', '').replace('€', '').replace('£', '')
    text = text.replace('OMR', '').replace('AED', '').replace('USD', '').replace('EUR', '')
    text = text.replace('km', '').replace('miles', '').replace('mi', '')

    # Extract first numeric value (including decimals)
    match = re.search(r'(\d+(?:\.\d+)?)', text)

    if match:
        try:
            return float(match.group(1))
        except ValueError:
            pass

    return None


def slugify_text(text: str, max_length: int = 50) -> str:
    """
    Convert text to a URL-friendly slug.

    This function creates URL-safe slugs from text by removing special
    characters, converting to lowercase, and replacing spaces with hyphens.

    Args:
        text (str): Text to convert to slug
        max_length (int): Maximum length of the resulting slug

    Returns:
        str: URL-friendly slug

    Example:
        >>> slugify_text("Mercedes-Benz C-Class 2023")
        "mercedes-benz-c-class-2023"
    """
    if not text:
        return ""

    # Clean and normalize the text
    text = clean_text(text)

    # Convert to lowercase
    text = text.lower()

    # Replace spaces and special characters with hyphens
    text = re.sub(r'[^\w\s-]', '', text)  # Remove special chars except word chars, spaces, hyphens
    text = re.sub(r'[-\s]+', '-', text)   # Replace spaces and multiple hyphens with single hyphen

    # Remove leading/trailing hyphens
    text = text.strip('-')

    # Truncate to max length
    if len(text) > max_length:
        text = text[:max_length].rstrip('-')

    return text


# =============================================================================
# RANDOM GENERATION UTILITIES
# =============================================================================

def get_random_user_agent() -> str:
    """
    Get a random user agent string for web scraping.

    This function returns a random user agent from a predefined list
    to help avoid detection and blocking by websites.

    Returns:
        str: Random user agent string
    """
    user_agents = getattr(settings, 'SCRAPING_CONFIG', {}).get('USER_AGENTS', [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:109.0) Gecko/20100101 Firefox/121.0'
    ])

    return random.choice(user_agents)


def get_random_delay(min_seconds: float = 1.0, max_seconds: float = 3.0) -> float:
    """
    Generate a random delay for rate limiting purposes.

    This function generates a random delay between min and max seconds
    to help avoid rate limiting and make scraping behavior more human-like.

    Args:
        min_seconds (float): Minimum delay in seconds
        max_seconds (float): Maximum delay in seconds

    Returns:
        float: Random delay in seconds
    """
    return random.uniform(min_seconds, max_seconds)


def generate_hash(data: str, algorithm: str = 'md5') -> str:
    """
    Generate a hash for the given data.

    This function creates a hash of the input data using the specified
    algorithm. Useful for creating unique identifiers and detecting duplicates.

    Args:
        data (str): Data to hash
        algorithm (str): Hash algorithm ('md5', 'sha1', 'sha256')

    Returns:
        str: Hexadecimal hash string

    Example:
        >>> generate_hash("test data")
        "eb733a00c0c9d336e65691a37ab54293"
    """
    if not data:
        return ""

    # Convert to bytes if string
    if isinstance(data, str):
        data = data.encode('utf-8')

    # Generate hash based on algorithm
    if algorithm.lower() == 'md5':
        return hashlib.md5(data).hexdigest()
    elif algorithm.lower() == 'sha1':
        return hashlib.sha1(data).hexdigest()
    elif algorithm.lower() == 'sha256':
        return hashlib.sha256(data).hexdigest()
    else:
        raise ValueError(f"Unsupported hash algorithm: {algorithm}")


# =============================================================================
# DATA CONVERSION UTILITIES
# =============================================================================

def safe_int_conversion(value: Any, default: Optional[int] = None) -> Optional[int]:
    """
    Safely convert a value to integer.

    This function attempts to convert various data types to integer,
    handling common edge cases and returning a default value on failure.

    Args:
        value: Value to convert to integer
        default: Default value to return if conversion fails

    Returns:
        Optional[int]: Converted integer or default value

    Example:
        >>> safe_int_conversion("123")
        123
        >>> safe_int_conversion("invalid", 0)
        0
    """
    if value is None:
        return default

    try:
        # Handle string with commas
        if isinstance(value, str):
            value = value.replace(',', '').strip()
            if not value:
                return default

        # Convert to float first to handle decimal strings, then to int
        return int(float(value))
    except (ValueError, TypeError):
        return default


def safe_float_conversion(value: Any, default: Optional[float] = None) -> Optional[float]:
    """
    Safely convert a value to float.

    This function attempts to convert various data types to float,
    handling common edge cases and returning a default value on failure.

    Args:
        value: Value to convert to float
        default: Default value to return if conversion fails

    Returns:
        Optional[float]: Converted float or default value

    Example:
        >>> safe_float_conversion("123.45")
        123.45
        >>> safe_float_conversion("invalid", 0.0)
        0.0
    """
    if value is None:
        return default

    try:
        # Handle string with commas
        if isinstance(value, str):
            value = value.replace(',', '').strip()
            if not value:
                return default

        return float(value)
    except (ValueError, TypeError):
        return default


def parse_year_from_text(text: str) -> Optional[int]:
    """
    Extract year from text string.

    This function finds and extracts a valid year (1950-2030) from text,
    which is useful for parsing car manufacturing years from descriptions.

    Args:
        text (str): Text containing year information

    Returns:
        Optional[int]: Extracted year or None if not found

    Example:
        >>> parse_year_from_text("Mercedes C-Class 2023 Model")
        2023
    """
    if not text:
        return None

    # Find all 4-digit numbers that could be years
    year_matches = re.findall(r'\b(19[5-9]\d|20[0-3]\d)\b', str(text))

    if year_matches:
        # Return the last year found (often most relevant)
        return int(year_matches[-1])

    return None


# =============================================================================
# DATE/TIME UTILITIES
# =============================================================================

def parse_relative_time(time_text: str) -> Optional[datetime]:
    """
    Parse relative time expressions to datetime objects.

    This function converts relative time expressions like "2 hours ago",
    "yesterday", "1 week ago" into actual datetime objects.

    Args:
        time_text (str): Relative time expression

    Returns:
        Optional[datetime]: Parsed datetime or None if unable to parse

    Example:
        >>> parse_relative_time("2 hours ago")
        datetime(2024, 1, 15, 10, 0, 0)  # 2 hours before current time
    """
    if not time_text:
        return None

    time_text = time_text.lower().strip()
    now = timezone.now()

    # Handle "just now" or "now"
    if any(phrase in time_text for phrase in ['just now', 'now', 'recently']):
        return now

    # Extract number and unit
    time_pattern = r'(\d+)?\s*(minute|hour|day|week|month|year)s?\s*ago'
    match = re.search(time_pattern, time_text)

    if match:
        number_str, unit = match.groups()
        number = int(number_str) if number_str else 1

        if 'minute' in unit:
            return now - timedelta(minutes=number)
        elif 'hour' in unit:
            return now - timedelta(hours=number)
        elif 'day' in unit:
            return now - timedelta(days=number)
        elif 'week' in unit:
            return now - timedelta(weeks=number)
        elif 'month' in unit:
            return now - timedelta(days=number * 30)  # Approximate
        elif 'year' in unit:
            return now - timedelta(days=number * 365)  # Approximate

    # Handle specific cases
    if 'yesterday' in time_text:
        return now - timedelta(days=1)
    elif 'today' in time_text:
        return now
    elif 'last week' in time_text:
        return now - timedelta(weeks=1)
    elif 'last month' in time_text:
        return now - timedelta(days=30)

    return None


def format_duration(seconds: float) -> str:
    """
    Format duration in seconds to human-readable string.

    This function converts a duration in seconds to a readable format
    like "2h 30m 15s" or "45 minutes".

    Args:
        seconds (float): Duration in seconds

    Returns:
        str: Human-readable duration string

    Example:
        >>> format_duration(3665)
        "1h 1m 5s"
    """
    if seconds < 60:
        return f"{seconds:.1f}s"

    minutes = int(seconds // 60)
    remaining_seconds = int(seconds % 60)

    if minutes < 60:
        if remaining_seconds > 0:
            return f"{minutes}m {remaining_seconds}s"
        return f"{minutes}m"

    hours = minutes // 60
    remaining_minutes = minutes % 60

    parts = [f"{hours}h"]
    if remaining_minutes > 0:
        parts.append(f"{remaining_minutes}m")
    if remaining_seconds > 0:
        parts.append(f"{remaining_seconds}s")

    return " ".join(parts)


# =============================================================================
# NETWORK UTILITIES
# =============================================================================

def build_absolute_url(base_url: str, relative_url: str) -> str:
    """
    Build absolute URL from base URL and relative URL.

    This function safely combines base and relative URLs to create
    absolute URLs, handling various edge cases in URL construction.

    Args:
        base_url (str): Base URL (e.g., "https://example.com")
        relative_url (str): Relative URL (e.g., "/path/to/page")

    Returns:
        str: Absolute URL

    Example:
        >>> build_absolute_url("https://example.com", "/cars/123")
        "https://example.com/cars/123"
    """
    if not base_url or not relative_url:
        return relative_url or base_url or ""

    # If relative_url is already absolute, return it
    if relative_url.startswith(('http://', 'https://')):
        return relative_url

    return urljoin(base_url, relative_url)


def extract_domain(url: str) -> Optional[str]:
    """
    Extract domain name from URL.

    This function extracts the domain name from a full URL,
    useful for identifying the source of scraped data.

    Args:
        url (str): Full URL

    Returns:
        Optional[str]: Domain name or None if invalid URL

    Example:
        >>> extract_domain("https://www.example.com/path/to/page")
        "www.example.com"
    """
    if not url:
        return None

    try:
        parsed = urlparse(url)
        return parsed.netloc
    except Exception:
        return None

def validate_price_range(price: Union[int, float], min_price: Union[int, float] = 100, max_price: Union[int, float] = 500000) -> bool:
    """Validate if price is within acceptable range."""
    try:
        price_float = float(price)
        return min_price <= price_float <= max_price
    except (ValueError, TypeError):
        return False


def validate_year_range(year: Union[int, str], min_year: int = 1950, max_year: int = 2030) -> bool:
    """Validate if year is within acceptable range."""
    try:
        year_int = int(year)
        return min_year <= year_int <= max_year
    except (ValueError, TypeError):
        return False


def validate_mileage(mileage: Union[int, float], max_mileage: Union[int, float] = 1000000) -> bool:
    """Validate if mileage is within acceptable range."""
    try:
        mileage_float = float(mileage)
        return 0 <= mileage_float <= max_mileage
    except (ValueError, TypeError):
        return False

def is_valid_url(url: str) -> bool:
    """
    Check if a URL is valid.

    This function validates whether a string is a properly formatted URL
    with a valid scheme and domain.

    Args:
        url (str): URL to validate

    Returns:
        bool: True if URL is valid, False otherwise

    Example:
        >>> is_valid_url("https://example.com")
        True
        >>> is_valid_url("not-a-url")
        False
    """
    if not url or not isinstance(url, str):
        return False

    try:
        parsed = urlparse(url)
        return bool(parsed.scheme and parsed.netloc)
    except Exception:
        return False


# =============================================================================
# VALIDATION UTILITIES
# =============================================================================

def validate_price_range(price: float, min_price: float = 100, max_price: float = 500000) -> bool:
    """
    Validate if a price is within reasonable range.

    This function checks if a car price falls within expected bounds
    to help filter out obviously incorrect data.

    Args:
        price (float): Price to validate
        min_price (float): Minimum acceptable price
        max_price (float): Maximum acceptable price

    Returns:
        bool: True if price is valid, False otherwise
    """
    if not isinstance(price, (int, float)):
        return False

    return min_price <= price <= max_price


def validate_year_range(year: int, min_year: int = 1950, max_year: Optional[int] = None) -> bool:
    """
    Validate if a year is within reasonable range.

    This function checks if a car year falls within expected bounds
    to help filter out obviously incorrect data.

    Args:
        year (int): Year to validate
        min_year (int): Minimum acceptable year
        max_year (Optional[int]): Maximum acceptable year (default: current year + 1)

    Returns:
        bool: True if year is valid, False otherwise
    """
    if not isinstance(year, int):
        return False

    if max_year is None:
        max_year = timezone.now().year + 1

    return min_year <= year <= max_year


def validate_mileage(mileage: float, max_mileage: float = 1000000) -> bool:
    """
    Validate if mileage is within reasonable range.

    This function checks if car mileage falls within expected bounds
    to help filter out obviously incorrect data.

    Args:
        mileage (float): Mileage to validate
        max_mileage (float): Maximum acceptable mileage

    Returns:
        bool: True if mileage is valid, False otherwise
    """
    if not isinstance(mileage, (int, float)):
        return False

    return 0 <= mileage <= max_mileage


# =============================================================================
# FILE AND PATH UTILITIES
# =============================================================================

def ensure_directory_exists(directory_path: str) -> bool:
    """
    Ensure that a directory exists, creating it if necessary.

    This function creates a directory and any necessary parent directories
    if they don't already exist.

    Args:
        directory_path (str): Path to the directory

    Returns:
        bool: True if directory exists or was created successfully
    """
    import os

    try:
        os.makedirs(directory_path, exist_ok=True)
        return True
    except Exception:
        return False


def get_file_extension(filename: str) -> str:
    """
    Get file extension from filename.

    Args:
        filename (str): Name of the file

    Returns:
        str: File extension (without dot) or empty string

    Example:
        >>> get_file_extension("image.jpg")
        "jpg"
    """
    if not filename or '.' not in filename:
        return ""

    return filename.split('.')[-1].lower()


# =============================================================================
# RETRY UTILITIES
# =============================================================================

def retry_with_backoff(func, max_retries: int = 3, base_delay: float = 1.0, max_delay: float = 60.0):
    """
    Retry a function with exponential backoff.

    This function implements a retry mechanism with exponential backoff
    for handling temporary failures in network operations or other
    unreliable operations.

    Args:
        func: Function to retry
        max_retries (int): Maximum number of retry attempts
        base_delay (float): Initial delay between retries
        max_delay (float): Maximum delay between retries

    Returns:
        Any: Result of the function call

    Raises:
        Exception: Last exception if all retries fail
    """
    last_exception = None

    for attempt in range(max_retries + 1):
        try:
            return func()
        except Exception as e:
            last_exception = e

            if attempt == max_retries:
                break

            # Calculate delay with exponential backoff
            delay = min(base_delay * (2 ** attempt), max_delay)
            time.sleep(delay)

    # Re-raise the last exception if all retries failed
    raise last_exception


# =============================================================================
# ADDITIONAL EXTRACTION UTILITIES
# =============================================================================

def extract_number(text: str) -> Optional[float]:
    """
    Extract numeric value from text string.

    This function finds and extracts numeric values from text,
    handling various formats like "1,234.56", "1234", "$1,234", etc.

    Args:
        text (str): Text containing numeric value

    Returns:
        Optional[float]: Extracted number or None if not found

    Example:
        >>> extract_number("Price: $1,234.56")
        1234.56
        >>> extract_number("123 km")
        123.0
    """
    if not text:
        return None

    # Remove common non-numeric characters but keep digits, dots, and commas
    cleaned = re.sub(r'[^\d.,]', '', str(text))

    if not cleaned:
        return None

    # Handle comma as thousand separator and dot as decimal
    if ',' in cleaned and '.' in cleaned:
        # Format like "1,234.56"
        parts = cleaned.split('.')
        if len(parts) == 2:
            integer_part = parts[0].replace(',', '')
            decimal_part = parts[1]
            cleaned = f"{integer_part}.{decimal_part}"
    elif ',' in cleaned:
        # Could be "1,234" (thousands) or "1,23" (European decimal)
        if len(cleaned.split(',')[-1]) <= 2:
            # Likely European decimal format
            cleaned = cleaned.replace(',', '.')
        else:
            # Likely thousands separator
            cleaned = cleaned.replace(',', '')

    try:
        return float(cleaned)
    except ValueError:
        return None


def extract_year(text: str) -> Optional[int]:
    """
    Alias for parse_year_from_text for backward compatibility.

    Args:
        text (str): Text containing year information

    Returns:
        Optional[int]: Extracted year or None if not found
    """
    return parse_year_from_text(text)


# =============================================================================
# PHONE NUMBER UTILITIES
# =============================================================================

def normalize_phone_number(phone_text: str, country_code: str = 'OM') -> Optional[str]:
    """
    Normalize phone number to standard format.

    This function cleans and formats phone numbers according to regional
    patterns, particularly for Oman and Gulf countries.

    Args:
        phone_text (str): Raw phone number text
        country_code (str): Country code (default: OM for Oman)

    Returns:
        Optional[str]: Formatted phone number or None if invalid

    Example:
        >>> normalize_phone_number("96899123456")
        "+968 99 123 456"
        >>> normalize_phone_number("99123456", "OM")
        "+968 99 123 456"
    """
    if not phone_text:
        return None

    # Remove all non-digit characters except +
    cleaned = re.sub(r'[^\d+]', '', str(phone_text))

    if not cleaned:
        return None

    # Handle Oman phone numbers
    if country_code == 'OM':
        # Remove leading + if present
        if cleaned.startswith('+'):
            cleaned = cleaned[1:]

        # Add country code if missing
        if not cleaned.startswith('968'):
            if len(cleaned) == 8:  # Local format
                cleaned = '968' + cleaned
            elif cleaned.startswith('00968'):
                cleaned = cleaned[2:]  # Remove 00 prefix

        # Validate length (should be 11 digits: 968 + 8 digits)
        if len(cleaned) == 11 and cleaned.startswith('968'):
            # Format as +968 XX XXX XXX
            return f"+{cleaned[:3]} {cleaned[3:5]} {cleaned[5:8]} {cleaned[8:]}"

    # For other countries, basic cleaning
    if len(cleaned) >= 7:  # Minimum viable phone number length
        if cleaned.startswith('+'):
            return cleaned
        else:
            return '+' + cleaned

    return None


# =============================================================================
# BRAND NORMALIZATION UTILITIES
# =============================================================================

class BrandMapper:
    """
    Utility class for normalizing brand names to canonical forms.
    
    This prevents duplicate brand entries like 'mercedes', 'mercedes benz', 
    and 'mercedes-benz' from being created separately.
    """
    
    # Canonical brand name mapping
    BRAND_MAPPING = {
        # Mercedes-Benz variations
        'mercedes': 'mercedes-benz',
        'mercedes benz': 'mercedes-benz',
        'mercedes-benz': 'mercedes-benz',
        'mercedesbenz': 'mercedes-benz',
        
        # Land Rover variations
        'land': 'land-rover',
        'land rover': 'land-rover',
        'land-rover': 'land-rover',
        'landrover': 'land-rover',
        
        # Range Rover (it's a Land Rover model, not a separate brand)
        'range rover': 'land-rover',
        'range-rover': 'land-rover',
        'rangerover': 'land-rover',
        
        # BMW variations
        'bmw': 'bmw',
        'b m w': 'bmw',
        'b.m.w': 'bmw',
        'b.m.w.': 'bmw',
        
        # Volkswagen variations
        'volkswagen': 'volkswagen',
        'vw': 'volkswagen',
        'volks wagen': 'volkswagen',
        
        # Chevrolet variations
        'chevrolet': 'chevrolet',
        'chevy': 'chevrolet',
        
        # GMC variations
        'gmc': 'gmc',
        'g m c': 'gmc',
        'g.m.c': 'gmc',
        
        # Mitsubishi variations
        'mitsubishi': 'mitsubishi',
        'mitsubushi': 'mitsubishi',
        
        # Jaguar variations
        'jaguar': 'jaguar',
        'jag': 'jaguar',
        
        # Alfa Romeo variations
        'alfa romeo': 'alfa-romeo',
        'alfa-romeo': 'alfa-romeo',
        'alfaromeo': 'alfa-romeo',
        
        # Aston Martin variations
        'aston martin': 'aston-martin',
        'aston-martin': 'aston-martin',
        'astonmartin': 'aston-martin',
        
        # Rolls Royce variations
        'rolls royce': 'rolls-royce',
        'rolls-royce': 'rolls-royce',
        'rollsroyce': 'rolls-royce',
    }
    
    @staticmethod
    def normalize(brand_name: str) -> str:
        """Normalize a brand name to a consistent format."""
        if brand_name is None:
            raise ValueError("Brand name cannot be None")
        
        if not brand_name or not brand_name.strip():
            return ""
        
        # Convert to lowercase and strip
        normalized = brand_name.lower().strip()
        
        # Replace multiple spaces with single space
        normalized = re.sub(r'\s+', ' ', normalized)
        
        # Replace spaces with hyphens
        normalized = normalized.replace(' ', '-')
        
        # Remove any special characters except hyphens
        normalized = re.sub(r'[^a-z0-9\-]', '', normalized)
        
        # Remove multiple consecutive hyphens
        normalized = re.sub(r'-+', '-', normalized)
        
        # Remove leading/trailing hyphens
        normalized = normalized.strip('-')
        
        return normalized
    
    @staticmethod
    def get_canonical_name(brand_name: str) -> str:
        """Get the canonical brand name for any variation."""
        if not brand_name or not brand_name.strip():
            return ""
        
        # First normalize the input
        normalized = BrandMapper.normalize(brand_name)
        
        # Check if we have a canonical mapping
        canonical = BrandMapper.BRAND_MAPPING.get(normalized, normalized)
        
        return canonical
