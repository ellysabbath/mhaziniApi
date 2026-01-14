# users/views_admin.py
from rest_framework import viewsets, status, filters
from rest_framework.response import Response
from rest_framework.decorators import action
from django.shortcuts import get_object_or_404
from django.db.models import Q
from django.contrib.auth import get_user_model
from .serializers import (
    CustomUserAdminSerializer,
    CustomUserListSerializer,
    CustomUserDetailSerializer,
    CustomUserUpdateSerializer
)

User = get_user_model()


class CustomUserViewSet(viewsets.ModelViewSet):
    """
    ViewSet for CustomUser model with full CRUD operations
    NO AUTHENTICATION - OPEN ACCESS
    """
    
    queryset = User.objects.all().order_by('-date_joined')
    serializer_class = CustomUserAdminSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['mobile_number', 'email', 'fullname', 'membership_number', 'region', 'district']
    ordering_fields = ['date_joined', 'fullname', 'mobile_number']
    
    def get_serializer_class(self):
        """Return appropriate serializer based on action"""
        if self.action == 'list':
            return CustomUserListSerializer
        elif self.action == 'retrieve':
            return CustomUserDetailSerializer
        elif self.action in ['update', 'partial_update']:
            return CustomUserUpdateSerializer
        return CustomUserAdminSerializer
    
    def get_queryset(self):
        """Filter users based on query parameters"""
        queryset = User.objects.all()
        
        # Filter by is_active
        is_active = self.request.query_params.get('is_active')
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active.lower() == 'true')
        
        # Filter by is_verified
        is_verified = self.request.query_params.get('is_verified')
        if is_verified is not None:
            queryset = queryset.filter(is_verified=is_verified.lower() == 'true')
        
        # Filter by is_staff
        is_staff = self.request.query_params.get('is_staff')
        if is_staff is not None:
            queryset = queryset.filter(is_staff=is_staff.lower() == 'true')
        
        # Filter by region
        region = self.request.query_params.get('region')
        if region:
            queryset = queryset.filter(region__icontains=region)
        
        # Filter by district
        district = self.request.query_params.get('district')
        if district:
            queryset = queryset.filter(district__icontains=district)
        
        # Filter by date range
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        if start_date and end_date:
            queryset = queryset.filter(date_joined__date__range=[start_date, end_date])
        elif start_date:
            queryset = queryset.filter(date_joined__date__gte=start_date)
        elif end_date:
            queryset = queryset.filter(date_joined__date__lte=end_date)
        
        return queryset.order_by('-date_joined')
    
    def create(self, request, *args, **kwargs):
        """Create a new user"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        
        headers = self.get_success_headers(serializer.data)
        return Response(
            {
                'message': 'User created successfully',
                'user': serializer.data
            },
            status=status.HTTP_201_CREATED,
            headers=headers
        )
    
    def update(self, request, *args, **kwargs):
        """Update user"""
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        
        return Response(
            {
                'message': 'User updated successfully',
                'user': serializer.data
            },
            status=status.HTTP_200_OK
        )
    
    def destroy(self, request, *args, **kwargs):
        """Delete user"""
        instance = self.get_object()
        user_data = {
            'id': instance.id,
            'fullname': instance.fullname,
            'mobile_number': instance.mobile_number
        }
        
        self.perform_destroy(instance)
        
        return Response(
            {
                'message': 'User deleted successfully',
                'deleted_user': user_data
            },
            status=status.HTTP_200_OK
        )
    
    @action(detail=False, methods=['get'])
    def search(self, request):
        """Search users by various criteria"""
        query = request.query_params.get('q', '').strip()
        
        if not query:
            return Response(
                {'error': 'Search query is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        users = User.objects.filter(
            Q(mobile_number__icontains=query) |
            Q(fullname__icontains=query) |
            Q(email__icontains=query) |
            Q(membership_number__icontains=query) |
            Q(region__icontains=query) |
            Q(district__icontains=query)
        ).order_by('-date_joined')
        
        serializer = self.get_serializer(users, many=True)
        
        return Response({
            'count': users.count(),
            'results': serializer.data
        })
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """Get user statistics"""
        total_users = User.objects.count()
        active_users = User.objects.filter(is_active=True).count()
        verified_users = User.objects.filter(is_verified=True).count()
        staff_users = User.objects.filter(is_staff=True).count()
        
        # Users by region
        region_stats = list(
            User.objects.exclude(region__isnull=True)
            .exclude(region='')
            .values('region')
            .annotate(count=models.Count('id'))
            .order_by('-count')
        )
        
        # Users by district
        district_stats = list(
            User.objects.exclude(district__isnull=True)
            .exclude(district='')
            .values('district')
            .annotate(count=models.Count('id'))
            .order_by('-count')[:10]  # Top 10 districts
        )
        
        # Recent registrations (last 7 days)
        from django.utils import timezone
        from datetime import timedelta
        
        seven_days_ago = timezone.now() - timedelta(days=7)
        recent_users = User.objects.filter(date_joined__gte=seven_days_ago).count()
        
        return Response({
            'total_users': total_users,
            'active_users': active_users,
            'inactive_users': total_users - active_users,
            'verified_users': verified_users,
            'unverified_users': total_users - verified_users,
            'staff_users': staff_users,
            'regular_users': total_users - staff_users,
            'recent_users_7_days': recent_users,
            'region_distribution': region_stats,
            'top_districts': district_stats,
        })
    
    @action(detail=True, methods=['post'])
    def activate(self, request, pk=None):
        """Activate a user"""
        user = self.get_object()
        
        if user.is_active:
            return Response(
                {'message': 'User is already active'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user.is_active = True
        user.save()
        
        return Response({
            'message': 'User activated successfully',
            'user_id': user.id,
            'fullname': user.fullname,
            'is_active': user.is_active
        })
    
    @action(detail=True, methods=['post'])
    def deactivate(self, request, pk=None):
        """Deactivate a user"""
        user = self.get_object()
        
        if not user.is_active:
            return Response(
                {'message': 'User is already inactive'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user.is_active = False
        user.save()
        
        return Response({
            'message': 'User deactivated successfully',
            'user_id': user.id,
            'fullname': user.fullname,
            'is_active': user.is_active
        })
    
    @action(detail=True, methods=['post'])
    def verify(self, request, pk=None):
        """Verify a user"""
        user = self.get_object()
        
        if user.is_verified:
            return Response(
                {'message': 'User is already verified'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user.is_verified = True
        user.save()
        
        return Response({
            'message': 'User verified successfully',
            'user_id': user.id,
            'fullname': user.fullname,
            'is_verified': user.is_verified
        })
    
    @action(detail=True, methods=['post'])
    def unverify(self, request, pk=None):
        """Unverify a user"""
        user = self.get_object()
        
        if not user.is_verified:
            return Response(
                {'message': 'User is already unverified'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user.is_verified = False
        user.save()
        
        return Response({
            'message': 'User unverified successfully',
            'user_id': user.id,
            'fullname': user.fullname,
            'is_verified': user.is_verified
        })
    
    @action(detail=True, methods=['post'])
    def make_staff(self, request, pk=None):
        """Make user a staff member"""
        user = self.get_object()
        
        if user.is_staff:
            return Response(
                {'message': 'User is already a staff member'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user.is_staff = True
        user.save()
        
        return Response({
            'message': 'User is now a staff member',
            'user_id': user.id,
            'fullname': user.fullname,
            'is_staff': user.is_staff
        })
    
    @action(detail=True, methods=['post'])
    def remove_staff(self, request, pk=None):
        """Remove staff status from user"""
        user = self.get_object()
        
        if not user.is_staff:
            return Response(
                {'message': 'User is not a staff member'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user.is_staff = False
        user.save()
        
        return Response({
            'message': 'Staff status removed from user',
            'user_id': user.id,
            'fullname': user.fullname,
            'is_staff': user.is_staff
        })