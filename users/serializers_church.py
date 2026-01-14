# users/serializers_church.py
from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from decimal import Decimal
import re
from .models import Church, CustomUser, UserDonates


class ChurchMemberSerializer(serializers.ModelSerializer):
    """Serializer for church members"""
    class Meta:
        model = CustomUser
        fields = ('id', 'mobile_number', 'fullname', 'email', 
                 'membership_number', 'region', 'district')
        read_only_fields = fields


class ChurchSerializer(serializers.ModelSerializer):
    """Serializer for Church model"""
    total_members = serializers.IntegerField(read_only=True)
    active_members = serializers.IntegerField(read_only=True)
    formatted_location = serializers.CharField(read_only=True)
    leader_name = serializers.CharField(source='leader.fullname', read_only=True)
    leader_mobile = serializers.CharField(source='leader.mobile_number', read_only=True)
    
    class Meta:
        model = Church
        fields = (
            'id', 'church_name', 'description', 
            'region', 'district', 'ward', 'village',
            'phone_number', 'email',
            'leader', 'leader_name', 'leader_mobile',
            'is_active', 'established_date',
            'total_members', 'active_members', 'formatted_location',
            'created_at', 'updated_at'
        )
        read_only_fields = ('created_at', 'updated_at', 
                           'total_members', 'active_members', 
                           'formatted_location')
    
    def validate_phone_number(self, value):
        """Validate church phone number"""
        if value:
            # Remove all non-digit characters
            digits = ''.join(filter(str.isdigit, value))
            
            # Normalize Tanzanian phone number
            if digits.startswith('0'):
                digits = '255' + digits[1:]
            elif len(digits) == 9:
                digits = '255' + digits
            
            # Validate format
            if not re.match(CustomUser.TANZANIAN_PHONE_REGEX, digits):
                raise serializers.ValidationError(
                    _('Please enter a valid Tanzanian phone number. Example: 255712345678')
                )
            
            return digits
        return value


class ChurchCreateSerializer(ChurchSerializer):
    """Serializer for creating a church"""
    class Meta(ChurchSerializer.Meta):
        fields = ChurchSerializer.Meta.fields


class ChurchUpdateSerializer(ChurchSerializer):
    """Serializer for updating a church"""
    class Meta(ChurchSerializer.Meta):
        fields = ChurchSerializer.Meta.fields


class ChurchDetailSerializer(ChurchSerializer):
    """Detailed serializer for Church with members"""
    members = ChurchMemberSerializer(many=True, read_only=True)
    
    class Meta(ChurchSerializer.Meta):
        fields = ChurchSerializer.Meta.fields + ('members',)


class AddRemoveMemberSerializer(serializers.Serializer):
    """Serializer for adding/removing members from church"""
    user_id = serializers.IntegerField(
        required=True,
        help_text=_('ID of the user to add/remove')
    )
    
    def validate_user_id(self, value):
        """Validate user exists"""
        try:
            user = CustomUser.objects.get(id=value)
        except CustomUser.DoesNotExist:
            raise serializers.ValidationError(
                _('User with this ID does not exist')
            )
        return value


class ChurchMemberListSerializer(serializers.ModelSerializer):
    """Serializer for listing church members with details"""
    class Meta:
        model = CustomUser
        fields = ('id', 'mobile_number', 'fullname', 'email', 
                 'membership_number', 'region', 'district',
                 'date_joined', 'last_login')


class ChurchSearchSerializer(serializers.Serializer):
    """Serializer for church search"""
    search = serializers.CharField(required=False)
    region = serializers.CharField(required=False)
    district = serializers.CharField(required=False)
    is_active = serializers.BooleanField(required=False)


from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from .models import UserDonates


class UserDonatesSerializer(serializers.ModelSerializer):
    """Serializer for UserDonates model"""
    user_fullname = serializers.CharField(source='user.fullname', read_only=True)
    church_name = serializers.CharField(source='church.church_name', read_only=True)
    receipt_url = serializers.SerializerMethodField()
    
    class Meta:
        model = UserDonates
        fields = [
            'id', 'receipt_number', 'user', 'user_fullname', 'church', 'church_name',
            'amount', 'donation_type', 'direction', 'zaka_amount', 'sadaka_pamoja_ctf',
            'sadaka_pamoja_kanisa', 'jumla_fedha_kanisa', 'jumla_ya_fedha_ctf',
            'jumla_ya_fedha_zote', 'amount_in_words', 'description', 'donation_date',
            'receipt_url', 'receipt_pdf', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'receipt_number', 'zaka_amount', 'sadaka_pamoja_ctf', 'sadaka_pamoja_kanisa',
            'jumla_fedha_kanisa', 'jumla_ya_fedha_ctf', 'jumla_ya_fedha_zote',
            'amount_in_words', 'receipt_url', 'receipt_pdf', 'donation_date', 
            'created_at', 'updated_at'
        ]
    
    def get_receipt_url(self, obj):
        if obj.receipt_pdf:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.receipt_pdf.url)
        return None
    
    def update(self, instance, validated_data):
        """Update donation and regenerate receipt if needed"""
        # Store old values
        old_amount = instance.amount
        old_type = instance.donation_type
        old_direction = instance.direction
        
        # Update instance
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        
        # Check if changes require PDF regeneration
        if (instance.amount != old_amount or 
            instance.donation_type != old_type or 
            instance.direction != old_direction):
            instance.save(force_generate=True)
        else:
            instance.save()
        
        return instance