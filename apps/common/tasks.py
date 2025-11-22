import logging
import shutil
from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings

logger = logging.getLogger(__name__)

@shared_task
def check_disk_health():
    """
    Monitor server disk usage and alert if critical.
    """
    try:
        # Check disk usage for root directory
        total, used, free = shutil.disk_usage("/")
        
        # Calculate percentage
        percent_used = (used / total) * 100
        
        logger.info(f"Disk Health Check: {percent_used:.1f}% used ({free // (1024**3)}GB free)")
        
        if percent_used > 90:
            logger.critical(f"CRITICAL: Disk usage is at {percent_used:.1f}%!")
            # Send email alert if configured
            if hasattr(settings, 'ADMINS') and settings.ADMINS:
                send_mail(
                    subject=f"CRITICAL: Disk Usage High ({percent_used:.1f}%)",
                    message=f"Server disk usage has reached {percent_used:.1f}%. Free space: {free // (1024**3)}GB.\nImmediate action required.",
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[admin[1] for admin in settings.ADMINS],
                    fail_silently=True
                )
        elif percent_used > 80:
            logger.warning(f"WARNING: Disk usage is at {percent_used:.1f}%")
            
        return {
            'success': True,
            'percent_used': percent_used,
            'free_gb': free // (1024**3)
        }
        
    except Exception as e:
        logger.error(f"Failed to check disk health: {e}", exc_info=True)
        return {'success': False, 'error': str(e)}
