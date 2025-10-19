"""
Custom exceptions for the carscraperpro project.

This module defines custom exception classes that provide more specific
error handling and better error messages throughout the application.
All custom exceptions should be defined here for consistency.

Exception Categories:
    - Base exceptions: General application errors
    - Scraping exceptions: Web scraping related errors
    - Data processing exceptions: Data validation and processing errors
    - API exceptions: REST API related errors
    - Business logic exceptions: Domain-specific business rule violations
"""

from typing import Optional, Dict, Any, List


# =============================================================================
# BASE EXCEPTIONS
# =============================================================================

class CarScraperProException(Exception):
    """
    Base exception for all custom exceptions in the carscraperpro project.

    All custom exceptions should inherit from this class to provide
    consistent error handling and logging capabilities.

    Attributes:
        message (str): Error message
        error_code (str): Unique error code for programmatic handling
        details (dict): Additional error details for debugging
        context (dict): Contextual information about when the error occurred
    """

    def __init__(
        self,
        message: str,
        error_code: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None
    ):
        self.message = message
        self.error_code = error_code or self.__class__.__name__.upper()
        self.details = details or {}
        self.context = context or {}

        super().__init__(self.message)

    def __str__(self):
        return f"{self.error_code}: {self.message}"

    def to_dict(self) -> Dict[str, Any]:
        """Convert exception to dictionary for serialization."""
        return {
            'error_code': self.error_code,
            'message': self.message,
            'details': self.details,
            'context': self.context,
            'exception_type': self.__class__.__name__
        }


class ConfigurationError(CarScraperProException):
    """
    Raised when there are configuration or setup issues.

    This exception is used when the application encounters invalid
    configuration settings, missing required settings, or setup problems.
    """
    pass


class ValidationError(CarScraperProException):
    """
    Raised when data validation fails.

    This exception is used when input data fails validation rules
    or doesn't meet expected format requirements.
    """

    def __init__(
        self,
        message: str,
        field: Optional[str] = None,
        validation_errors: Optional[List[str]] = None,
        **kwargs
    ):
        self.field = field
        self.validation_errors = validation_errors or []

        # Add field and validation errors to details
        details = kwargs.get('details', {})
        if field:
            details['field'] = field
        if validation_errors:
            details['validation_errors'] = validation_errors

        kwargs['details'] = details
        super().__init__(message, **kwargs)


class BusinessLogicError(CarScraperProException):
    """
    Raised when business logic rules are violated.

    This exception is used when operations violate business rules
    or domain-specific constraints that aren't simple validation errors.
    """
    pass


# =============================================================================
# SCRAPING EXCEPTIONS
# =============================================================================

class ScrapingError(CarScraperProException):
    """
    Base exception for all web scraping related errors.

    This serves as the parent class for all scraping-specific exceptions.
    """

    def __init__(
        self,
        message: str,
        platform: Optional[str] = None,
        url: Optional[str] = None,
        **kwargs
    ):
        self.platform = platform
        self.url = url

        # Add platform and URL to context
        context = kwargs.get('context', {})
        if platform:
            context['platform'] = platform
        if url:
            context['url'] = url

        kwargs['context'] = context
        super().__init__(message, **kwargs)


class ScrapingTimeoutError(ScrapingError):
    """
    Raised when a scraping operation times out.

    This exception is used when page loads, element waits, or HTTP requests
    take longer than the configured timeout values.
    """

    def __init__(self, message: str, timeout: Optional[float] = None, **kwargs):
        self.timeout = timeout

        if timeout:
            details = kwargs.get('details', {})
            details['timeout'] = timeout
            kwargs['details'] = details

        super().__init__(message, **kwargs)


class RateLimitExceededError(ScrapingError):
    """
    Raised when rate limiting is triggered during scraping.

    This exception is used when the scraper detects that it's being
    rate limited by the target website or when internal rate limits
    are exceeded.
    """

    def __init__(
        self,
        message: str,
        retry_after: Optional[int] = None,
        current_rate: Optional[float] = None,
        **kwargs
    ):
        self.retry_after = retry_after
        self.current_rate = current_rate

        details = kwargs.get('details', {})
        if retry_after:
            details['retry_after'] = retry_after
        if current_rate:
            details['current_rate'] = current_rate

        kwargs['details'] = details
        super().__init__(message, **kwargs)


class ParsingError(ScrapingError):
    """
    Raised when HTML/JSON parsing fails during scraping.

    This exception is used when the scraper cannot parse the expected
    data from a webpage due to changed structure, invalid HTML, or
    other parsing issues.
    """

    def __init__(
        self,
        message: str,
        element_selector: Optional[str] = None,
        expected_format: Optional[str] = None,
        **kwargs
    ):
        self.element_selector = element_selector
        self.expected_format = expected_format

        details = kwargs.get('details', {})
        if element_selector:
            details['element_selector'] = element_selector
        if expected_format:
            details['expected_format'] = expected_format

        kwargs['details'] = details
        super().__init__(message, **kwargs)


class WebDriverError(ScrapingError):
    """
    Raised when Selenium WebDriver encounters problems.

    This exception is used for WebDriver-specific errors like browser
    crashes, driver initialization failures, or element interaction issues.
    """
    pass


class CaptchaDetectedError(ScrapingError):
    """
    Raised when a CAPTCHA is detected during scraping.

    This exception is used when the scraper encounters a CAPTCHA
    challenge that prevents automated access to the target website.
    """
    pass


class BlockedByWebsiteError(ScrapingError):
    """
    Raised when the scraper is blocked by the target website.

    This exception is used when the scraper detects that it has been
    blocked by the target website's anti-scraping measures.
    """
    pass


# =============================================================================
# DATA PROCESSING EXCEPTIONS
# =============================================================================

class DataProcessingError(CarScraperProException):
    """
    Base exception for data processing related errors.

    This serves as the parent class for all data processing exceptions.
    """

    def __init__(
        self,
        message: str,
        data_source: Optional[str] = None,
        processing_stage: Optional[str] = None,
        **kwargs
    ):
        self.data_source = data_source
        self.processing_stage = processing_stage

        context = kwargs.get('context', {})
        if data_source:
            context['data_source'] = data_source
        if processing_stage:
            context['processing_stage'] = processing_stage

        kwargs['context'] = context
        super().__init__(message, **kwargs)


class CarDataValidationError(DataProcessingError):
    """
    Raised when car data fails validation during processing.

    This exception is used when scraped car data doesn't meet
    the required quality standards or contains invalid values.
    """

    def __init__(
        self,
        message: str,
        car_data: Optional[Dict[str, Any]] = None,
        validation_failures: Optional[List[str]] = None,
        **kwargs
    ):
        self.car_data = car_data
        self.validation_failures = validation_failures or []

        details = kwargs.get('details', {})
        if validation_failures:
            details['validation_failures'] = validation_failures

        kwargs['details'] = details
        super().__init__(message, **kwargs)


class DuplicateCarError(DataProcessingError):
    """
    Raised when attempting to process a duplicate car listing.

    This exception is used when the system detects that a car
    listing has already been processed and stored.
    """

    def __init__(
        self,
        message: str,
        existing_car_id: Optional[int] = None,
        duplicate_fields: Optional[List[str]] = None,
        **kwargs
    ):
        self.existing_car_id = existing_car_id
        self.duplicate_fields = duplicate_fields or []

        details = kwargs.get('details', {})
        if existing_car_id:
            details['existing_car_id'] = existing_car_id
        if duplicate_fields:
            details['duplicate_fields'] = duplicate_fields

        kwargs['details'] = details
        super().__init__(message, **kwargs)


class DataMappingError(DataProcessingError):
    """
    Raised when field mapping fails during data processing.

    This exception is used when the system cannot map scraped
    data to the expected internal data format.
    """

    def __init__(
        self,
        message: str,
        source_field: Optional[str] = None,
        target_field: Optional[str] = None,
        mapping_rule: Optional[str] = None,
        **kwargs
    ):
        self.source_field = source_field
        self.target_field = target_field
        self.mapping_rule = mapping_rule

        details = kwargs.get('details', {})
        if source_field:
            details['source_field'] = source_field
        if target_field:
            details['target_field'] = target_field
        if mapping_rule:
            details['mapping_rule'] = mapping_rule

        kwargs['details'] = details
        super().__init__(message, **kwargs)


class ImageProcessingError(DataProcessingError):
    """
    Raised when image processing fails.

    This exception is used when the system cannot download,
    process, or validate car images during data processing.
    """

    def __init__(
        self,
        message: str,
        image_url: Optional[str] = None,
        image_operation: Optional[str] = None,
        **kwargs
    ):
        self.image_url = image_url
        self.image_operation = image_operation

        details = kwargs.get('details', {})
        if image_url:
            details['image_url'] = image_url
        if image_operation:
            details['image_operation'] = image_operation

        kwargs['details'] = details
        super().__init__(message, **kwargs)


# =============================================================================
# API EXCEPTIONS
# =============================================================================

class APIError(CarScraperProException):
    """
    Base exception for API related errors.

    This serves as the parent class for all API-specific exceptions.
    """

    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        endpoint: Optional[str] = None,
        **kwargs
    ):
        self.status_code = status_code
        self.endpoint = endpoint

        context = kwargs.get('context', {})
        if status_code:
            context['status_code'] = status_code
        if endpoint:
            context['endpoint'] = endpoint

        kwargs['context'] = context
        super().__init__(message, **kwargs)


class AuthenticationError(APIError):
    """
    Raised when API authentication fails.

    This exception is used when API requests fail due to
    invalid or missing authentication credentials.
    """
    pass


class AuthorizationError(APIError):
    """
    Raised when API authorization fails.

    This exception is used when authenticated users don't have
    permission to access specific API endpoints or resources.
    """
    pass


class ResourceNotFoundError(APIError):
    """
    Raised when a requested resource is not found.

    This exception is used when API endpoints cannot find
    the requested resource (car, job, platform, etc.).
    """

    def __init__(
        self,
        message: str,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        **kwargs
    ):
        self.resource_type = resource_type
        self.resource_id = resource_id

        details = kwargs.get('details', {})
        if resource_type:
            details['resource_type'] = resource_type
        if resource_id:
            details['resource_id'] = resource_id

        kwargs['details'] = details
        super().__init__(message, **kwargs)


class InvalidRequestError(APIError):
    """
    Raised when API requests are malformed or invalid.

    This exception is used when API requests have invalid
    parameters, malformed JSON, or other request issues.
    """

    def __init__(
        self,
        message: str,
        request_data: Optional[Dict[str, Any]] = None,
        **kwargs
    ):
        self.request_data = request_data

        if request_data:
            details = kwargs.get('details', {})
            details['request_data'] = request_data
            kwargs['details'] = details

        super().__init__(message, **kwargs)


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def format_exception_message(
    base_message: str,
    platform: Optional[str] = None,
    url: Optional[str] = None,
    additional_info: Optional[Dict[str, Any]] = None
) -> str:
    """
    Format exception message with contextual information.

    This utility function helps create consistent and informative
    error messages by adding contextual information to base messages.

    Args:
        base_message (str): The base error message
        platform (str, optional): Platform name where error occurred
        url (str, optional): URL where error occurred
        additional_info (dict, optional): Additional contextual information

    Returns:
        str: Formatted error message with context
    """
    parts = [base_message]

    if platform:
        parts.append(f"Platform: {platform}")

    if url:
        parts.append(f"URL: {url}")

    if additional_info:
        for key, value in additional_info.items():
            if value is not None:
                parts.append(f"{key.title()}: {value}")

    return " | ".join(parts)


def get_error_context(
    platform: Optional[str] = None,
    url: Optional[str] = None,
    operation: Optional[str] = None,
    timestamp: Optional[str] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Create standardized error context dictionary.

    This utility function creates a consistent error context
    that can be used across different exception types.

    Args:
        platform (str, optional): Platform name
        url (str, optional): URL where error occurred
        operation (str, optional): Operation being performed
        timestamp (str, optional): When error occurred
        **kwargs: Additional context information

    Returns:
        dict: Error context dictionary
    """
    from django.utils import timezone

    context = {}

    if platform:
        context['platform'] = platform
    if url:
        context['url'] = url
    if operation:
        context['operation'] = operation

    # Add timestamp if not provided
    if not timestamp:
        context['timestamp'] = timezone.now().isoformat()
    else:
        context['timestamp'] = timestamp

    # Add any additional context
    context.update(kwargs)

    return context