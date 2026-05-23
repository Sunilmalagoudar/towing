from django.contrib import admin
from .models import Driver, ServiceMan, Booking, NotificationLog

@admin.register(Driver)
class DriverAdmin(admin.ModelAdmin):
    list_display = ('name', 'mobile', 'vehicle_number', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'user__first_name', 'user__last_name', 'mobile', 'vehicle_number')

@admin.register(ServiceMan)
class ServiceManAdmin(admin.ModelAdmin):
    list_display = ('name', 'mobile', 'specialization', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'user__first_name', 'user__last_name', 'mobile', 'specialization')

@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ('booking_id', 'customer_name', 'mobile', 'status', 'assigned_driver', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('booking_id', 'customer_name', 'mobile', 'location')
    readonly_fields = ('booking_id', 'created_at', 'updated_at')
    
    actions = ['approve_booking', 'reject_booking']

    def approve_booking(self, request, queryset):
        queryset.update(status='APPROVED')
    approve_booking.short_description = "Mark selected bookings as Approved"

    def reject_booking(self, request, queryset):
        queryset.update(status='REJECTED')
    reject_booking.short_description = "Mark selected bookings as Rejected"

@admin.register(NotificationLog)
class NotificationLogAdmin(admin.ModelAdmin):
    list_display = ('booking', 'notification_type', 'recipient', 'sent_at', 'status')
    list_filter = ('notification_type', 'status', 'sent_at')
    readonly_fields = ('sent_at',)
