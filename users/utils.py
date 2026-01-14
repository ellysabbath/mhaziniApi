import random
import string
from django.utils import timezone
from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from .models import CustomUser, OTP, UserActivity
import logging

logger = logging.getLogger(__name__)


class AuthUtils:
    """Utility class for authentication operations"""
    
    @staticmethod
    def generate_otp(length=6):
        """Generate random OTP"""
        return ''.join(random.choices(string.digits, k=length))
    
    @staticmethod
    def send_otp_sms(user, otp):
        """Send OTP via SMS"""
        message = f"Your MhaziniAPI OTP is: {otp}. Do not share with anyone."
        
        # Log for now (implement actual SMS service)
        logger.info(f"SMS to {user.mobile_number}: {message}")
        
        # TODO: Implement actual SMS service
        # For Tanzania, you can use:
        # - Africa's Talking (popular in East Africa)
        # - Twilio
        # - Infobip
        # - Hubtel
        
        return True
    
    @staticmethod
    def send_otp_email(user, otp, purpose='verification'):
        """Send OTP via email"""
        subject = "Your MhaziniAPI OTP"
        
        # Create email context
        context = {
            'user': user,
            'otp': otp,
            'purpose': purpose,
            'expiry_minutes': getattr(settings, 'OTP_EXPIRY_MINUTES', 10)
        }
        
        html_message = render_to_string('users/otp_email.html', context)
        plain_message = strip_tags(html_message)
        
        try:
            send_mail(
                subject=subject,
                message=plain_message,
                from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@mhazini.com'),
                recipient_list=[user.email],
                html_message=html_message,
                fail_silently=False,
            )
            logger.info(f"OTP email sent to {user.email}")
            return True
        except Exception as e:
            logger.error(f"Failed to send email to {user.email}: {e}")
            return False
    
    @staticmethod
    def create_otp(user, purpose='password_reset'):
        """Create OTP for user"""
        # Delete old unused OTPs
        OTP.objects.filter(
            user=user,
            purpose=purpose,
            is_used=False
        ).delete()
        
        # Generate new OTP
        otp_code = AuthUtils.generate_otp()
        
        # Create OTP object
        otp_obj = OTP.objects.create(
            user=user,
            otp=otp_code,
            purpose=purpose
        )
        
        return otp_obj
    
    @staticmethod
    def log_user_activity(user, activity_type, request=None):
        """Log user activity"""
        ip_address = None
        user_agent = None
        
        if request:
            ip_address = AuthUtils.get_client_ip(request)
            user_agent = request.META.get('HTTP_USER_AGENT', '')
        
        UserActivity.objects.create(
            user=user,
            activity_type=activity_type,
            ip_address=ip_address,
            user_agent=user_agent
        )
    
    @staticmethod
    def get_client_ip(request):
        """Get client IP address"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip
    
    @staticmethod
    def normalize_tanzanian_phone(phone):
        """Normalize Tanzanian phone number"""
        # Remove all non-digit characters
        digits = ''.join(filter(str.isdigit, phone))
        
        if digits.startswith('0'):
            return '255' + digits[1:]
        elif digits.startswith('255'):
            return digits
        elif len(digits) == 9:
            return '255' + digits
        return digits










# In users/utils.py add:
from rest_framework_simplejwt.tokens import AccessToken
from rest_framework_simplejwt.exceptions import TokenError
from django.utils import timezone

class TokenUtils:
    """Utility class for token operations"""
    
    @staticmethod
    def validate_token(token_string):
        """Validate JWT token"""
        try:
            token = AccessToken(token_string)
            # Check if token is blacklisted
            from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
            jti = token['jti']
            if BlacklistedToken.objects.filter(token__jti=jti).exists():
                return False, "Token is blacklisted"
            return True, "Token is valid"
        except TokenError as e:
            return False, str(e)
        except Exception as e:
            return False, str(e)
    
    @staticmethod
    def get_token_expiry(token_string):
        """Get token expiry time"""
        try:
            token = AccessToken(token_string)
            expiry = token['exp']
            return timezone.datetime.fromtimestamp(expiry)
        except:
            return None