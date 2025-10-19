"""
Response formatting utilities for API endpoints.

This module provides standardized response formats for API endpoints
to ensure consistency across all responses.
"""

from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone


def success_response(data=None, message=None, status_code=status.HTTP_200_OK, **kwargs):
    """
    Generate a standardized success response.

    Args:
        data: Response data (dict, list, or serialized data)
        message: Optional success message
        status_code: HTTP status code (default: 200)
        **kwargs: Additional fields to include in response

    Returns:
        Response: DRF Response object

    Example:
        return success_response(
            data={'cars': [...], 'count': 10},
            message='Cars retrieved successfully'
        )
    """
    response_data = {
        'success': True,
        'timestamp': timezone.now().isoformat()
    }

    if message:
        response_data['message'] = message

    if data is not None:
        response_data['data'] = data

    # Add any additional fields
    response_data.update(kwargs)

    return Response(response_data, status=status_code)


def error_response(error, message=None, status_code=status.HTTP_400_BAD_REQUEST, **kwargs):
    """
    Generate a standardized error response.

    Args:
        error: Error code or error details (string or dict)
        message: Optional error message
        status_code: HTTP status code (default: 400)
        **kwargs: Additional fields to include in response

    Returns:
        Response: DRF Response object

    Example:
        return error_response(
            error='INVALID_PARAMETERS',
            message='The provided parameters are invalid',
            status_code=400
        )
    """
    response_data = {
        'success': False,
        'timestamp': timezone.now().isoformat()
    }

    if isinstance(error, dict):
        response_data['errors'] = error
    else:
        response_data['error'] = error

    if message:
        response_data['message'] = message

    # Add any additional fields
    response_data.update(kwargs)

    return Response(response_data, status=status_code)


def paginated_response(data, paginator, message=None, **kwargs):
    """
    Generate a standardized paginated response.

    Args:
        data: Serialized data (list)
        paginator: Paginator instance with pagination metadata
        message: Optional message
        **kwargs: Additional fields to include in response

    Returns:
        Response: DRF Response object with pagination metadata

    Example:
        return paginated_response(
            data=serializer.data,
            paginator=self.paginator,
            message='Cars retrieved successfully'
        )
    """
    response_data = {
        'success': True,
        'timestamp': timezone.now().isoformat(),
        'pagination': {
            'count': paginator.page.paginator.count,
            'total_pages': paginator.page.paginator.num_pages,
            'current_page': paginator.page.number,
            'page_size': paginator.get_page_size(paginator.request),
            'next': paginator.get_next_link(),
            'previous': paginator.get_previous_link()
        },
        'data': data
    }

    if message:
        response_data['message'] = message

    # Add any additional fields
    response_data.update(kwargs)

    return Response(response_data)


def validation_error_response(errors):
    """
    Generate a standardized validation error response.

    Args:
        errors: Validation errors (dict or string)

    Returns:
        Response: DRF Response object with validation errors
    """
    return error_response(
        error=errors,
        message='Validation failed',
        status_code=status.HTTP_400_BAD_REQUEST
    )


def not_found_response(resource='Resource', resource_id=None):
    """
    Generate a standardized 404 not found response.

    Args:
        resource: Name of the resource (default: 'Resource')
        resource_id: Optional ID of the resource

    Returns:
        Response: DRF Response object with 404 status
    """
    if resource_id:
        message = f"{resource} with ID '{resource_id}' not found"
    else:
        message = f"{resource} not found"

    return error_response(
        error='NOT_FOUND',
        message=message,
        status_code=status.HTTP_404_NOT_FOUND
    )


def unauthorized_response(message='Authentication required'):
    """
    Generate a standardized 401 unauthorized response.

    Args:
        message: Custom unauthorized message

    Returns:
        Response: DRF Response object with 401 status
    """
    return error_response(
        error='UNAUTHORIZED',
        message=message,
        status_code=status.HTTP_401_UNAUTHORIZED
    )


def forbidden_response(message='You do not have permission to perform this action'):
    """
    Generate a standardized 403 forbidden response.

    Args:
        message: Custom forbidden message

    Returns:
        Response: DRF Response object with 403 status
    """
    return error_response(
        error='FORBIDDEN',
        message=message,
        status_code=status.HTTP_403_FORBIDDEN
    )