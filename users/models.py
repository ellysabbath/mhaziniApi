# users/models.py
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from django.core.validators import RegexValidator, MinValueValidator
from decimal import Decimal
import random
import string
from datetime import timedelta
import os
from django.conf import settings


class CustomUserManager(BaseUserManager):
    """Custom manager for CustomUser model"""
    
    def create_user(self, mobile_number=None, email=None, fullname=None, membership_number=None, password=None, **extra_fields):
        """Create and return a regular user - Only fullname is required"""
        if not fullname:
            raise ValueError(_('Full name is required'))
        
        # Set empty values for optional fields
        if not mobile_number:
            mobile_number = ''
        if not email:
            email = ''
        if not membership_number:
            membership_number = ''
        
        # Normalize Tanzanian phone numbers if provided
        if mobile_number:
            mobile_number = self.normalize_tanzanian_phone(mobile_number)
        
        # Normalize email
        email = self.normalize_email(email) if email else ''
        
        user = self.model(
            mobile_number=mobile_number,
            email=email,
            fullname=fullname,
            membership_number=membership_number,
            **extra_fields
        )
        
        if password:
            user.set_password(password)
        user.save(using=self._db)
        return user
    
    def create_superuser(self, mobile_number=None, email=None, fullname=None, membership_number=None, password=None, **extra_fields):
        """Create and return a superuser"""
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)
        
        if extra_fields.get('is_staff') is not True:
            raise ValueError(_('Superuser must have is_staff=True.'))
        if extra_fields.get('is_superuser') is not True:
            raise ValueError(_('Superuser must have is_superuser=True.'))
        
        # Superusers require all fields
        if not mobile_number:
            raise ValueError(_('Mobile number is required for superuser'))
        if not email:
            raise ValueError(_('Email is required for superuser'))
        if not fullname:
            raise ValueError(_('Full name is required for superuser'))
        if not membership_number:
            raise ValueError(_('Membership number is required for superuser'))
        if not password:
            raise ValueError(_('Password is required for superuser'))
        
        return self.create_user(mobile_number, email, fullname, membership_number, password, **extra_fields)
    
    def normalize_tanzanian_phone(self, phone_number):
        """Normalize Tanzanian phone number to format: 255XXXXXXXXX"""
        if not phone_number:
            return ''
        
        # Remove all non-digit characters
        digits = ''.join(filter(str.isdigit, phone_number))
        
        if not digits:
            return ''
        
        # Handle different formats
        if digits.startswith('0'):
            # Convert 07... to 2557...
            return '255' + digits[1:]
        elif digits.startswith('255'):
            # Already in correct format
            return digits
        elif len(digits) == 9:
            # Assume it's without country code
            return '255' + digits
        else:
            # Return as is
            return digits


class CustomUser(AbstractBaseUser, PermissionsMixin):
    """Custom User Model"""
    
    # Tanzanian phone number validator (optional)
    TANZANIAN_PHONE_REGEX = r'^(255)[0-9]{9}$|^$'  # Allow empty string
    mobile_number = models.CharField(
        _('Mobile Number'),
        max_length=15,
        unique=True,  # Change to False to allow duplicates (empty strings)
        blank=True,    # Allow blank
        null=True,     # Allow null
        validators=[
            RegexValidator(
                regex=TANZANIAN_PHONE_REGEX,
                message=_('Please enter a valid Tanzanian phone number or leave empty. Example: 255712345678')
            )
        ]
    )
    
    email = models.EmailField(
        _('Email'),
        unique=False,  # Change to False
        max_length=255,
        blank=True,    # Allow blank
        null=True,     # Allow null
    )
    
    fullname = models.CharField(
        _('Full Name'),
        max_length=255
    )
    
    membership_number = models.CharField(
        _('Membership Number'),
        max_length=50,
        unique=False,  # Change to False
        blank=True,    # Allow blank
        null=True,     # Allow null
    )
    
    # Status fields
    is_active = models.BooleanField(_('Active'), default=True)
    is_staff = models.BooleanField(_('Staff'), default=False)
    is_verified = models.BooleanField(_('Verified'), default=False)
    
    # Additional fields
    region = models.CharField(
        _('Region'),
        max_length=100,
        blank=True,
        null=True
    )
    
    district = models.CharField(
        _('District'),
        max_length=100,
        blank=True,
        null=True
    )
    
    # Timestamps
    date_joined = models.DateTimeField(_('Date Joined'), auto_now_add=True)
    last_login = models.DateTimeField(_('Last Login'), auto_now=True)
    updated_at = models.DateTimeField(_('Updated At'), auto_now=True)
    
    objects = CustomUserManager()
    
    USERNAME_FIELD = 'mobile_number'  # Still use mobile number for login, but can be empty
    REQUIRED_FIELDS = ['fullname']  # Only fullname is required
    
    class Meta:
        verbose_name = _('User')
        verbose_name_plural = _('Users')
        # Add unique constraint for non-empty values
        constraints = [
            models.UniqueConstraint(
                fields=['mobile_number'],
                name='unique_mobile_number',
                condition=~models.Q(mobile_number='')
            ),
            models.UniqueConstraint(
                fields=['email'],
                name='unique_email',
                condition=~models.Q(email='')
            ),
            models.UniqueConstraint(
                fields=['membership_number'],
                name='unique_membership_number',
                condition=~models.Q(membership_number='')
            ),
        ]
    
    def __str__(self):
        return f"{self.fullname} ({self.mobile_number or 'No phone'})"
    
    def get_full_name(self):
        return self.fullname
    
    def get_short_name(self):
        return self.fullname.split()[0] if self.fullname else ''
    
    def clean(self):
        """Custom validation"""
        super().clean()
        
        # Ensure empty strings become None for consistency
        if not self.mobile_number:
            self.mobile_number = None
        if not self.email:
            self.email = None
        if not self.membership_number:
            self.membership_number = None

class OTP(models.Model):
    """Model for storing OTPs"""
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='otps')
    otp = models.CharField(_('OTP'), max_length=6)
    purpose = models.CharField(
        _('Purpose'),
        max_length=50,
        choices=[
            ('password_reset', _('Password Reset')),
            ('verification', _('Verification')),
            ('login', _('Login')),
        ]
    )
    created_at = models.DateTimeField(_('Created At'), auto_now_add=True)
    expires_at = models.DateTimeField(_('Expires At'))
    is_used = models.BooleanField(_('Is Used'), default=False)
    
    class Meta:
        verbose_name = _('OTP')
        verbose_name_plural = _('OTPs')
    
    def is_valid(self):
        return timezone.now() <= self.expires_at and not self.is_used
    
    def save(self, *args, **kwargs):
        if not self.expires_at:
            self.expires_at = timezone.now() + timedelta(minutes=10)
        super().save(*args, **kwargs)


class UserActivity(models.Model):
    """Model to track user activities"""
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='activities')
    activity_type = models.CharField(
        _('Activity Type'),
        max_length=50,
        choices=[
            ('login', _('Login')),
            ('logout', _('Logout')),
            ('password_change', _('Password Change')),
            ('profile_update', _('Profile Update')),
        ]
    )
    ip_address = models.GenericIPAddressField(_('IP Address'), blank=True, null=True)
    user_agent = models.TextField(_('User Agent'), blank=True, null=True)
    created_at = models.DateTimeField(_('Created At'), auto_now_add=True)
    
    class Meta:
        verbose_name = _('User Activity')
        verbose_name_plural = _('User Activities')
    
    def __str__(self):
        return f"{self.user.fullname} - {self.activity_type}"


class Church(models.Model):
    """Church model for managing churches and their members"""
    
    church_name = models.CharField(
        _('Church Name'),
        max_length=255,
        unique=True
    )
    
    description = models.TextField(
        _('Description'),
        blank=True,
        null=True
    )
    
    # Location fields
    region = models.CharField(
        _('Region'),
        max_length=100,
        blank=True,
        null=True
    )
    
    district = models.CharField(
        _('District'),
        max_length=100,
        blank=True,
        null=True
    )
    
    ward = models.CharField(
        _('Ward'),
        max_length=100,
        blank=True,
        null=True
    )
    
    village = models.CharField(
        _('Village/Street'),
        max_length=100,
        blank=True,
        null=True
    )
    
    # Contact information
    phone_number = models.CharField(
        _('Church Phone Number'),
        max_length=15,
        blank=True,
        null=True
    )
    
    email = models.EmailField(
        _('Church Email'),
        max_length=255,
        blank=True,
        null=True
    )
    
    # Church leader
    leader = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        related_name='led_churches',
        null=True,
        blank=True
    )
    
    # Members of the church
    members = models.ManyToManyField(
        CustomUser,
        related_name='churches',
        blank=True
    )
    
    # Status
    is_active = models.BooleanField(_('Active'), default=True)
    
    # Timestamps
    created_at = models.DateTimeField(_('Created At'), auto_now_add=True)
    updated_at = models.DateTimeField(_('Updated At'), auto_now=True)
    established_date = models.DateField(
        _('Established Date'),
        blank=True,
        null=True
    )
    
    class Meta:
        verbose_name = _('Church')
        verbose_name_plural = _('Churches')
    
    def __str__(self):
        return self.church_name
    
    @property
    def total_members(self):
        return self.members.count()
    
    @property
    def active_members(self):
        return self.members.filter(is_active=True).count()


# users/models.py - Update UserDonates model

from django.db import models
from django.utils.translation import gettext_lazy as _
from django.core.validators import MinValueValidator
from decimal import Decimal
from .models import CustomUser, Church


class UserDonates(models.Model):
    """User Donations Model"""
    
    DIRECTION_CHOICES = [
        ('CTF', 'CTF'),
        ('KANISA_MAHALIA', 'KANISA MAHALIA'),
        ('MTAA', 'MTAA'),
    ]
    
    TYPE_CHOICES = [
        ('zaka', 'Zaka'),
        ('sadaka', 'Sadaka'),
        ('mchango', 'Mchango'),
        ('nyingine', 'Nyingine'),
    ]
    
    # Basic fields
    receipt_number = models.CharField(_('Receipt Number'), max_length=50, unique=True, editable=False)
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='donations')
    church = models.ForeignKey(Church, on_delete=models.CASCADE, related_name='donations')
    amount = models.DecimalField(_('Amount'), max_digits=12, decimal_places=2, 
                                validators=[MinValueValidator(Decimal('0.01'))])
    donation_type = models.CharField(_('Donation Type'), max_length=20, choices=TYPE_CHOICES, default='sadaka')
    direction = models.CharField(_('Direction'), max_length=20, choices=DIRECTION_CHOICES, blank=True, null=True)
    
    # Auto-calculated fields
    zaka_amount = models.DecimalField(_('Zaka Amount'), max_digits=12, decimal_places=2, default=0, editable=False)
    sadaka_pamoja_ctf = models.DecimalField(_('Sadaka Pamoja CTF'), max_digits=12, decimal_places=2, default=0, editable=False)
    sadaka_pamoja_kanisa = models.DecimalField(_('Sadaka Pamoja Kanisa'), max_digits=12, decimal_places=2, default=0, editable=False)
    
    # Summary fields
    jumla_fedha_kanisa = models.DecimalField(_('Jumla Fedha Kanisa'), max_digits=12, decimal_places=2, default=0, editable=False)
    jumla_ya_fedha_ctf = models.DecimalField(_('Jumla Fedha CTF'), max_digits=12, decimal_places=2, default=0, editable=False)
    jumla_ya_fedha_zote = models.DecimalField(_('Jumla Fedha Zote'), max_digits=12, decimal_places=2, default=0, editable=False)
    
    # Receipt fields
    amount_in_words = models.TextField(_('Amount in Words'), blank=True)
    receipt_pdf = models.FileField(_('Receipt PDF'), upload_to='receipts/%Y/%m/%d/', blank=True, null=True)
    
    # Additional
    description = models.TextField(_('Description'), blank=True, null=True)
    donation_date = models.DateField(_('Donation Date'), auto_now_add=True)
    created_at = models.DateTimeField(_('Created At'), auto_now_add=True)
    updated_at = models.DateTimeField(_('Updated At'), auto_now=True)
    
    class Meta:
        verbose_name = _('User Donation')
        verbose_name_plural = _('User Donations')
    
    def __str__(self):
        return f"{self.receipt_number} - {self.user.fullname} - {self.amount}"
    
    def save(self, *args, **kwargs):
        # Generate receipt number if not exists
        if not self.receipt_number:
            self.receipt_number = self.generate_receipt_number()
        
        # Calculate amounts based on donation type
        self.calculate_amounts()
        
        # Generate amount in words
        if not self.amount_in_words:
            self.amount_in_words = self.amount_to_swahili_words()
        
        # Check if we need to generate PDF
        force_generate = kwargs.pop('force_generate', False)
        
        # Call parent save
        super().save(*args, **kwargs)
        
        # Generate PDF if needed
        if force_generate or not self.receipt_pdf:
            self.generate_receipt_pdf()
    
    def calculate_amounts(self):
        """Calculate amounts based on donation type and direction"""
        amount_decimal = Decimal(str(self.amount))
        
        if self.donation_type == 'zaka':
            # If donation is Zaka, 100% goes to CTF
            self.zaka_amount = amount_decimal
            self.sadaka_pamoja_ctf = Decimal('0')
            self.sadaka_pamoja_kanisa = Decimal('0')
        else:
            # For other donation types, check direction
            if not self.direction or self.direction == 'CTF':
                # Default CTF distribution: 50% zaka, 50% sadaka
                # Within sadaka: 58% to CTF, 42% to church
                self.zaka_amount = amount_decimal * Decimal('0.50')
                sadaka_total = amount_decimal * Decimal('0.50')
                self.sadaka_pamoja_ctf = sadaka_total * Decimal('0.58')
                self.sadaka_pamoja_kanisa = sadaka_total * Decimal('0.42')
            elif self.direction == 'KANISA_MAHALIA':
                # All to church
                self.zaka_amount = Decimal('0')
                self.sadaka_pamoja_ctf = Decimal('0')
                self.sadaka_pamoja_kanisa = amount_decimal
            elif self.direction == 'MTAA':
                # All to church (MTAA)
                self.zaka_amount = Decimal('0')
                self.sadaka_pamoja_ctf = Decimal('0')
                self.sadaka_pamoja_kanisa = amount_decimal
        
        # Calculate totals
        self.jumla_fedha_kanisa = self.sadaka_pamoja_kanisa
        self.jumla_ya_fedha_ctf = self.zaka_amount + self.sadaka_pamoja_ctf
        self.jumla_ya_fedha_zote = self.jumla_fedha_kanisa + self.jumla_ya_fedha_ctf
    
    def generate_receipt_number(self):
        """Generate unique receipt number"""
        import datetime
        date_str = datetime.date.today().strftime('%Y%m%d')
        count = UserDonates.objects.filter(donation_date=datetime.date.today()).count() + 1
        return f"STK-{date_str}-{count:04d}"
    
    def amount_to_swahili_words(self):
        """Convert amount to Swahili words"""
        try:
            amount_int = int(self.amount)
            
            if amount_int == 0:
                return "Sifuri"
            
            # Simple conversion for now
            if amount_int < 1000:
                return f"Shilingi {amount_int:,}"
            elif amount_int < 1000000:
                thousands = amount_int // 1000
                remainder = amount_int % 1000
                if remainder > 0:
                    return f"Elfu {thousands:,} na {remainder:,}"
                return f"Elfu {thousands:,}"
            else:
                millions = amount_int // 1000000
                remainder = amount_int % 1000000
                if remainder > 0:
                    return f"Milion {millions:,} na {remainder:,}"
                return f"Milion {millions:,}"
        except:
            return f"Shilingi {self.amount:,.2f}"
    
    def generate_receipt_pdf(self):
        """Generate PDF receipt"""
        try:
            from reportlab.pdfgen import canvas
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.units import cm
            import os
            from django.conf import settings
            
            # Create directory if not exists
            date_path = self.donation_date.strftime('%Y/%m/%d')
            full_directory = os.path.join(settings.MEDIA_ROOT, 'receipts', date_path)
            os.makedirs(full_directory, exist_ok=True)
            
            filename = f"receipt_{self.receipt_number}.pdf"
            filepath = os.path.join(full_directory, filename)
            media_path = f'receipts/{date_path}/{filename}'
            
            c = canvas.Canvas(filepath, pagesize=A4)
            width, height = A4
            
            # Header
            c.setFont("Helvetica-Bold", 16)
            c.drawCentredString(width/2, height-2*cm, "SEVENTH-DAY ADVENTIST CHURCH")
            c.setFont("Helvetica-Bold", 14)
            c.drawCentredString(width/2, height-3*cm, "CENTRAL TANZANIA FIELD (CTF)")
            c.setFont("Helvetica", 12)
            c.drawCentredString(width/2, height-4*cm, "P.O. BOX 474, DODOMA")
            
            # Receipt title
            c.setFont("Helvetica-Bold", 14)
            c.drawCentredString(width/2, height-5.5*cm, "STAKABADHI YA KUPOKEA FEDHA")
            c.setFont("Helvetica-Bold", 12)
            c.drawCentredString(width/2, height-6*cm, f"STAKABADHI No: {self.receipt_number}")
            
            # Separator line
            c.line(2*cm, height-6.5*cm, width-2*cm, height-6.5*cm)
            
            # Donation details
            y_position = height - 7.5*cm
            line_height = 0.7*cm
            
            details = [
                f"Nimepokea toka kwa: {self.user.fullname}",
                f"Kanisa la: {self.church.church_name}",
                f"Aina ya Mchango: {self.get_donation_type_display()}",
                f"Mwelekeo: {self.get_direction_display() if self.direction else 'CTF'}",
                f"Kiasi: TSh {self.amount:,.2f}",
                f"Kiasi kwa Maneno: {self.amount_in_words}",
                "",
                "--- MGAWANYO WA FEDHA ---",
                f"Zaka: TSh {self.zaka_amount:,.2f}",
                f"Sadaka Pamoja CTF: TSh {self.sadaka_pamoja_ctf:,.2f}",
                f"Sadaka Pamoja Kanisa: TSh {self.sadaka_pamoja_kanisa:,.2f}",
                "",
                f"Jumla Fedha Kanisa: TSh {self.jumla_fedha_kanisa:,.2f}",
                f"Jumla Fedha CTF: TSh {self.jumla_ya_fedha_ctf:,.2f}",
                f"Jumla Fedha Zote: TSh {self.jumla_ya_fedha_zote:,.2f}",
                "",
                f"Maelezo: {self.description or 'Hakuna'}",
            ]
            
            c.setFont("Helvetica", 11)
            for detail in details:
                if detail:
                    c.drawString(3*cm, y_position, detail)
                    y_position -= line_height
            
            # Signature section
            y_position -= line_height
            c.line(2*cm, y_position, width-2*cm, y_position)
            y_position -= line_height
            
            # Signatures
            c.setFont("Helvetica-Oblique", 10)
            c.drawString(3*cm, y_position, f"Mpokeaji: _________________")
            
            y_position -= line_height
            c.drawString(3*cm, y_position, f"Tarehe: {self.donation_date.strftime('%d/%m/%Y')}")
            
            # Footer
            y_position = 2*cm
            c.setFont("Helvetica", 9)
            c.drawCentredString(width/2, y_position, "Asante kwa mchango wako. Mungu akubariki.")
            c.drawCentredString(width/2, y_position-0.5*cm, "Stakabadhi hii imetolewa na mfumo wa MhaziniAPI")
            
            c.save()
            
            # Update receipt_pdf field
            self.receipt_pdf.name = media_path
            # Save without triggering another PDF generation
            UserDonates.objects.filter(id=self.id).update(receipt_pdf=media_path)
            
        except Exception as e:
            print(f"Error generating PDF: {e}")
            import traceback
            traceback.print_exc()