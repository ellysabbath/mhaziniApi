# Create a new file: users/middleware.py
from django.utils.deprecation import MiddlewareMixin
from django.shortcuts import redirect
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, AuthenticationFailed
from rest_framework_simplejwt.tokens import AccessToken

class AutoRedirectMiddleware(MiddlewareMixin):
    """Middleware to auto-redirect authenticated users to dashboard"""
    
    def process_view(self, request, view_func, view_args, view_kwargs):
        # Skip for API endpoints and static files
        if request.path.startswith('/api/') or request.path.startswith('/static/'):
            return None
        
        # Check if this is a mobile app request (based on user agent or custom header)
        user_agent = request.META.get('HTTP_USER_AGENT', '').lower()
        is_mobile_app = 'mobile' in user_agent or 'app' in user_agent
        
        # Also check for custom header
        if request.headers.get('X-Mobile-App') == 'true':
            is_mobile_app = True
        
        if is_mobile_app and request.path == '/' or request.path == '/login':
            # Check for token in Authorization header
            auth_header = request.headers.get('Authorization', '')
            if auth_header.startswith('Bearer '):
                token = auth_header.split(' ')[1]
                try:
                    # Validate token
                    valid_token = AccessToken(token)
                    
                    # If token is valid, redirect to dashboard
                    # In a real mobile app, this would be handled client-side
                    # For API, we return a flag indicating redirect
                    request.should_redirect_to_dashboard = True
                    
                except Exception:
                    # Token is invalid, don't redirect
                    request.should_redirect_to_dashboard = False
        
        return None