# users/urls.py

from django.urls import path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView
from . import views
from . import views_church
from . import views_admin

# Create a router for standard CRUD operations
router = DefaultRouter()
router.register(r'users', views_admin.CustomUserViewSet, basename='user')
router.register(r'donations', views_church.UserDonatesViewSet, basename='donation')

urlpatterns = [
    # Authentication endpoints
    path('register/', views.UserRegistrationView.as_view(), name='register'),
    path('verify-account/', views.VerifyAccountView.as_view(), name='verify-account'),
    path('login/', views.UserLoginView.as_view(), name='login'),
    path('logout/', views.LogoutView.as_view(), name='logout'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    
    # Password reset endpoints
    path('password-reset/request/', views.PasswordResetRequestView.as_view(), 
         name='password-reset-request'),
    path('password-reset/verify-otp/', views.PasswordResetVerifyOTPView.as_view(), 
         name='password-reset-verify-otp'),
    path('password-reset/confirm/', views.PasswordResetConfirmView.as_view(), 
         name='password-reset-confirm'),
    
    # User profile endpoints
    path('profile/', views.UserProfileView.as_view(), name='profile'),
    path('change-password/', views.ChangePasswordView.as_view(), name='change-password'),
    
    # OTP endpoints
    path('resend-otp/', views.ResendOTPView.as_view(), name='resend-otp'),
    
    # Church endpoints
    path('churches/', views_church.ChurchListView.as_view(), name='church-list'),
    path('churches/search/', views_church.SearchChurchesView.as_view(), name='church-search'),
    path('churches/statistics/', views_church.ChurchStatisticsView.as_view(), name='church-statistics'),
    path('churches/<int:pk>/', views_church.ChurchDetailView.as_view(), name='church-detail'),
    path('churches/<int:pk>/members/', views_church.ChurchMembersView.as_view(), name='church-members'),
    path('churches/<int:pk>/add-member/', views_church.AddChurchMemberView.as_view(), name='add-church-member'),
    path('churches/<int:pk>/remove-member/', views_church.RemoveChurchMemberView.as_view(), name='remove-church-member'),
    path('churches/<int:pk>/statistics/', views_church.ChurchStatisticsView.as_view(), name='church-specific-statistics'),
    
    # User churches endpoint
    path('user/churches/', views_church.UserChurchesView.as_view(), name='user-churches'),
    
    # Donation report endpoints
    path('donations/summary/', views_church.UserDonatesViewSet.as_view({'get': 'summary'}), 
         name='donations-summary'),
    path('donations/generate-report/', views_church.UserDonatesViewSet.as_view({'get': 'generate_report'}), 
         name='donations-generate-report'),
    path('donations/export-csv/', views_church.UserDonatesViewSet.as_view({'get': 'export_csv'}), 
         name='donations-export-csv'),
    
    # Individual donation endpoints
    path('donations/<int:pk>/download-receipt/', 
         views_church.UserDonatesViewSet.as_view({'get': 'download_receipt'}), 
         name='donation-download-receipt'),
    path('donations/<int:pk>/view-receipt/', 
         views_church.UserDonatesViewSet.as_view({'get': 'view_receipt'}), 
         name='donation-view-receipt'),
    path('donations/<int:pk>/regenerate-receipt/', 
         views_church.UserDonatesViewSet.as_view({'post': 'regenerate_receipt'}), 
         name='donation-regenerate-receipt'),

    path('check-status/', views.CheckAuthStatusView.as_view(), name='check-auth-status'),

    path('api/token/validate/', views.TokenValidateView.as_view(), name='token-validate'),
    path('api/auth/status/', views.CheckAuthStatusView.as_view(), name='auth-status'),
    path('api/auth/check-redirect/', views.CheckAutoRedirectView.as_view(), name='check-redirect'),
    path('api/auth/validate-token/', views.ValidateTokenView.as_view(), name='validate-token'),
]

# Add router URLs (standard CRUD: list, create, retrieve, update, destroy)
urlpatterns += router.urls