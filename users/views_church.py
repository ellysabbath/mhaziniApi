# users/views_church.py
from rest_framework import generics, status, filters
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from django.db.models import Q, Count
from .models import Church, CustomUser, UserDonates
from .serializers_church import (
    ChurchSerializer,
    ChurchCreateSerializer,
    ChurchUpdateSerializer,
    ChurchDetailSerializer,
    AddRemoveMemberSerializer,
    ChurchMemberListSerializer,
    ChurchSearchSerializer,
    UserDonatesSerializer,
)


class ChurchListView(generics.ListCreateAPIView):
    """View for listing and creating churches"""
    
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return ChurchCreateSerializer
        return ChurchSerializer
    
    def get_queryset(self):
        queryset = Church.objects.all()
        
        # Apply filters if provided
        region = self.request.query_params.get('region', None)
        district = self.request.query_params.get('district', None)
        is_active = self.request.query_params.get('is_active', None)
        search = self.request.query_params.get('search', None)
        
        if region:
            queryset = queryset.filter(region__icontains=region)
        if district:
            queryset = queryset.filter(district__icontains=district)
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active.lower() == 'true')
        if search:
            queryset = queryset.filter(
                Q(church_name__icontains=search) |
                Q(description__icontains=search) |
                Q(village__icontains=search) |
                Q(ward__icontains=search)
            )
        
        return queryset.order_by('church_name')


class ChurchDetailView(generics.RetrieveUpdateDestroyAPIView):
    """View for retrieving, updating, and deleting a church"""
    queryset = Church.objects.all()
    
    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return ChurchUpdateSerializer
        return ChurchDetailSerializer


class ChurchMembersView(generics.ListAPIView):
    """View for listing church members"""
    serializer_class = ChurchMemberListSerializer
    
    def get_queryset(self):
        church_id = self.kwargs.get('pk')
        church = get_object_or_404(Church, id=church_id)
        
        # Get status filter
        status_filter = self.request.query_params.get('status', 'all')
        
        members = church.members.all()
        
        if status_filter == 'active':
            members = members.filter(is_active=True)
        elif status_filter == 'inactive':
            members = members.filter(is_active=False)
        
        return members.order_by('fullname')


class AddChurchMemberView(APIView):
    """View for adding a member to a church"""
    
    def post(self, request, pk):
        church = get_object_or_404(Church, id=pk)
        
        serializer = AddRemoveMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        user_id = serializer.validated_data['user_id']
        user = get_object_or_404(CustomUser, id=user_id)
        
        # Check if user is already a member
        if church.members.filter(id=user.id).exists():
            return Response({
                'error': 'User is already a member of this church'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Add user to church
        church.members.add(user)
        
        return Response({
            'message': 'Member added successfully',
            'church': church.church_name,
            'member': user.fullname,
            'member_id': user.id
        }, status=status.HTTP_200_OK)


class RemoveChurchMemberView(APIView):
    """View for removing a member from a church"""
    
    def post(self, request, pk):
        church = get_object_or_404(Church, id=pk)
        
        serializer = AddRemoveMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        user_id = serializer.validated_data['user_id']
        user = get_object_or_404(CustomUser, id=user_id)
        
        # Check if user is a member
        if not church.members.filter(id=user.id).exists():
            return Response({
                'error': 'User is not a member of this church'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Remove user from church
        church.members.remove(user)
        
        return Response({
            'message': 'Member removed successfully',
            'church': church.church_name,
            'member': user.fullname,
            'member_id': user.id
        }, status=status.HTTP_200_OK)


class UserChurchesView(generics.ListAPIView):
    """View for listing churches a user belongs to"""
    serializer_class = ChurchSerializer
    
    def get_queryset(self):
        # Get user_id from query parameter
        user_id = self.request.query_params.get('user_id')
        if user_id:
            user = get_object_or_404(CustomUser, id=user_id)
            return user.churches.all().order_by('church_name')
        return Church.objects.none()


class SearchChurchesView(generics.ListAPIView):
    """View for searching churches"""
    serializer_class = ChurchSerializer
    
    def get_queryset(self):
        queryset = Church.objects.filter(is_active=True)
        
        serializer = ChurchSearchSerializer(data=self.request.query_params)
        serializer.is_valid(raise_exception=True)
        
        data = serializer.validated_data
        
        if data.get('search'):
            search_term = data['search']
            queryset = queryset.filter(
                Q(church_name__icontains=search_term) |
                Q(description__icontains=search_term) |
                Q(region__icontains=search_term) |
                Q(district__icontains=search_term) |
                Q(ward__icontains=search_term) |
                Q(village__icontains=search_term)
            )
        
        if data.get('region'):
            queryset = queryset.filter(region__icontains=data['region'])
        
        if data.get('district'):
            queryset = queryset.filter(district__icontains=data['district'])
        
        if data.get('is_active') is not None:
            queryset = queryset.filter(is_active=data['is_active'])
        
        return queryset.order_by('church_name')


class ChurchStatisticsView(APIView):
    """View for church statistics"""
    
    def get(self, request, pk=None):
        if pk:
            # Single church statistics
            church = get_object_or_404(Church, id=pk)
            
            stats = {
                'church': church.church_name,
                'total_members': church.total_members,
                'active_members': church.active_members,
                'inactive_members': church.members.filter(is_active=False).count(),
                'verified_members': church.members.filter(is_verified=True).count(),
                'unverified_members': church.members.filter(is_verified=False).count(),
            }
            
            return Response(stats, status=status.HTTP_200_OK)
        else:
            # All churches statistics
            total_churches = Church.objects.count()
            active_churches = Church.objects.filter(is_active=True).count()
            total_members = CustomUser.objects.count()
            
            # Churches with most members
            top_churches = Church.objects.annotate(
                member_count=Count('members')
            ).order_by('-member_count')[:10]
            
            top_churches_data = [
                {
                    'church_name': church.church_name,
                    'member_count': church.member_count,
                    'leader': church.leader.fullname if church.leader else None
                }
                for church in top_churches
            ]
            
            stats = {
                'total_churches': total_churches,
                'active_churches': active_churches,
                'inactive_churches': total_churches - active_churches,
                'total_members': total_members,
                'top_churches': top_churches_data,
            }
            
            return Response(stats, status=status.HTTP_200_OK)


# Donation Views
# users/views_church.py - Add this at the end

from rest_framework import viewsets, mixins
from rest_framework.decorators import action
from django.http import HttpResponse
import io
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
import datetime

# users/views_church.py - Update UserDonatesViewSet
# users/views_church.py - Updated UserDonatesViewSet

from rest_framework import viewsets, mixins, status, filters
from rest_framework.response import Response
from rest_framework.decorators import action
from django.shortcuts import get_object_or_404
from django.db.models import Q, Count, Sum, Avg
from django.http import HttpResponse
import io
import datetime
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from .models import Church, CustomUser, UserDonates
from .serializers_church import UserDonatesSerializer

# users/views_church.py

from rest_framework import viewsets, status, filters
from rest_framework.response import Response
from rest_framework.decorators import action
from django.shortcuts import get_object_or_404
from django.db.models import Q, Count, Sum
from django.http import HttpResponse
import io
from decimal import Decimal
import datetime
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from .models import UserDonates
from .serializers_church import UserDonatesSerializer


class UserDonatesViewSet(viewsets.ModelViewSet):
    """ViewSet for UserDonates model"""
    queryset = UserDonates.objects.all()
    serializer_class = UserDonatesSerializer
    
    def get_queryset(self):
        queryset = UserDonates.objects.select_related('user', 'church').all()
        
        # Filter by user_id
        user_id = self.request.query_params.get('user_id')
        if user_id:
            queryset = queryset.filter(user_id=user_id)
        
        # Filter by church_id
        church_id = self.request.query_params.get('church_id')
        if church_id:
            queryset = queryset.filter(church_id=church_id)
        
        # Filter by date range
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        if start_date and end_date:
            queryset = queryset.filter(donation_date__range=[start_date, end_date])
        elif start_date:
            queryset = queryset.filter(donation_date__gte=start_date)
        elif end_date:
            queryset = queryset.filter(donation_date__lte=end_date)
        
        # Filter by donation type
        donation_type = self.request.query_params.get('donation_type')
        if donation_type:
            queryset = queryset.filter(donation_type=donation_type)
        
        # Filter by direction
        direction = self.request.query_params.get('direction')
        if direction:
            queryset = queryset.filter(direction=direction)
        
        # Filter by receipt number
        receipt_number = self.request.query_params.get('receipt_number')
        if receipt_number:
            queryset = queryset.filter(receipt_number__icontains=receipt_number)
        
        # Order by donation date (most recent first)
        return queryset.order_by('-donation_date', '-created_at')
    
    def perform_destroy(self, instance):
        """Override destroy to delete PDF file"""
        # Delete PDF file if it exists
        if instance.receipt_pdf:
            import os
            if os.path.exists(instance.receipt_pdf.path):
                os.remove(instance.receipt_pdf.path)
        
        # Delete the instance
        super().perform_destroy(instance)
    
    @action(detail=True, methods=['get'])
    def download_receipt(self, request, pk=None):
        """Download individual receipt PDF"""
        donation = self.get_object()
        
        try:
            if donation.receipt_pdf:
                from django.http import FileResponse
                import os
                
                file_path = donation.receipt_pdf.path
                
                if os.path.exists(file_path):
                    response = FileResponse(
                        open(file_path, 'rb'),
                        content_type='application/pdf'
                    )
                    response['Content-Disposition'] = f'attachment; filename="receipt_{donation.receipt_number}.pdf"'
                    return response
            
            # If receipt doesn't exist, generate it
            donation.generate_receipt_pdf()
            
            if donation.receipt_pdf and os.path.exists(donation.receipt_pdf.path):
                response = FileResponse(
                    open(donation.receipt_pdf.path, 'rb'),
                    content_type='application/pdf'
                )
                response['Content-Disposition'] = f'attachment; filename="receipt_{donation.receipt_number}.pdf"'
                return response
            
            return Response(
                {'error': 'Receipt PDF could not be generated'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
            
        except Exception as e:
            return Response(
                {'error': f'Error downloading receipt: {str(e)}'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=True, methods=['get'])
    def view_receipt(self, request, pk=None):
        """View receipt PDF in browser"""
        donation = self.get_object()
        
        try:
            if donation.receipt_pdf:
                from django.http import FileResponse
                import os
                
                file_path = donation.receipt_pdf.path
                
                if os.path.exists(file_path):
                    response = FileResponse(
                        open(file_path, 'rb'),
                        content_type='application/pdf'
                    )
                    response['Content-Disposition'] = f'inline; filename="receipt_{donation.receipt_number}.pdf"'
                    return response
            
            # Generate receipt if doesn't exist
            donation.generate_receipt_pdf()
            
            if donation.receipt_pdf and os.path.exists(donation.receipt_pdf.path):
                response = FileResponse(
                    open(donation.receipt_pdf.path, 'rb'),
                    content_type='application/pdf'
                )
                response['Content-Disposition'] = f'inline; filename="receipt_{donation.receipt_number}.pdf"'
                return response
            
            return Response(
                {'error': 'Receipt PDF not found'}, 
                status=status.HTTP_404_NOT_FOUND
            )
            
        except Exception as e:
            return Response(
                {'error': f'Error viewing receipt: {str(e)}'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=False, methods=['get'])
    def generate_report(self, request):
        """Generate and download PDF report"""
        try:
            # Get filter parameters
            start_date = request.query_params.get('start_date')
            end_date = request.query_params.get('end_date')
            church_id = request.query_params.get('church_id')
            user_id = request.query_params.get('user_id')
            donation_type = request.query_params.get('donation_type')
            direction = request.query_params.get('direction')
            
            # Build query
            query = Q()
            
            if start_date and end_date:
                query &= Q(donation_date__range=[start_date, end_date])
            elif start_date:
                query &= Q(donation_date__gte=start_date)
            elif end_date:
                query &= Q(donation_date__lte=end_date)
            
            if church_id:
                query &= Q(church_id=church_id)
            
            if user_id:
                query &= Q(user_id=user_id)
            
            if donation_type:
                query &= Q(donation_type=donation_type)
            
            if direction:
                query &= Q(direction=direction)
            
            # Get donations with related data
            donations = UserDonates.objects.filter(query).select_related(
                'user', 'church'
            ).order_by('donation_date')
            
            if not donations.exists():
                return Response(
                    {'error': 'Hakuna michango iliyopatikana kwa kipindi hiki'}, 
                    status=status.HTTP_404_NOT_FOUND
                )
            
            # Calculate totals using Sum
            totals = donations.aggregate(
                total_amount=Sum('amount'),
                total_zaka=Sum('zaka_amount'),
                total_ctf=Sum('sadaka_pamoja_ctf'),
                total_church=Sum('sadaka_pamoja_kanisa'),
                count=Count('id')
            )
            
            # Calculate CTF total (zaka + sadaka_ctf)
            total_zaka = totals['total_zaka'] or 0
            total_ctf = totals['total_ctf'] or 0
            totals['total_ctf_all'] = total_zaka + total_ctf
            
            # Create PDF report
            buffer = io.BytesIO()
            
            # Use landscape orientation
            doc = SimpleDocTemplate(buffer, pagesize=landscape(A4))
            elements = []
            
            styles = getSampleStyleSheet()
            
            # Title
            title_style = styles['Title']
            title_style.alignment = 1
            title = Paragraph("RIPOTI YA MICHANGO - SEVENTH-DAY ADVENTIST CHURCH", title_style)
            elements.append(title)
            
            # Subtitle
            subtitle_style = styles['Heading2']
            subtitle_style.alignment = 1
            subtitle = Paragraph("CENTRAL TANZANIA FIELD (CTF)", subtitle_style)
            elements.append(subtitle)
            
            elements.append(Paragraph("<br/>", styles['Normal']))
            
            # Report details
            date_range = f"{start_date or 'Zote'} - {end_date or 'Zote'}"
            details_text = f"""
            <para align=center>
            <font size=10>P.O. BOX 474, DODOMA</font><br/><br/>
            <font size=11><b>Kipindi: {date_range}</b></font><br/>
            <font size=10>Tarehe ya Uundaji: {datetime.datetime.now().strftime('%d/%m/%Y %H:%M')}</font>
            </para>
            """
            elements.append(Paragraph(details_text, styles['Normal']))
            
            elements.append(Paragraph("<br/><br/>", styles['Normal']))
            
            # Summary table
            summary_data = [
                ['KIAMSHO CHA RIPOTI', 'KIASI (TSh)'],
                ['JUMLA YA MICHANGO', f"{totals['total_amount'] or 0:,.2f}"],
                ['IDADI YA MICHANGO', f"{totals['count'] or 0}"],
                ['JUMLA ZAKA', f"{total_zaka:,.2f}"],
                ['JUMLA SADAKA CTF', f"{total_ctf:,.2f}"],
                ['JUMLA SADAKA KANISA', f"{totals['total_church'] or 0:,.2f}"],
                ['JUMLA CTF (Zaka + Sadaka)', f"{totals['total_ctf_all']:,.2f}"],
            ]
            
            summary_table = Table(summary_data, colWidths=[10*cm, 6*cm])
            summary_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (1, 0), colors.HexColor('#2E86C1')),
                ('TEXTCOLOR', (0, 0), (1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 11),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
                ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#F2F3F4')),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ]))
            
            elements.append(summary_table)
            elements.append(Paragraph("<br/><br/>", styles['Normal']))
            
            # Detailed donations table - SHOW ALL DATA
            table_header = [
                'STAKABADHI', 
                'MTOAJI', 
                'KANISA', 
                'KIASI', 
                'AINA', 
                'MWELEKEO', 
                'ZAKA', 
                'SADAKA CTF', 
                'SADAKA KANISA', 
                'TAREHE'
            ]
            table_data = [table_header]
            
            for donation in donations:
                table_data.append([
                    donation.receipt_number,
                    donation.user.fullname,  # FULL NAME
                    donation.church.church_name,  # FULL CHURCH NAME
                    f"{donation.amount:,.2f}",
                    donation.get_donation_type_display(),  # FULL DISPLAY NAME
                    donation.get_direction_display() if donation.direction else 'CTF',  # FULL DISPLAY
                    f"{donation.zaka_amount:,.2f}",
                    f"{donation.sadaka_pamoja_ctf:,.2f}",
                    f"{donation.sadaka_pamoja_kanisa:,.2f}",
                    donation.donation_date.strftime('%d/%m/%Y')
                ])
            
            # Create table with optimized column widths
            col_widths = [
                3*cm,   # Receipt number
                4*cm,   # User name
                4*cm,   # Church name
                2.5*cm, # Amount
                2*cm,   # Type
                2.5*cm, # Direction
                2.5*cm, # Zaka
                2.5*cm, # Sadaka CTF
                2.5*cm, # Sadaka Kanisa
                2*cm    # Date
            ]
            
            # Create the table
            detailed_table = Table(table_data, colWidths=col_widths, repeatRows=1)
            detailed_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2E86C1')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 8),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
                ('TOPPADDING', (0, 0), (-1, 0), 8),
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#D5D8DC')),
                ('FONTSIZE', (0, 1), (-1, -1), 7),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor('#F2F3F4'), colors.white]),
                ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('WORDWRAP', (1, 1), (2, -1), True),  # Wrap user and church names
            ]))
            
            elements.append(detailed_table)
            
            # Footer
            elements.append(Paragraph("<br/><br/>", styles['Normal']))
            footer = Paragraph(
                "<para align=center><font size=9>"
                "Ripoti hii imetengenezwa kiotomatiki na mfumo wa MhaziniAPI<br/>"
                "© Seventh-day Adventist Church - Central Tanzania Field"
                "</font></para>",
                styles['Normal']
            )
            elements.append(footer)
            
            # Build PDF
            doc.build(elements)
            
            # Prepare response
            buffer.seek(0)
            
            # Create filename with date range
            date_str = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"ripoti_michango_{date_str}.pdf"
            
            response = HttpResponse(buffer, content_type='application/pdf')
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            
            return response
            
        except Exception as e:
            print(f"Error generating report: {e}")
            import traceback
            traceback.print_exc()
            return Response(
                {'error': f'Hitilafu katika kutengeneza ripoti: {str(e)}'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=False, methods=['get'])
    def summary(self, request):
        """Get summary statistics for donations using only Sum"""
        queryset = self.get_queryset()
        
        # Calculate statistics using only Sum
        stats = queryset.aggregate(
            total_donations=Count('id'),
            total_amount=Sum('amount'),
            total_zaka=Sum('zaka_amount'),
            total_ctf_donations=Sum('sadaka_pamoja_ctf'),
            total_church_donations=Sum('sadaka_pamoja_kanisa')
        )
        
        # Add additional calculated statistics using Sum results
        total_zaka = stats['total_zaka'] or 0
        total_ctf_donations = stats['total_ctf_donations'] or 0
        total_church_donations = stats['total_church_donations'] or 0
        
        stats['total_ctf'] = total_zaka + total_ctf_donations
        stats['total_church'] = total_church_donations
        stats['total_all'] = stats['total_ctf'] + stats['total_church']
        
        # Get donation type distribution using Sum
        type_distribution = list(queryset.values('donation_type').annotate(
            count=Count('id'),
            total=Sum('amount')
        ).order_by('-total'))
        
        # Calculate percentages
        total_amount = stats['total_amount'] or 1
        for item in type_distribution:
            item['percentage'] = round((item['total'] or Decimal('0')) * Decimal('100') / total_amount, 2)
        
        # Get direction distribution using Sum
        direction_distribution = list(queryset.values('direction').annotate(
            count=Count('id'),
            total=Sum('amount')
        ).order_by('-total'))
        
        # Calculate percentages
        for item in direction_distribution:
            item['percentage'] = round(float((item['total'] or Decimal('0')) * Decimal('100') / total_amount), 2)
        
        # Get top donors using Sum
        top_donors = list(queryset.values(
            'user__id', 'user__fullname', 'user__mobile_number'
        ).annotate(
            total_donated=Sum('amount'),
            donation_count=Count('id')
        ).order_by('-total_donated')[:10])
        
        # Get top churches using Sum
        top_churches = list(queryset.values(
            'church__id', 'church__church_name'
        ).annotate(
            total_received=Sum('amount'),
            donation_count=Count('id')
        ).order_by('-total_received')[:10])
        
        # Get monthly trend using Sum
        from django.db.models.functions import TruncMonth
        monthly_trend = list(queryset.annotate(
            month=TruncMonth('donation_date')
        ).values('month').annotate(
            total=Sum('amount'),
            count=Count('id')
        ).order_by('month'))
        
        # Format monthly trend data
        for item in monthly_trend:
            if item['month']:
                item['month'] = item['month'].strftime('%Y-%m')
        
        return Response({
            'summary': stats,
            'type_distribution': type_distribution,
            'direction_distribution': direction_distribution,
            'top_donors': top_donors,
            'top_churches': top_churches,
            'monthly_trend': monthly_trend,
        })
    
    @action(detail=True, methods=['post'])
    def regenerate_receipt(self, request, pk=None):
        """Regenerate receipt PDF"""
        donation = self.get_object()
        
        try:
            # Delete old PDF if exists
            if donation.receipt_pdf:
                import os
                if os.path.exists(donation.receipt_pdf.path):
                    os.remove(donation.receipt_pdf.path)
            
            # Regenerate PDF
            donation.generate_receipt_pdf()
            
            # Refresh from database
            donation.refresh_from_db()
            
            serializer = self.get_serializer(donation)
            return Response({
                'message': 'Receipt regenerated successfully',
                'receipt_url': serializer.data['receipt_url'],
                'receipt_number': donation.receipt_number
            })
            
        except Exception as e:
            return Response(
                {'error': f'Failed to regenerate receipt: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=False, methods=['get'])
    def export_csv(self, request):
        """Export donations data as CSV"""
        import csv
        from django.http import HttpResponse
        
        queryset = self.get_queryset()
        
        # Create the HttpResponse object with CSV header
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="donations_{datetime.datetime.now().strftime("%Y%m%d")}.csv"'
        
        # Create CSV writer
        writer = csv.writer(response)
        
        # Write header
        writer.writerow([
            'Receipt Number', 'Donation Date', 'User Name', 'User Mobile',
            'Church Name', 'Amount', 'Donation Type', 'Direction',
            'Zaka Amount', 'Sadaka CTF', 'Sadaka Kanisa',
            'Total Church', 'Total CTF', 'Description'
        ])
        
        # Write data rows
        for donation in queryset:
            writer.writerow([
                donation.receipt_number,
                donation.donation_date.strftime('%Y-%m-%d'),
                donation.user.fullname,
                donation.user.mobile_number,
                donation.church.church_name,
                donation.amount,
                donation.get_donation_type_display(),
                donation.get_direction_display() if donation.direction else 'CTF',
                donation.zaka_amount,
                donation.sadaka_pamoja_ctf,
                donation.sadaka_pamoja_kanisa,
                donation.jumla_fedha_kanisa,
                donation.jumla_ya_fedha_ctf,
                donation.description or ''
            ])
        
        return response

class UserDonationsDetailView(generics.RetrieveUpdateDestroyAPIView):
    """View for donation details"""
    queryset = UserDonates.objects.all()
    serializer_class = UserDonatesSerializer


class DonationStatisticsView(APIView):
    """View for donation statistics"""
    
    def get(self, request):
        from django.db.models import Sum
        from decimal import Decimal
        
        total_donations = UserDonates.objects.aggregate(
            total=Sum('amount')
        )['total'] or Decimal('0')
        
        total_donors = CustomUser.objects.filter(
            donations__isnull=False
        ).distinct().count()
        
        church_donations = UserDonates.objects.filter(
            direction__in=['KANISA_MAHALIA', 'MTAA']
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
        
        ctf_donations = UserDonates.objects.filter(
            direction='CTF'
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
        
        from django.utils import timezone
        today = timezone.now().date()
        today_donations = UserDonates.objects.filter(
            donation_date=today
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
        
        month_start = today.replace(day=1)
        monthly_donations = UserDonates.objects.filter(
            donation_date__gte=month_start
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
        
        stats = {
            'total_donations': total_donations,
            'total_donors': total_donors,
            'church_donations': church_donations,
            'ctf_donations': ctf_donations,
            'today_donations': today_donations,
            'monthly_donations': monthly_donations,
        }
        
        return Response(stats)