"""
Custom permission classes for API endpoints.

Note: Currently all endpoints are public (no authentication required).
These permission classes are prepared for future authentication implementation.
"""

from rest_framework import permissions


class IsReadOnly(permissions.BasePermission):
    """
    Permission class that allows read-only access to everyone.

    This is the default permission for all API endpoints currently.
    """

    def has_permission(self, request, view):
        """Allow all GET, HEAD, OPTIONS requests."""
        return request.method in permissions.SAFE_METHODS


class AllowAny(permissions.AllowAny):
    """
    Allow any access (authenticated or not).

    This is currently used for all endpoints as we don't have authentication yet.
    """
    pass


# Future permission classes (for when authentication is implemented)

class IsAuthenticatedOrReadOnly(permissions.BasePermission):
    """
    Allow read-only access to everyone, but write access only to authenticated users.

    Will be used in future when we add user-generated content features.
    """

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user and request.user.is_authenticated


class IsAdminUser(permissions.BasePermission):
    """
    Allow access only to admin users.

    Will be used for admin-only endpoints like scraper management.
    """

    def has_permission(self, request, view):
        return request.user and request.user.is_staff