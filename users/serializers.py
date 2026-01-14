from rest_framework import serializers
from django.contrib.auth import authenticate
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from django.contrib.auth.password_validation import validate_password
from django.core.validators import validate_email
from .models import CustomUser, OTP
import re
from datetime import timedelta


class UserRegistrationSerializer(serializers.ModelSerializer):
    """Serializer for user registration"""
    password = serializers.CharField(
        write_only=True,
        required=True,
        style={'input_type': 'password'},
        min_length=8,
        error_messages={
            'min_length': _('Password must be at least 8 characters')
        }
    )
    confirm_password = serializers.CharField(
        write_only=True,
        required=True,
        style={'input_type': 'password'}
    )
    
    class Meta:
        model = CustomUser
        fields = ('mobile_number', 'email', 'fullname', 'membership_number', 
                 'password', 'confirm_password', 'region', 'district')
        extra_kwargs = {
            'fullname': {'required': True, 'allow_blank': False},
            'membership_number': {'required': True, 'allow_blank': False},
        }
    
    def validate_mobile_number(self, value):
        """Validate Tanzanian mobile number"""
        from .models import CustomUser
        
        # Check format
        if not re.match(CustomUser.TANZANIAN_PHONE_REGEX, value):
            raise serializers.ValidationError(
                _('Please enter a valid Tanzanian phone number. Example: 255712345678')
            )
        
        # Check if mobile number exists
        if CustomUser.objects.filter(mobile_number=value).exists():
            raise serializers.ValidationError(
                _('This mobile number is already registered')
            )
        
        return value
    
    def validate_email(self, value):
        """Validate email"""
        try:
            validate_email(value)
        except:
            raise serializers.ValidationError(_('Please enter a valid email address'))
        
        if CustomUser.objects.filter(email=value).exists():
            raise serializers.ValidationError(
                _('This email is already registered')
            )
        
        return value
    
    def validate(self, data):
        """Validate password match"""
        if data['password'] != data['confirm_password']:
            raise serializers.ValidationError({
                'confirm_password': _('Passwords do not match')
            })
        
        # Validate password strength
        try:
            validate_password(data['password'])
        except Exception as e:
            raise serializers.ValidationError({
                'password': list(e.messages)
            })
        
        return data
    
    def create(self, validated_data):
        """Create user"""
        validated_data.pop('confirm_password')
        user = CustomUser.objects.create_user(**validated_data)
        return user

# ===============================================
class UserLoginSerializer(serializers.Serializer):
    """Serializer for user login"""
    mobile_number = serializers.CharField(
        required=True,
        help_text=_('Enter your mobile number')
    )
    password = serializers.CharField(
        write_only=True,
        required=True,
        style={'input_type': 'password'},
        help_text=_('Enter your password')
    )
    
    def validate(self, data):
        """Validate login credentials"""
        mobile_number = data.get('mobile_number')
        password = data.get('password')
        
        # Normalize Tanzanian phone number
        if mobile_number.startswith('0'):
            mobile_number = '255' + mobile_number[1:]
        elif len(mobile_number) == 9:
            mobile_number = '255' + mobile_number
        
        # Authenticate user
        user = authenticate(
            request=self.context.get('request'),
            username=mobile_number,
            password=password
        )
        
        if not user:
            raise serializers.ValidationError(
                _('Mobile number or password is incorrect')
            )
        
        if not user.is_active:
            raise serializers.ValidationError(
                _('Your account is disabled. Please contact support')
            )
        
        if not user.is_verified:
            raise serializers.ValidationError(
                _('Your account is not verified. Please verify your account')
            )
        
        data['user'] = user
        return data
# ===============================================================

















# users/views.py - Update UserLoginView
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.response import Response
from rest_framework import status

class UserLoginView(TokenObtainPairView):
    """Custom login view to return user data with tokens"""
    
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        
        try:
            serializer.is_valid(raise_exception=True)
        except Exception as e:
            return Response({
                'success': False,
                'error': 'Invalid mobile number or password'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        user = serializer.user
        
        # Generate tokens
        refresh = RefreshToken.for_user(user)
        
        # Return response with user data
        return Response({
            'success': True,
            'message': 'Login successful',
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': {
                'id': user.id,
                'mobile_number': user.mobile_number,
                'email': user.email,
                'fullname': user.fullname,
                'is_verified': user.is_verified,
                'is_active': user.is_active,
                'is_superuser': user.is_superuser,
                'region': user.region,
                'district': user.district,
                'membership_number': user.membership_number,
                'date_joined': user.date_joined,
            }
        }, status=status.HTTP_200_OK)







# serializers.py - Update your PasswordResetRequestSerializer
from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.utils.translation import gettext as _
import re

CustomUser = get_user_model()

class PasswordResetRequestSerializer(serializers.Serializer):
    """Serializer for requesting password reset via email"""
    email = serializers.EmailField(required=True, max_length=255)
    
    def validate_email(self, value):
        """Validate email format and existence"""
        # Normalize email
        email = value.lower().strip()
        
        # Check if email exists
        try:
            user = CustomUser.objects.get(email=email)
        except CustomUser.DoesNotExist:
            raise serializers.ValidationError(
                _("No user found with this email address.")
            )
        
        return email

class PasswordResetVerifyOTPSerializer(serializers.Serializer):
    """Serializer for verifying OTP for password reset"""
    email = serializers.EmailField(required=True, max_length=255)
    otp = serializers.CharField(required=True, max_length=6, min_length=6)
    
    def validate(self, data):
        """Validate OTP for the given email"""
        email = data['email'].lower().strip()
        otp_code = data['otp']
        
        try:
            user = CustomUser.objects.get(email=email)
        except CustomUser.DoesNotExist:
            raise serializers.ValidationError({
                'email': _('No user found with this email address.')
            })
        
        try:
            otp_obj = OTP.objects.get(
                user=user,
                otp=otp_code,
                purpose='password_reset',
                is_used=False
            )
            
            # Check if OTP is expired (10 minutes)
            time_diff = timezone.now() - otp_obj.created_at
            if time_diff.total_seconds() > 600:
                raise serializers.ValidationError({
                    'otp': _('OTP has expired. Please request a new OTP.')
                })
            
        except OTP.DoesNotExist:
            raise serializers.ValidationError({
                'otp': _('Invalid OTP. Please check and try again.')
            })
        
        data['user'] = user
        data['otp_obj'] = otp_obj
        
        return data






# serializers.py - Update PasswordResetConfirmSerializer
class PasswordResetConfirmSerializer(serializers.Serializer):
    """Serializer for confirming password reset"""
    email = serializers.EmailField(required=True, max_length=255)
    otp = serializers.CharField(required=True, max_length=6, min_length=6)
    new_password = serializers.CharField(
        required=True,
        min_length=8,  # Only require minimum length
        max_length=128,
        write_only=True,
        style={'input_type': 'password'}
    )
    
    def validate(self, data):
        """Validate password reset confirmation"""
        email = data['email'].lower().strip()
        otp_code = data['otp']
        new_password = data['new_password']
        
        try:
            user = CustomUser.objects.get(email=email)
        except CustomUser.DoesNotExist:
            raise serializers.ValidationError({
                'email': _('No user found with this email address.')
            })
        
        # Verify OTP was used
        try:
            otp_obj = OTP.objects.get(
                user=user,
                otp=otp_code,
                purpose='password_reset',
                is_used=True
            )
            
            # Check if OTP was recently used (within 10 minutes)
            time_diff = timezone.now() - otp_obj.created_at
            if time_diff.total_seconds() > 600:
                raise serializers.ValidationError({
                    'otp': _('OTP has expired. Please request a new OTP.')
                })
            
        except OTP.DoesNotExist:
            raise serializers.ValidationError({
                'otp': _('OTP not verified. Please verify OTP first.')
            })
        
        # Only check minimum length (8 characters)
        if len(new_password) < 8:
            raise serializers.ValidationError({
                'new_password': _('Password must be at least 8 characters long.')
            })
        
        return data














class UserProfileSerializer(serializers.ModelSerializer):
    """Serializer for user profile"""
    class Meta:
        model = CustomUser
        fields = ('mobile_number', 'email', 'fullname', 'membership_number',
                 'region', 'district', 'date_joined', 'last_login', 'is_verified')
        read_only_fields = ('mobile_number', 'email', 'membership_number',
                           'date_joined', 'last_login', 'is_verified')


class ChangePasswordSerializer(serializers.Serializer):
    """Serializer for changing password"""
    old_password = serializers.CharField(
        write_only=True,
        required=True,
        style={'input_type': 'password'}
    )
    new_password = serializers.CharField(
        write_only=True,
        required=True,
        style={'input_type': 'password'},
        min_length=8
    )
    confirm_password = serializers.CharField(
        write_only=True,
        required=True,
        style={'input_type': 'password'}
    )
    
    def validate_old_password(self, value):
        """Validate old password"""
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError(
                _('Old password is incorrect')
            )
        return value
    
    def validate(self, data):
        """Validate new password"""
        if data['new_password'] != data['confirm_password']:
            raise serializers.ValidationError({
                'confirm_password': _('Passwords do not match')
            })
        
        # Validate password strength
        try:
            validate_password(data['new_password'])
        except Exception as e:
            raise serializers.ValidationError({
                'new_password': list(e.messages)
            })
        
        return data


class ResendOTPSerializer(serializers.Serializer):
    """Serializer for resending OTP"""
    mobile_number = serializers.CharField(required=True)
    purpose = serializers.CharField(default='verification')







# users/serializers.py (or create a new file users/serializers_admin.py)
from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from django.contrib.auth import get_user_model
import re

User = get_user_model()

class CustomUserAdminSerializer(serializers.ModelSerializer):
    """Admin serializer for CustomUser model with full CRUD operations"""
    
    # Make password optional for updates
    password = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        style={'input_type': 'password'},
        help_text=_('Password for the user (optional for updates)')
    )
    
    class Meta:
        model = User
        fields = [
            'id', 'mobile_number', 'email', 'fullname', 'membership_number',
            'region', 'district', 'is_active', 'is_staff', 'is_verified',
            'password', 'date_joined', 'last_login', 'updated_at'
        ]
        read_only_fields = ['date_joined', 'last_login', 'updated_at']
        extra_kwargs = {
            'mobile_number': {'required': False, 'allow_blank': True},
            'email': {'required': False, 'allow_blank': True},
            'membership_number': {'required': False, 'allow_blank': True},
            'fullname': {'required': True},
        }
    
    def validate_mobile_number(self, value):
        """Validate Tanzanian phone number (allow empty)"""
        if not value or value == '':
            return None  # Convert empty string to None
        
        pattern = r'^(255)[0-9]{9}$'
        if not re.match(pattern, value):
            raise serializers.ValidationError(
                _('Please enter a valid Tanzanian phone number. Example: 255712345678')
            )
        
        # Check for unique mobile number (only for non-empty values)
        if value:
            if self.instance:
                # Check for existing mobile number excluding current user
                if User.objects.filter(mobile_number=value).exclude(id=self.instance.id).exists():
                    raise serializers.ValidationError(_('This mobile number is already in use.'))
            else:
                if User.objects.filter(mobile_number=value).exists():
                    raise serializers.ValidationError(_('This mobile number is already in use.'))
        
        return value
    
    def validate_email(self, value):
        """Ensure email is unique (allow empty)"""
        if not value or value == '':
            return None  # Convert empty string to None
        
        if self.instance:
            # Check for existing email excluding current user
            if User.objects.filter(email=value).exclude(id=self.instance.id).exists():
                raise serializers.ValidationError(_('This email is already in use.'))
        else:
            if User.objects.filter(email=value).exists():
                raise serializers.ValidationError(_('This email is already in use.'))
        
        return value
    
    def validate_membership_number(self, value):
        """Ensure membership number is unique (allow empty)"""
        if not value or value == '':
            return None  # Convert empty string to None
        
        if self.instance:
            # Check for existing membership number excluding current user
            if User.objects.filter(membership_number=value).exclude(id=self.instance.id).exists():
                raise serializers.ValidationError(_('This membership number is already in use.'))
        else:
            if User.objects.filter(membership_number=value).exists():
                raise serializers.ValidationError(_('This membership number is already in use.'))
        
        return value
    
    def validate(self, data):
        """Validate that at least one of mobile_number or email is provided"""
        # This is optional - remove if you want to allow users with neither
        mobile_number = data.get('mobile_number')
        email = data.get('email')
        
        if not mobile_number and not email:
            raise serializers.ValidationError(
                _('Either mobile number or email must be provided.')
            )
        
        return data
    
    def create(self, validated_data):
        """Create a new user with hashed password"""
        # Get password (optional)
        password = validated_data.pop('password', None)
        
        # Create user
        user = User(**validated_data)
        
        # Set password if provided
        if password:
            user.set_password(password)
        
        user.save()
        return user
    
    def update(self, instance, validated_data):
        """Update user with optional password change"""
        # Get password if provided
        password = validated_data.pop('password', None)
        
        # Update user fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        
        # Update password if provided
        if password:
            instance.set_password(password)
        
        instance.save()
        return instance


class CustomUserListSerializer(serializers.ModelSerializer):
    """Simplified serializer for listing users"""
    class Meta:
        model = User
        fields = [
            'id', 'mobile_number', 'fullname', 'email', 'membership_number',
            'region', 'district', 'is_active', 'is_verified', 'date_joined'
        ]
        read_only_fields = fields


class CustomUserDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for user retrieval"""
    class Meta:
        model = User
        fields = [
            'id', 'mobile_number', 'email', 'fullname', 'membership_number',
            'region', 'district', 'is_active', 'is_staff', 'is_verified',
            'date_joined', 'last_login', 'updated_at'
        ]
        read_only_fields = fields


class CustomUserUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating user without password"""
    class Meta:
        model = User
        fields = [
            'mobile_number', 'email', 'fullname', 'membership_number',
            'region', 'district', 'is_active', 'is_staff', 'is_verified'
        ]
        extra_kwargs = {
            'mobile_number': {'required': False, 'allow_blank': True},
            'email': {'required': False, 'allow_blank': True},
            'membership_number': {'required': False, 'allow_blank': True},
            'fullname': {'required': True},
        }
    
    def validate_mobile_number(self, value):
        """Validate Tanzanian phone number (allow empty)"""
        if not value or value == '':
            return None
        
        pattern = r'^(255)[0-9]{9}$'
        if not re.match(pattern, value):
            raise serializers.ValidationError(
                _('Please enter a valid Tanzanian phone number. Example: 255712345678')
            )
        return value