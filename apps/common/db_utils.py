"""
Database utilities for PostgreSQL optimization.
"""
from django.db import connection
from django.core.management.base import BaseCommand


def optimize_postgresql_settings():
    """Apply PostgreSQL-specific optimizations."""
    with connection.cursor() as cursor:
        # Enable parallel query execution
        cursor.execute("SET max_parallel_workers_per_gather = 4;")

        # Optimize for JSON operations
        cursor.execute("SET work_mem = '256MB';")

        # Enable JIT compilation for complex queries
        cursor.execute("SET jit = on;")


def create_postgresql_extensions():
    """Create useful PostgreSQL extensions."""
    with connection.cursor() as cursor:
        # Create extensions if they don't exist
        extensions = [
            "CREATE EXTENSION IF NOT EXISTS pg_trgm;",  # For text search
            "CREATE EXTENSION IF NOT EXISTS btree_gin;",  # For GIN indexes
            "CREATE EXTENSION IF NOT EXISTS pg_stat_statements;",  # For query monitoring
        ]

        for extension in extensions:
            try:
                cursor.execute(extension)
            except Exception as e:
                print(f"Could not create extension: {e}")