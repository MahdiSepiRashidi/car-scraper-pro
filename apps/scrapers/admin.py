"""
Django admin configuration for scrapers app.

This module configures the Django admin interface for managing scraping
platforms, jobs, and raw data. It provides comprehensive management
capabilities for monitoring and controlling the scraping operations.
"""

from django.contrib import admin
from django.utils.html import format_html
from django.utils import timezone
from django.db.models import Count, Avg
from django.urls import reverse
from django.utils.safestring import mark_safe

from .models import Platform, ScrapingJob, RawCarData
from .tasks import run_platform_scraper
from django.db import models
from django.db.models import Sum

@admin.register(Platform)
class PlatformAdmin(admin.ModelAdmin):
    """Admin interface for Platform model."""

    list_display = [
        'name', 'scraping_method', 'is_active', 'success_rate_display',
        'data_quality_display', 'last_successful_scrape', 'health_status'
    ]

    list_filter = [
        'scraping_method', 'is_active', 'created_at',
        'last_successful_scrape'
    ]

    search_fields = ['name', 'base_url', 'slug']

    readonly_fields = [
        'slug', 'created_at', 'updated_at', 'total_scraping_runs',
        'successful_runs', 'total_cars_scraped', 'average_scraping_time',
        'last_successful_scrape', 'statistics_summary'
    ]

    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'slug', 'base_url', 'scraping_method', 'is_active')
        }),
        ('Configuration', {
            'fields': (
                'max_pages_per_run', 'max_cars_per_page',
                'delay_between_requests', 'request_timeout', 'max_retries'
            )
        }),
        ('Advanced Settings', {
            'fields': ('scraper_config', 'metadata'),
            'classes': ('collapse',)
        }),
        ('Statistics', {
            'fields': (
                'total_scraping_runs', 'successful_runs', 'total_cars_scraped',
                'average_scraping_time', 'last_successful_scrape',
                'data_quality_score', 'statistics_summary'
            ),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )

    actions = ['run_scraping', 'reset_statistics', 'deactivate_platforms']

    def success_rate_display(self, obj):
        """Display success rate with color coding."""
        rate = obj.success_rate
        if rate >= 90:
            color = 'green'
        elif rate >= 70:
            color = 'orange'
        else:
            color = 'red'

        return format_html(
            '<span style="color: {}; font-weight: bold;">{:.1f}%</span>',
            color, rate
        )

    success_rate_display.short_description = 'Success Rate'
    success_rate_display.admin_order_field = 'successful_runs'

    def data_quality_display(self, obj):
        """Display data quality score with progress bar."""
        score = obj.data_quality_score
        width = score  # 0-100 maps directly to percentage width

        if score >= 80:
            color = '#28a745'  # Green
        elif score >= 60:
            color = '#ffc107'  # Yellow
        else:
            color = '#dc3545'  # Red

        return format_html(
            '<div style="width: 100px; background-color: #e9ecef; border-radius: 3px;">'
            '<div style="width: {}%; background-color: {}; height: 18px; border-radius: 3px; '
            'text-align: center; line-height: 18px; color: white; font-size: 11px;">'
            '{:.1f}%</div></div>',
            width, color, score
        )

    data_quality_display.short_description = 'Data Quality'
    data_quality_display.admin_order_field = 'data_quality_score'

    def health_status(self, obj):
        """Display overall health status."""
        if obj.is_healthy:
            return format_html(
                '<span style="color: green;">● Healthy</span>'
            )
        else:
            return format_html(
                '<span style="color: red;">● Unhealthy</span>'
            )

    health_status.short_description = 'Health'

    def statistics_summary(self, obj):
        """Display detailed statistics summary."""
        if obj.total_scraping_runs == 0:
            return "No scraping runs yet"

        return format_html(
            '<table style="width: 100%;">'
            '<tr><td>Total Runs:</td><td><strong>{}</strong></td></tr>'
            '<tr><td>Success Rate:</td><td><strong>{:.1f}%</strong></td></tr>'
            '<tr><td>Cars Scraped:</td><td><strong>{:,}</strong></td></tr>'
            '<tr><td>Avg Time:</td><td><strong>{:.1f}s</strong></td></tr>'
            '<tr><td>Cars/Run:</td><td><strong>{:.1f}</strong></td></tr>'
            '</table>',
            obj.total_scraping_runs,
            obj.success_rate,
            obj.total_cars_scraped,
            obj.average_scraping_time,
            obj.total_cars_scraped / max(obj.total_scraping_runs, 1)
        )

    statistics_summary.short_description = 'Statistics Summary'

    def run_scraping(self, request, queryset):
        """Action to trigger scraping for selected platforms."""
        # This would integrate with Celery tasks in a real implementation
        count = 0
        for platform in queryset.filter(is_active=True):
            run_platform_scraper.delay(platform.name)
            count += 1

        self.message_user(
            request,
            f'Scraping triggered for {count} platform(s).'
        )

    run_scraping.short_description = 'Run scraping for selected platforms'

    def reset_statistics(self, request, queryset):
        """Action to reset statistics for selected platforms."""
        queryset.update(
            total_scraping_runs=0,
            successful_runs=0,
            total_cars_scraped=0,
            average_scraping_time=0.0,
            data_quality_score=0.0,
            last_successful_scrape=None
        )

        self.message_user(
            request,
            f'Statistics reset for {queryset.count()} platform(s).'
        )

    reset_statistics.short_description = 'Reset statistics'

    def deactivate_platforms(self, request, queryset):
        """Action to deactivate selected platforms."""
        count = queryset.update(is_active=False)
        self.message_user(
            request,
            f'{count} platform(s) deactivated.'
        )

    deactivate_platforms.short_description = 'Deactivate selected platforms'


@admin.register(ScrapingJob)
class ScrapingJobAdmin(admin.ModelAdmin):
    """Admin interface for ScrapingJob model."""

    list_display = [
        'id', 'platform', 'status_display', 'started_at',
        'duration_display', 'cars_saved', 'success_rate_display',
        'errors_count', 'warnings_count'
    ]

    list_filter = [
        'status', 'platform', 'created_at', 'started_at',
        ('completed_at', admin.DateFieldListFilter)
    ]

    search_fields = ['platform__name', 'debug_info']

    readonly_fields = [
        'created_at', 'updated_at', 'duration_seconds',
        'cars_per_second', 'average_page_time', 'performance_summary'
    ]

    fieldsets = (
        ('Job Information', {
            'fields': ('platform', 'status', 'created_at')
        }),
        ('Execution Parameters', {
            'fields': ('start_page', 'end_page', 'max_cars_per_page')
        }),
        ('Timing', {
            'fields': (
                'started_at', 'completed_at', 'duration_seconds'
            )
        }),
        ('Results', {
            'fields': (
                'cars_found', 'cars_processed', 'cars_saved', 'pages_scraped',
                'errors_count', 'warnings_count'
            )
        }),
        ('Performance Metrics', {
            'fields': (
                'average_page_time', 'cars_per_second', 'performance_summary'
            ),
            'classes': ('collapse',)
        }),
        ('Debug Information', {
            'fields': ('errors', 'warnings', 'debug_info', 'metadata'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('updated_at',),
            'classes': ('collapse',)
        })
    )

    actions = ['retry_failed_jobs', 'export_job_results']

    def status_display(self, obj):
        """Display job status with color coding."""
        status_colors = {
            'pending': 'gray',
            'processing': 'blue',
            'completed': 'green',
            'failed': 'red',
            'cancelled': 'orange'
        }

        color = status_colors.get(obj.status, 'gray')

        return format_html(
            '<span style="color: {}; font-weight: bold;">●</span> {}',
            color, obj.get_status_display()
        )

    status_display.short_description = 'Status'
    status_display.admin_order_field = 'status'

    def duration_display(self, obj):
        """Display job duration in human-readable format."""
        if obj.duration_seconds == 0:
            return '-'

        duration = obj.duration_seconds
        if duration < 60:
            return f'{duration:.1f}s'
        elif duration < 3600:
            return f'{duration / 60:.1f}m'
        else:
            return f'{duration / 3600:.1f}h'

    duration_display.short_description = 'Duration'
    duration_display.admin_order_field = 'duration_seconds'

    def success_rate_display(self, obj):
        """Display success rate with color coding."""
        rate = obj.success_rate
        if rate >= 90:
            color = 'green'
        elif rate >= 70:
            color = 'orange'
        else:
            color = 'red'

        return format_html(
            '<span style="color: {};">{:.1f}%</span>',
            color, rate
        )

    success_rate_display.short_description = 'Success Rate'

    def performance_summary(self, obj):
        """Display performance summary."""
        summary = obj.get_performance_summary()
        return format_html(
            '<table style="width: 100%;">'
            '<tr><td>Duration:</td><td><strong>{:.1f}s</strong></td></tr>'
            '<tr><td>Cars/sec:</td><td><strong>{:.2f}</strong></td></tr>'
            '<tr><td>Success Rate:</td><td><strong>{:.1f}%</strong></td></tr>'
            '<tr><td>Pages/min:</td><td><strong>{:.1f}</strong></td></tr>'
            '<tr><td>Error Rate:</td><td><strong>{:.1f}%</strong></td></tr>'
            '</table>',
            summary['duration_seconds'],
            summary['cars_per_second'],
            summary['success_rate'],
            summary['pages_per_minute'],
            summary['error_rate']
        )

    performance_summary.short_description = 'Performance Summary'

    def retry_failed_jobs(self, request, queryset):
        """Action to retry failed jobs."""
        failed_jobs = queryset.filter(status='failed')
        count = failed_jobs.count()

        # Reset failed jobs to pending status
        failed_jobs.update(
            status='pending',
            errors_count=0,
            warnings_count=0,
            errors=[],
            warnings=[]
        )

        self.message_user(
            request,
            f'{count} failed job(s) reset for retry.'
        )

    retry_failed_jobs.short_description = 'Retry failed jobs'


@admin.register(RawCarData)
class RawCarDataAdmin(admin.ModelAdmin):
    """Admin interface for RawCarData model."""

    list_display = [
        'id', 'platform', 'external_id', 'is_processed',
        'quality_score_display', 'has_required_fields',
        'processing_attempts', 'created_at'
    ]

    list_filter = [
        'platform', 'is_processed', 'has_required_fields',
        'processing_attempts', 'created_at'
    ]

    search_fields = [
        'external_id', 'listing_url', 'extracted_fields__title',
        'raw_data__title'
    ]

    readonly_fields = [
        'created_at', 'updated_at', 'data_hash',
        'processed_at', 'data_quality_score'
    ]

    fieldsets = (
        ('Basic Information', {
            'fields': ('platform', 'external_id', 'listing_url', 'scraping_job')
        }),
        ('Processing Status', {
            'fields': (
                'is_processed', 'processed_at', 'processing_attempts',
                'last_processing_error'
            )
        }),
        ('Data Quality', {
            'fields': (
                'data_quality_score', 'has_required_fields',
                'validation_errors', 'data_hash'
            )
        }),
        ('Raw Data', {
            'fields': ('raw_data', 'extracted_fields'),
            'classes': ('collapse',)
        }),
        ('Metadata', {
            'fields': ('metadata',),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )

    actions = ['reprocess_data', 'mark_as_processed', 'calculate_quality_scores']

    def quality_score_display(self, obj):
        """Display data quality score with progress bar."""
        score = obj.data_quality_score
        width = score  # 0-100 maps directly to percentage width

        if score >= 80:
            color = '#28a745'  # Green
        elif score >= 60:
            color = '#ffc107'  # Yellow
        else:
            color = '#dc3545'  # Red

        return format_html(
            '<div style="width: 80px; background-color: #e9ecef; border-radius: 3px;">'
            '<div style="width: {}%; background-color: {}; height: 16px; border-radius: 3px; '
            'text-align: center; line-height: 16px; color: white; font-size: 10px;">'
            '{:.0f}</div></div>',
            width, color, score
        )

    quality_score_display.short_description = 'Quality'
    quality_score_display.admin_order_field = 'data_quality_score'

    def reprocess_data(self, request, queryset):
        """Action to reprocess selected raw data entries."""
        count = queryset.filter(is_processed=False).update(
            processing_attempts=0,
            last_processing_error=''
        )

        # TODO: Trigger Celery task for reprocessing

        self.message_user(
            request,
            f'{count} raw data entries queued for reprocessing.'
        )

    reprocess_data.short_description = 'Reprocess selected data'

    def mark_as_processed(self, request, queryset):
        """Action to mark selected entries as processed."""
        count = queryset.update(
            is_processed=True,
            processed_at=timezone.now()
        )

        self.message_user(
            request,
            f'{count} entries marked as processed.'
        )

    mark_as_processed.short_description = 'Mark as processed'

    def calculate_quality_scores(self, request, queryset):
        """Action to recalculate quality scores."""
        count = 0
        for raw_data in queryset:
            raw_data.update_quality_score()
            count += 1

        self.message_user(
            request,
            f'Quality scores recalculated for {count} entries.'
        )

    calculate_quality_scores.short_description = 'Recalculate quality scores'

    def get_queryset(self, request):
        """Optimize queryset with select_related."""
        return super().get_queryset(request).select_related('platform', 'scraping_job')


# Admin site customization
admin.site.site_header = 'CarScraperPro Administration'
admin.site.site_title = 'CarScraperPro Admin'
admin.site.index_title = 'Scraping Management Dashboard'


# Add custom admin views for monitoring and statistics
class ScrapingDashboardView:
    """Custom admin view for scraping dashboard and statistics."""

    def get_platform_stats(self):
        """Get platform statistics for dashboard."""
        from django.db.models import Sum, Avg, Count

        stats = Platform.objects.aggregate(
            total_platforms=Count('id'),
            active_platforms=Count('id', filter=models.Q(is_active=True)),
            total_cars_scraped=Sum('total_cars_scraped'),
            avg_quality_score=Avg('data_quality_score'),
            avg_success_rate=Avg('successful_runs') / Avg('total_scraping_runs') * 100
        )

        return stats

    def get_recent_jobs_stats(self):
        """Get recent scraping jobs statistics."""
        from django.db.models import Q
        from datetime import timedelta

        recent_cutoff = timezone.now() - timedelta(days=7)

        stats = ScrapingJob.objects.filter(created_at__gte=recent_cutoff).aggregate(
            total_jobs=Count('id'),
            completed_jobs=Count('id', filter=Q(status='completed')),
            failed_jobs=Count('id', filter=Q(status='failed')),
            processing_jobs=Count('id', filter=Q(status='processing')),
            total_cars_scraped=Sum('cars_saved'),
            avg_duration=Avg('duration_seconds')
        )

        return stats

    def get_data_quality_stats(self):
        """Get data quality statistics."""
        from django.db.models import Avg, Count

        stats = RawCarData.objects.aggregate(
            total_raw_data=Count('id'),
            processed_data=Count('id', filter=models.Q(is_processed=True)),
            avg_quality_score=Avg('data_quality_score'),
            high_quality_data=Count('id', filter=models.Q(data_quality_score__gte=80)),
            pending_processing=Count('id', filter=models.Q(is_processed=False))
        )

        return stats