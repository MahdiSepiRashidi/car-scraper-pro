"""
Custom pagination classes for API endpoints.

This module provides optimized pagination with customizable page sizes
and performance-friendly implementations.
"""

from rest_framework.pagination import PageNumberPagination, LimitOffsetPagination
from rest_framework.response import Response
from collections import OrderedDict


class StandardResultsSetPagination(PageNumberPagination):
    """
    Standard pagination with 20 items per page by default.

    Allows clients to customize page size up to 100 items.
    """
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100

    def get_paginated_response(self, data):
        """
        Return paginated response with additional metadata.
        """
        return Response(OrderedDict([
            ('count', self.page.paginator.count),
            ('next', self.get_next_link()),
            ('previous', self.get_previous_link()),
            ('total_pages', self.page.paginator.num_pages),
            ('current_page', self.page.number),
            ('page_size', self.get_page_size(self.request)),
            ('results', data)
        ]))


class LargeResultsSetPagination(PageNumberPagination):
    """
    Pagination for large result sets with 50 items per page.

    Used for bulk data exports or admin interfaces.
    """
    page_size = 50
    page_size_query_param = 'page_size'
    max_page_size = 200


class SmallResultsSetPagination(PageNumberPagination):
    """
    Pagination for small result sets with 10 items per page.

    Used for mobile apps or quick previews.
    """
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 50


class CursorPagination(LimitOffsetPagination):
    """
    Cursor-based pagination for very large datasets.

    More efficient than page number pagination for large result sets
    as it doesn't need to count total items.
    """
    default_limit = 20
    max_limit = 100

    def get_paginated_response(self, data):
        """
        Return cursor-paginated response.
        """
        return Response(OrderedDict([
            ('next', self.get_next_link()),
            ('previous', self.get_previous_link()),
            ('limit', self.get_limit(self.request)),
            ('offset', self.get_offset(self.request)),
            ('results', data)
        ]))