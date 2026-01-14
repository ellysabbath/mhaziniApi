from rest_framework import status, generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView
from django.contrib.auth import authenticate, login, logout
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from django.shortcuts import get_object_or_404

from .models import CustomUser, OTP
from .serializers import (
    UserRegistrationSerializer,
    UserLoginSerializer,
    PasswordResetRequestSerializer,
    PasswordResetVerifyOTPSerializer,
    PasswordResetConfirmSerializer,
    UserProfileSerializer,
    ChangePasswordSerializer,
    ResendOTPSerializer,
)
from .utils import AuthUtils
import logging

logger = logging.getLogger(__name__)









from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import AccessToken
from django.utils import timezone

class TokenValidateView(APIView):
    """View to validate token and check if user should be redirected to dashboard"""
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """Check if user is authenticated and token is valid"""
        # Token is already validated by JWTAuthentication
        user = request.user
        
        # Return user data
        return Response({
            'is_authenticated': True,
            'should_redirect_to_dashboard': True,
            'user': UserProfileSerializer(user).data,
            'message': _('Token is valid. User is authenticated.')
        }, status=status.HTTP_200_OK)








class UserRegistrationView(generics.CreateAPIView):
    """View for user registration"""
    serializer_class = UserRegistrationSerializer
    permission_classes = [permissions.AllowAny]
    
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        
        # Generate OTP for verification
        otp_obj = AuthUtils.create_otp(user, purpose='verification')
        
        # Send OTP via SMS
        sms_sent = AuthUtils.send_otp_sms(user, otp_obj.otp)
        
        # Send OTP via email
        email_sent = AuthUtils.send_otp_email(user, otp_obj.otp, 'verification')
        
        # Log activity
        AuthUtils.log_user_activity(user, 'profile_update', request)
        
        return Response({
            'message': _('Registration successful. Please verify your OTP.'),
            'user_id': user.id,
            'mobile_number': user.mobile_number,
            'email': user.email,
            'sms_sent': sms_sent,
            'email_sent': email_sent,
        }, status=status.HTTP_201_CREATED)


class VerifyAccountView(APIView):
    """View for verifying account with OTP"""
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        mobile_number = request.data.get('mobile_number')
        otp_code = request.data.get('otp')
        
        if not mobile_number or not otp_code:
            return Response({
                'error': _('Mobile number and OTP are required')
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Normalize phone number
        mobile_number = AuthUtils.normalize_tanzanian_phone(mobile_number)
        
        try:
            user = CustomUser.objects.get(mobile_number=mobile_number)
        except CustomUser.DoesNotExist:
            return Response({
                'error': _('User not found')
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Get OTP
        try:
            otp_obj = OTP.objects.filter(
                user=user,
                otp=otp_code,
                purpose='verification',
                is_used=False
            ).latest('created_at')
            
            if not otp_obj.is_valid():
                return Response({
                    'error': _('OTP has expired or already used')
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Mark OTP as used
            otp_obj.is_used = True
            otp_obj.save()
            
            # Activate user account
            user.is_verified = True
            user.save()
            
            # Generate tokens
            refresh = RefreshToken.for_user(user)
            
            # Log activity
            AuthUtils.log_user_activity(user, 'login', request)
            
            return Response({
                'message': _('Account verified successfully!'),
                'access_token': str(refresh.access_token),
                'refresh_token': str(refresh),
                'user': UserProfileSerializer(user).data
            }, status=status.HTTP_200_OK)
            
        except OTP.DoesNotExist:
            return Response({
                'error': _('Invalid OTP or OTP has expired')
            }, status=status.HTTP_400_BAD_REQUEST)


# class UserLoginView(TokenObtainPairView):
#     """View for user login"""
#     serializer_class = UserLoginSerializer
    
#     def post(self, request, *args, **kwargs):
#         serializer = self.get_serializer(data=request.data)
#         serializer.is_valid(raise_exception=True)
#         user = serializer.validated_data['user']
        
#         # Generate tokens with custom claims
#         refresh = RefreshToken.for_user(user)
        
#         # Add custom claims
#         refresh['mobile_number'] = user.mobile_number
#         refresh['user_id'] = user.id
#         refresh['should_redirect'] = True  # Flag for mobile app
        
#         # Log activity
#         AuthUtils.log_user_activity(user, 'login', request)
        
#         return Response({
#             'message': _('Login successful'),
#             'access_token': str(refresh.access_token),
#             'refresh_token': str(refresh),
#             'user': UserProfileSerializer(user).data,
#             'should_redirect_to_dashboard': True,  # Add this flag
#             'redirect_url': '/dashboard',  # Add redirect URL
#         }, status=status.HTTP_200_OK)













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





from .utils import TokenUtils

class CheckAuthStatusView(APIView):
    """Check authentication status for auto-redirect"""
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        """Check if user has valid token and should be redirected"""
        token = request.data.get('token')
        
        if not token:
            return Response({
                'is_authenticated': False,
                'should_redirect_to_dashboard': False,
                'message': _('No token provided')
            }, status=status.HTTP_200_OK)
        
        # Validate token
        is_valid, message = TokenUtils.validate_token(token)
        
        if is_valid:
            try:
                # Decode token to get user
                access_token = AccessToken(token)
                user_id = access_token['user_id']
                user = CustomUser.objects.get(id=user_id)
                
                return Response({
                    'is_authenticated': True,
                    'should_redirect_to_dashboard': True,
                    'redirect_url': '/dashboard',
                    'user': UserProfileSerializer(user).data,
                    'message': _('User is authenticated')
                }, status=status.HTTP_200_OK)
                
            except Exception as e:
                logger.error(f"Error getting user from token: {e}")
        
        return Response({
            'is_authenticated': False,
            'should_redirect_to_dashboard': False,
            'message': message
        }, status=status.HTTP_200_OK)








# Update LogoutView to blacklist token
class LogoutView(APIView):
    """View for user logout"""
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request):
        try:
            refresh_token = request.data.get('refresh_token')
            
            # Blacklist the refresh token
            if refresh_token:
                try:
                    token = RefreshToken(refresh_token)
                    token.blacklist()
                except Exception as e:
                    logger.warning(f"Could not blacklist token: {e}")
            
            # Also try to blacklist access token if provided
            access_token = request.headers.get('Authorization', '').replace('Bearer ', '')
            if access_token:
                try:
                    # You need to handle access token blacklisting differently
                    # or rely on refresh token blacklisting only
                    pass
                except:
                    pass
            
            # Log activity
            AuthUtils.log_user_activity(request.user, 'logout', request)
            
            logout(request)
            
            return Response({
                'message': _('Logout successful'),
                'should_redirect_to_login': True,
            }, status=status.HTTP_205_RESET_CONTENT)
            
        except Exception as e:
            logger.error(f"Logout error: {e}")
            return Response({
                'error': _('Error during logout')
            }, status=status.HTTP_400_BAD_REQUEST)







# In users/views.py add:
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework_simplejwt.authentication import JWTAuthentication

class CheckAutoRedirectView(APIView):
    """Check if user should be auto-redirected to dashboard"""
    authentication_classes = [JWTAuthentication]
    permission_classes = [AllowAny]  # Allow both authenticated and unauthenticated
    
    def get(self, request):
        # Check if user is authenticated
        if request.user and request.user.is_authenticated:
            # Check if user is verified and active
            if request.user.is_active and request.user.is_verified:
                return Response({
                    'success': True,
                    'should_redirect_to_dashboard': True,
                    'message': 'User is authenticated and should be redirected to dashboard',
                    'user': UserProfileSerializer(request.user).data,
                    'access_token': str(request.auth) if request.auth else None,
                }, status=status.HTTP_200_OK)
        
        return Response({
            'success': False,
            'should_redirect_to_dashboard': False,
            'message': 'User is not authenticated or account is not verified',
        }, status=status.HTTP_200_OK)

class ValidateTokenView(APIView):
    """Simple endpoint to validate token"""
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        return Response({
            'success': True,
            'user': UserProfileSerializer(request.user).data,
            'is_authenticated': True,
            'is_verified': request.user.is_verified,
            'is_active': request.user.is_active,
        }, status=status.HTTP_200_OK)





# views.py - Update your views for email-only support
from django.utils import timezone
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from django.contrib.auth import get_user_model
from django.utils.translation import gettext as _

from .serializers import (
    PasswordResetRequestSerializer,
    PasswordResetVerifyOTPSerializer,
    PasswordResetConfirmSerializer
)
from .models import OTP
from .utils import AuthUtils

CustomUser = get_user_model()

class PasswordResetRequestView(APIView):
    """View for requesting password reset via email"""
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        email = serializer.validated_data['email']
        
        user = get_object_or_404(CustomUser, email=email)
        
        # Create OTP
        otp_obj = AuthUtils.create_otp(user, purpose='password_reset')
        
        # Send OTP via email
        email_sent = AuthUtils.send_otp_email(user, otp_obj.otp, 'password_reset')
        
        return Response({
            'message': _('OTP sent to your email address.'),
            'email': user.email,
            'email_sent': email_sent,
        }, status=status.HTTP_200_OK)


class PasswordResetVerifyOTPView(APIView):
    """View for verifying OTP for password reset"""
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        serializer = PasswordResetVerifyOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        user = serializer.validated_data['user']
        otp_obj = serializer.validated_data['otp_obj']
        
        # Mark OTP as used
        otp_obj.is_used = True
        otp_obj.save()
        
        return Response({
            'message': _('OTP verified. You can now set a new password.'),
            'email': user.email,
            'verified': True
        }, status=status.HTTP_200_OK)


class PasswordResetConfirmView(APIView):
    """View for confirming password reset"""
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        email = serializer.validated_data['email']
        otp_code = serializer.validated_data['otp']
        new_password = serializer.validated_data['new_password']
        
        try:
            user = CustomUser.objects.get(email=email)
        except CustomUser.DoesNotExist:
            return Response({
                'error': _('User not found')
            }, status=status.HTTP_404_NOT_FOUND)
        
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
                return Response({
                    'error': _('OTP has expired. Please request a new OTP.')
                }, status=status.HTTP_400_BAD_REQUEST)
            
        except OTP.DoesNotExist:
            return Response({
                'error': _('OTP not verified. Please verify OTP first.')
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Set new password
        user.set_password(new_password)
        user.save()
        
        # Log activity
        AuthUtils.log_user_activity(user, 'password_change', request)
        
        return Response({
            'message': _('Password reset successfully. You can now login.')
        }, status=status.HTTP_200_OK)









        

class UserProfileView(generics.RetrieveUpdateAPIView):
    """View for user profile"""
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_object(self):
        return self.request.user
    
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        
        # Log activity
        AuthUtils.log_user_activity(instance, 'profile_update', request)
        
        return Response({
            'message': _('Profile updated successfully'),
            'user': serializer.data
        })


class ChangePasswordView(APIView):
    """View for changing password"""
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request):
        serializer = ChangePasswordSerializer(
            data=request.data,
            context={'request': request}
        )
        serializer.is_valid(raise_exception=True)
        
        user = request.user
        new_password = serializer.validated_data['new_password']
        
        # Set new password
        user.set_password(new_password)
        user.save()
        
        # Log activity
        AuthUtils.log_user_activity(user, 'password_change', request)
        
        return Response({
            'message': _('Password changed successfully')
        }, status=status.HTTP_200_OK)


class ResendOTPView(APIView):
    """View for resending OTP"""
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        serializer = ResendOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        mobile_number = serializer.validated_data['mobile_number']
        purpose = serializer.validated_data['purpose']
        
        # Normalize phone number
        mobile_number = AuthUtils.normalize_tanzanian_phone(mobile_number)
        
        try:
            user = CustomUser.objects.get(mobile_number=mobile_number)
        except CustomUser.DoesNotExist:
            return Response({
                'error': _('User not found')
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Create new OTP
        otp_obj = AuthUtils.create_otp(user, purpose=purpose)
        
        # Send OTP via SMS
        sms_sent = AuthUtils.send_otp_sms(user, otp_obj.otp)
        
        # Send OTP via email
        email_sent = AuthUtils.send_otp_email(user, otp_obj.otp, purpose)
        
        return Response({
            'message': _('New OTP sent successfully.'),
            'mobile_number': user.mobile_number,
            'email': user.email,
            'sms_sent': sms_sent,
            'email_sent': email_sent,
        }, status=status.HTTP_200_OK)