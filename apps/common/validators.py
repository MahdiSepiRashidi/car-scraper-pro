"""
Data validation utilities for the Car Scraper Pro application.

This module provides comprehensive validation functions for car data extracted
from various platforms. It ensures data quality and consistency before saving
to the database, helping to maintain high-quality datasets.

Validation Categories:
    - Car Data Validation: Comprehensive validation for car records
    - Field-Specific Validation: Individual field validation functions
    - Business Logic Validation: Domain-specific validation rules
    - Data Quality Metrics: Functions to assess overall data quality
"""

import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from django.utils import timezone

from .utils import (clean_text, is_valid_url, safe_float_conversion,
                    safe_int_conversion, validate_mileage,
                    validate_price_range, validate_year_range)


class ValidationResult:
    """
    Container for validation results.

    This class holds the results of validation operations, including
    whether validation passed and any error messages or warnings.

    Attributes:
        is_valid (bool): Whether validation passed
        errors (List[str]): List of validation error messages
        warnings (List[str]): List of validation warning messages
        cleaned_data (Dict): Cleaned and normalized data
    """

    def __init__(self):
        """Initialize empty validation result."""
        self.is_valid = True
        self.errors = []
        self.warnings = []
        self.cleaned_data = {}

    def add_error(self, message: str):
        """Add an error message and mark validation as failed."""
        self.errors.append(message)
        self.is_valid = False

    def add_warning(self, message: str):
        """Add a warning message (doesn't affect validation status)."""
        self.warnings.append(message)

    def __str__(self):
        """Return string representation of validation result."""
        status = "VALID" if self.is_valid else "INVALID"
        return f"ValidationResult({status}, {len(self.errors)} errors, {len(self.warnings)} warnings)"


class CarDataValidator:
    """
    Comprehensive validator for car data extracted from web scraping.

    This class provides complete validation for car records, including
    individual field validation, cross-field validation, and business
    logic validation. It ensures data quality and consistency.

    Attributes:
        required_fields (List[str]): Fields that must be present
        numeric_fields (List[str]): Fields that should be numeric
        text_fields (List[str]): Fields that should be text
    """

    # Define field categories for validation
    REQUIRED_FIELDS = ['title', 'platform', 'listing_url']
    URL_FIELDS = ['listing_url', 'main_image']
    MAX_MILEAGE = 10000000

    NUMERIC_FIELDS = ['price', 'year', 'mileage', 'kilometers']

    TEXT_FIELDS = [
        'title', 'description', 'brand', 'model', 'color',
        'fuel_type', 'transmission', 'condition', 'location'
    ]


    # Validation constraints
    MIN_PRICE = 100
    MAX_PRICE = 500000
    MIN_YEAR = 1950
    MAX_YEAR = timezone.now().year + 1

    # Valid enum values
    VALID_FUEL_TYPES = {
        'gasoline', 'petrol', 'diesel', 'electric', 'hybrid',
        'plugin-hybrid', 'cng', 'lpg', 'hydrogen', 'flex-fuel'
    }

    VALID_TRANSMISSIONS = {
        'manual', 'automatic', 'cvt', 'semi-automatic',
        'dual-clutch', 'tiptronic', 'sequential'
    }

    VALID_CONDITIONS = {
        'new', 'used', 'certified-pre-owned', 'damaged',
        'excellent', 'good', 'fair', 'poor'
    }

    VALID_BODY_TYPES = {
        'sedan', 'hatchback', 'suv', 'coupe', 'convertible',
        'wagon', 'pickup', 'van', 'minivan', 'crossover',
        'roadster', 'limousine', 'truck'
    }

    def __init__(self, strict_mode: bool = False):
        """
        Initialize the car data validator.

        Args:
            strict_mode (bool): Whether to use strict validation rules
        """
        self.strict_mode = strict_mode
        self.validation_result = ValidationResult()

    def validate(self, car_data: Dict[str, Any]) -> ValidationResult:
        """
        Perform comprehensive validation of car data.

        This method runs all validation checks and returns a comprehensive
        result indicating whether the data is valid and what issues were found.

        Args:
            car_data (Dict[str, Any]): Car data to validate

        Returns:
            ValidationResult: Comprehensive validation result
        """
        # Reset validation result
        self.validation_result = ValidationResult()

        # Clean and normalize data first
        cleaned_data = self._clean_data(car_data)
        self.validation_result.cleaned_data = cleaned_data

        # Run all validation checks
        self._validate_required_fields(cleaned_data)
        self._validate_field_types(cleaned_data)
        self._validate_field_formats(cleaned_data)
        self._validate_business_rules(cleaned_data)
        self._validate_cross_field_consistency(cleaned_data)

        return self.validation_result

    def _clean_data(self, car_data: Dict[str, Any]) -> Dict[str, Any]:
        cleaned = {}

        for key, value in car_data.items():
            if value is None:
                cleaned[key] = None
                continue

            # Clean text fields
            if key in self.TEXT_FIELDS and isinstance(value, str):
                cleaned_value = clean_text(value)
                cleaned[key] = cleaned_value if cleaned_value else None

            # Clean and convert numeric fields
            elif key in self.NUMERIC_FIELDS:
                if key in ['price', 'mileage', 'kilometers']:
                    numeric_value = safe_float_conversion(value)
                    if key == 'mileage' and numeric_value and numeric_value > self.MAX_MILEAGE:
                        cleaned[key] = None
                    else:
                        cleaned[key] = numeric_value
                else:
                    cleaned[key] = safe_int_conversion(value)

            # Clean URL fields
            elif key in self.URL_FIELDS and isinstance(value, str):
                cleaned_url = value.strip()
                cleaned[key] = cleaned_url if cleaned_url else None

            # Normalize fuel_type specifically
            elif key == 'fuel_type' and value:
                fuel_mapping = {
                    'gasoline': 'petrol',
                    'electric': 'electric',
                    'diesel': 'diesel',
                    'hybrid': 'hybrid',
                    'petrol': 'petrol'
                }
                cleaned[key] = fuel_mapping.get(value.lower(), 'petrol')

            else:
                cleaned[key] = value

        return cleaned

    def _validate_required_fields(self, car_data: Dict[str, Any]):
        """Validate that all required fields are present and non-empty."""
        for field in self.REQUIRED_FIELDS:
            if field not in car_data or not car_data[field]:
                self.validation_result.add_error(f"Required field '{field}' is missing or empty")

    def _validate_field_types(self, car_data: Dict[str, Any]):
        """Validate that fields have the correct data types."""
        # Validate numeric fields
        for field in self.NUMERIC_FIELDS:
            if field in car_data and car_data[field] is not None:
                value = car_data[field]
                if not isinstance(value, (int, float)):
                    self.validation_result.add_error(
                        f"Field '{field}' must be numeric, got {type(value).__name__}"
                    )

        # Validate text fields
        for field in self.TEXT_FIELDS:
            if field in car_data and car_data[field] is not None:
                value = car_data[field]
                if not isinstance(value, str):
                    self.validation_result.add_error(
                        f"Field '{field}' must be text, got {type(value).__name__}"
                    )

    def _validate_field_formats(self, car_data: Dict[str, Any]):
        """Validate the format of specific fields."""
        # Validate URLs
        for field in self.URL_FIELDS:
            if field in car_data and car_data[field]:
                url = car_data[field]
                if not is_valid_url(url):
                    self.validation_result.add_error(f"Field '{field}' is not a valid URL: {url}")

        # Validate price format
        if 'price' in car_data and car_data['price'] is not None:
            price = car_data['price']
            if not validate_price_range(price, self.MIN_PRICE, self.MAX_PRICE):
                self.validation_result.add_error(
                    f"Price {price} is outside valid range ({self.MIN_PRICE}-{self.MAX_PRICE})"
                )

        # Validate year format
        if 'year' in car_data and car_data['year'] is not None:
            year = car_data['year']
            if not validate_year_range(year, self.MIN_YEAR, self.MAX_YEAR):
                self.validation_result.add_error(
                    f"Year {year} is outside valid range ({self.MIN_YEAR}-{self.MAX_YEAR})"
                )

        # Validate mileage format
        for mileage_field in ['mileage']:
            if mileage_field in car_data and car_data[mileage_field] is not None:
                mileage = car_data[mileage_field]
                if not validate_mileage(mileage, self.MAX_MILEAGE):
                    self.validation_result.add_error(
                        f"{mileage_field.title()} {mileage} is outside valid range (0-{self.MAX_MILEAGE})"
                    )

        # Validate phone number format if present
        if 'phone_number' in car_data and car_data['phone_number']:
            phone = car_data['phone_number']
            if not self._is_valid_phone_number(phone):
                self.validation_result.add_warning(f"Phone number format may be invalid: {phone}")

    def _validate_business_rules(self, car_data: Dict[str, Any]):
        """Validate business logic and domain-specific rules."""
        # Validate fuel type values
        if 'fuel_type' in car_data and car_data['fuel_type']:
            fuel_type = car_data['fuel_type'].lower().replace(' ', '-')
            if fuel_type not in self.VALID_FUEL_TYPES:
                if self.strict_mode:
                    self.validation_result.add_error(f"Invalid fuel type: {car_data['fuel_type']}")
                else:
                    self.validation_result.add_warning(f"Uncommon fuel type: {car_data['fuel_type']}")

        # Validate transmission values
        if 'transmission' in car_data and car_data['transmission']:
            transmission = car_data['transmission'].lower().replace(' ', '-')
            if transmission not in self.VALID_TRANSMISSIONS:
                if self.strict_mode:
                    self.validation_result.add_error(f"Invalid transmission: {car_data['transmission']}")
                else:
                    self.validation_result.add_warning(f"Uncommon transmission: {car_data['transmission']}")

        # Validate condition values
        if 'condition' in car_data and car_data['condition']:
            condition = car_data['condition'].lower().replace(' ', '-')
            if condition not in self.VALID_CONDITIONS:
                if self.strict_mode:
                    self.validation_result.add_error(f"Invalid condition: {car_data['condition']}")
                else:
                    self.validation_result.add_warning(f"Uncommon condition: {car_data['condition']}")

        # Validate body type values
        if 'body_type' in car_data and car_data['body_type']:
            body_type = car_data['body_type'].lower().replace(' ', '-')
            if body_type not in self.VALID_BODY_TYPES:
                if self.strict_mode:
                    self.validation_result.add_error(f"Invalid body type: {car_data['body_type']}")
                else:
                    self.validation_result.add_warning(f"Uncommon body type: {car_data['body_type']}")

    def _validate_cross_field_consistency(self, car_data: Dict[str, Any]):
        """Validate consistency between related fields."""
        # Check price vs year consistency (newer cars should generally be more expensive)
        if ('price' in car_data and car_data['price'] and
            'year' in car_data and car_data['year']):

            price = car_data['price']
            year = car_data['year']
            current_year = timezone.now().year

            # Very rough price expectations based on age
            car_age = current_year - year

            if car_age < 5 and price < 1000:
                self.validation_result.add_warning(
                    f"Price {price} seems low for a {year} car (only {car_age} years old)"
                )
            elif car_age > 20 and price > 50000:
                self.validation_result.add_warning(
                    f"Price {price} seems high for a {year} car ({car_age} years old)"
                )

        # Check mileage vs year consistency
        if ('mileage' in car_data and car_data['mileage'] and
            'year' in car_data and car_data['year']):

            mileage = car_data['mileage']
            year = car_data['year']
            current_year = timezone.now().year
            car_age = current_year - year

            # Rough expectation: 10,000-15,000 km per year average
            expected_max_mileage = car_age * 20000  # Upper bound
            expected_min_mileage = max(0, car_age * 5000)  # Lower bound for occasional use

            if mileage > expected_max_mileage:
                self.validation_result.add_warning(
                    f"Mileage {mileage} km seems high for a {year} car ({car_age} years old)"
                )
            elif car_age > 5 and mileage < expected_min_mileage:
                self.validation_result.add_warning(
                    f"Mileage {mileage} km seems low for a {year} car ({car_age} years old)"
                )


    def _is_valid_phone_number(self, phone: str) -> bool:
        """
        Validate phone number format.

        This function checks if a phone number follows common formats,
        particularly for Oman and regional phone numbers.

        Args:
            phone (str): Phone number to validate

        Returns:
            bool: True if phone number format is valid
        """
        if not phone:
            return False

        # Remove common separators and spaces
        clean_phone = re.sub(r'[^\d+]', '', phone)

        # Check for Oman country code patterns
        oman_patterns = [
            r'^\+968\d{8}$',  # +968 followed by 8 digits
            r'^968\d{8}$',  # 968 followed by 8 digits
            r'^\d{8}$',  # 8 digits (local format)
            r'^\+\d{10,15}$',  # International format (10-15 digits with +)
        ]

        return any(re.match(pattern, clean_phone) for pattern in oman_patterns)

    def get_data_quality_score(self, car_data: Dict[str, Any]) -> float:
        """
        Calculate a data quality score from 0.0 to 1.0.

        This function assesses the overall quality of car data based on
        completeness, accuracy, and consistency of the information.

        Args:
            car_data (Dict[str, Any]): Car data to assess

        Returns:
            float: Quality score from 0.0 (poor) to 1.0 (excellent)
        """
        # Important fields for quality assessment
        important_fields = [
            'title', 'brand', 'model', 'year', 'price', 'mileage',
            'fuel_type', 'transmission', 'condition', 'location'
        ]

        # Calculate completeness score
        present_fields = sum(1 for field in important_fields
                           if field in car_data and car_data[field])
        completeness_score = present_fields / len(important_fields)

        # Calculate accuracy score based on validation
        validation_result = self.validate(car_data)
        accuracy_penalty = len(validation_result.errors) * 0.1
        accuracy_score = max(0.0, 1.0 - accuracy_penalty)

        # Calculate consistency score based on warnings
        consistency_penalty = len(validation_result.warnings) * 0.05
        consistency_score = max(0.0, 1.0 - consistency_penalty)

        # Weighted average of scores
        quality_score = (
            completeness_score * 0.5 +      # 50% weight on completeness
            accuracy_score * 0.3 +          # 30% weight on accuracy
            consistency_score * 0.2         # 20% weight on consistency
        )

        return round(quality_score, 2)

    def get_errors(self) -> List[str]:
        """Get list of validation errors from last validation."""
        return self.validation_result.errors.copy()

    def get_warnings(self) -> List[str]:
        """Get list of validation warnings from last validation."""
        return self.validation_result.warnings.copy()


# =============================================================================
# STANDALONE VALIDATION FUNCTIONS
# =============================================================================

def validate_car_title(title: str) -> Tuple[bool, str]:
    """
    Validate car title for completeness and format.

    Args:
        title (str): Car title to validate

    Returns:
        Tuple[bool, str]: (is_valid, error_message)
    """
    if not title or not isinstance(title, str):
        return False, "Title is required and must be text"

    title = clean_text(title)

    if len(title) < 10:
        return False, "Title is too short (minimum 10 characters)"

    if len(title) > 200:
        return False, "Title is too long (maximum 200 characters)"

    # Check if title contains basic car information
    if not re.search(r'\b(19|20)\d{2}\b', title):  # Year
        return False, "Title should contain a year"

    return True, ""


def validate_car_description(description: str) -> Tuple[bool, str]:
    """
    Validate car description for quality and length.

    Args:
        description (str): Car description to validate

    Returns:
        Tuple[bool, str]: (is_valid, error_message)
    """
    if not description:
        return True, ""  # Description is optional

    if not isinstance(description, str):
        return False, "Description must be text"

    description = clean_text(description)

    if len(description) > 5000:
        return False, "Description is too long (maximum 5000 characters)"

    # Check for spam-like content
    spam_indicators = [
        r'(call|phone|contact).{0,20}(now|today|immediately)',
        r'(best|lowest|cheapest).{0,20}(price|deal|offer)',
        r'(whatsapp|telegram|viber).{0,20}\d',
        r'\b(urgent|asap|quick).{0,20}(sale|sell)\b'
    ]

    spam_count = sum(1 for pattern in spam_indicators
                    if re.search(pattern, description.lower()))

    if spam_count >= 2:
        return False, "Description appears to be spam-like"

    return True, ""


def validate_brand_model_consistency(brand: str, model: str) -> Tuple[bool, str]:
    """
    Validate that brand and model are consistent with each other.

    Args:
        brand (str): Car brand
        model (str): Car model

    Returns:
        Tuple[bool, str]: (is_valid, error_message)
    """
    if not brand or not model:
        return True, ""  # Skip if either is missing

    brand = clean_text(brand).lower()
    model = clean_text(model).lower()

    # Known brand-model inconsistencies to catch
    inconsistencies = {
        'toyota': ['camry', 'corolla', 'prius', 'rav4', 'highlander'],
        'honda': ['civic', 'accord', 'cr-v', 'pilot', 'fit'],
        'nissan': ['altima', 'sentra', 'rogue', 'pathfinder', 'maxima'],
        'mercedes-benz': ['c-class', 'e-class', 's-class', 'glc', 'gle'],
        'bmw': ['3 series', '5 series', '7 series', 'x3', 'x5'],
        'audi': ['a3', 'a4', 'a6', 'q3', 'q5', 'q7'],
        'lexus': ['es', 'is', 'ls', 'rx', 'gx'],
        'ford': ['focus', 'fusion', 'escape', 'explorer', 'f-150'],
        'chevrolet': ['cruze', 'malibu', 'equinox', 'traverse', 'silverado']
    }

    # Check if brand has known models and current model doesn't match
    if brand in inconsistencies:
        known_models = inconsistencies[brand]
        if not any(known_model in model for known_model in known_models):
            # This is just a warning, not an error, as there might be newer models
            return True, f"Model '{model}' is not commonly associated with brand '{brand}'"

    return True, ""


def validate_platform_data_completeness(platform: str, car_data: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """
    Validate data completeness based on platform capabilities.

    Different platforms provide different levels of data completeness.
    This function validates that expected data is present for each platform.

    Args:
        platform (str): Source platform name
        car_data (Dict[str, Any]): Car data to validate

    Returns:
        Tuple[bool, List[str]]: (is_complete, list_of_missing_fields)
    """
    # Define expected fields per platform based on their data availability
    platform_expectations = {
        'dubizzle': [
            'title', 'brand', 'model', 'year', 'price', 'mileage',
            'fuel_type', 'transmission', 'color', 'condition', 'location'
        ],
        'opensooq': [
            'title', 'brand', 'model', 'year', 'price', 'mileage',
            'fuel_type', 'location'
        ],
        'sooqcars': [
            'title', 'brand', 'model', 'year', 'price', 'phone_number'
        ]
    }

    platform_lower = platform.lower()
    expected_fields = platform_expectations.get(platform_lower, [])

    missing_fields = []
    for field in expected_fields:
        if field not in car_data or not car_data[field]:
            missing_fields.append(field)

    # Consider complete if 80% of expected fields are present
    completeness_ratio = (len(expected_fields) - len(missing_fields)) / len(expected_fields)
    is_complete = completeness_ratio >= 0.8

    return is_complete, missing_fields


def create_data_quality_report(car_data_list: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Create a comprehensive data quality report for a list of car records.

    This function analyzes multiple car records and provides statistics
    about data quality, completeness, and common issues.

    Args:
        car_data_list (List[Dict[str, Any]]): List of car data records

    Returns:
        Dict[str, Any]: Comprehensive data quality report
    """
    if not car_data_list:
        return {'error': 'No data provided for quality analysis'}

    validator = CarDataValidator()

    # Initialize counters
    total_records = len(car_data_list)
    valid_records = 0
    total_errors = 0
    total_warnings = 0
    quality_scores = []
    field_completeness = {}

    # Analyze each record
    for car_data in car_data_list:
        result = validator.validate(car_data)

        if result.is_valid:
            valid_records += 1

        total_errors += len(result.errors)
        total_warnings += len(result.warnings)

        # Calculate quality score
        quality_score = validator.get_data_quality_score(car_data)
        quality_scores.append(quality_score)

        # Track field completeness
        for field in validator.TEXT_FIELDS + validator.NUMERIC_FIELDS:
            if field not in field_completeness:
                field_completeness[field] = 0

            if field in car_data and car_data[field]:
                field_completeness[field] += 1

    # Calculate statistics
    avg_quality_score = sum(quality_scores) / len(quality_scores) if quality_scores else 0

    # Convert field completeness to percentages
    field_completeness_pct = {
        field: round((count / total_records) * 100, 1)
        for field, count in field_completeness.items()
    }

    # Create report
    report = {
        'summary': {
            'total_records': total_records,
            'valid_records': valid_records,
            'valid_percentage': round((valid_records / total_records) * 100, 1),
            'average_quality_score': round(avg_quality_score, 2),
            'total_errors': total_errors,
            'total_warnings': total_warnings,
            'avg_errors_per_record': round(total_errors / total_records, 2),
            'avg_warnings_per_record': round(total_warnings / total_records, 2)
        },
        'field_completeness': field_completeness_pct,
        'quality_distribution': {
            'excellent': sum(1 for score in quality_scores if score >= 0.9),
            'good': sum(1 for score in quality_scores if 0.7 <= score < 0.9),
            'fair': sum(1 for score in quality_scores if 0.5 <= score < 0.7),
            'poor': sum(1 for score in quality_scores if score < 0.5)
        },
        'recommendations': []
    }

    # Add recommendations based on analysis
    if report['summary']['valid_percentage'] < 80:
        report['recommendations'].append(
            "Validation rate is low. Review scraping logic and data extraction methods."
        )

    if avg_quality_score < 0.7:
        report['recommendations'].append(
            "Overall data quality is below acceptable threshold. Improve data cleaning and validation."
        )

    # Find fields with low completeness
    low_completeness_fields = [
        field for field, pct in field_completeness_pct.items()
        if pct < 50
    ]

    if low_completeness_fields:
        report['recommendations'].append(
            f"Low completeness for fields: {', '.join(low_completeness_fields)}. "
            "Review extraction methods for these fields."
        )

    return report
