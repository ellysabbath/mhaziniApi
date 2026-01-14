from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import CustomUser, UserActivity
import logging

logger = logging.getLogger(__name__)


@receiver(post_save, sender=CustomUser)
def user_post_save(sender, instance, created, **kwargs):
    """Signal for user post save"""
    if created:
        logger.info(f"New user created: {instance.mobile_number}")
        
        # Log initial activity
        UserActivity.objects.create(
            user=instance,
            activity_type='profile_update',
            ip_address=None,
            user_agent='System'
        )