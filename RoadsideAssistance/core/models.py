from django.db import models
from django.contrib.auth.models import User
import uuid

class Driver(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='driver_profile')
    name = models.CharField(max_length=100, null=True, blank=True)
    mobile = models.CharField(max_length=15)
    vehicle_number = models.CharField(max_length=20)
    is_active = models.BooleanField(default=True)
    current_lat = models.FloatField(default=15.3647)  # Default to Hubli
    current_lng = models.FloatField(default=75.1240)

    def save(self, *args, **kwargs):
        if self.user:
            self.name = self.user.get_full_name() or self.user.username
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.vehicle_number})"

class ServiceMan(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='serviceman_profile')
    name = models.CharField(max_length=100, null=True, blank=True)
    mobile = models.CharField(max_length=15)
    specialization = models.CharField(max_length=100, default='General Repair')
    is_active = models.BooleanField(default=True)
    current_lat = models.FloatField(default=15.3647)  # Default to Hubli
    current_lng = models.FloatField(default=75.1240)

    def save(self, *args, **kwargs):
        if self.user:
            self.name = self.user.get_full_name() or self.user.username
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.specialization})"

class Booking(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('ASSIGNED', 'Assigned'),
        ('ACCEPTED', 'Accepted'),
        ('ON_THE_WAY', 'On the way'),
        ('COMPLETED', 'Completed'),
    ]

    SERVICE_TYPE_CHOICES = [
        ('TOWING', 'Towing (Transport to Service Hub)'),
        ('REPAIR', 'Repair (Service Man on-site)'),
    ]

    booking_id = models.CharField(max_length=12, unique=True, editable=False)
    service_type = models.CharField(max_length=10, choices=SERVICE_TYPE_CHOICES, default='TOWING')
    customer_name = models.CharField(max_length=100)
    customer_email = models.EmailField(max_length=100, default='customer@example.com')
    mobile = models.CharField(max_length=15)
    vehicle_brand = models.CharField(max_length=50, null=True, blank=True)
    vehicle_model = models.CharField(max_length=50, null=True, blank=True)
    vehicle_details = models.TextField(null=True, blank=True)  # Kept for backward compatibility
    breakdown_image = models.ImageField(upload_to='breakdowns/', null=True, blank=True)
    is_genuine_breakdown = models.BooleanField(null=True, blank=True)
    location = models.CharField(max_length=255)
    destination = models.CharField(max_length=255, null=True, blank=True)
    problem_description = models.TextField()
    distance = models.FloatField(default=0.0)
    nearest_station = models.CharField(max_length=100, blank=True, default='')   # Closest service hub
    station_distance = models.FloatField(null=True, blank=True)                  # km from hub to customer
    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.0)
    payment_status = models.CharField(max_length=20, default='PENDING')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    assigned_driver = models.ForeignKey(Driver, on_delete=models.SET_NULL, null=True, blank=True, related_name='bookings')
    assigned_service_man = models.ForeignKey(ServiceMan, on_delete=models.SET_NULL, null=True, blank=True, related_name='bookings')
    assigned_staff_name = models.CharField(max_length=100, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # Customer GPS coordinates (auto-detected via browser Geolocation)
    customer_lat = models.FloatField(null=True, blank=True)
    customer_lng = models.FloatField(null=True, blank=True)
    
    # Rating and Feedback
    rating = models.IntegerField(null=True, blank=True, choices=[(i, str(i)) for i in range(1, 6)])
    feedback = models.TextField(null=True, blank=True)

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        old_status = None
        if not is_new:
            try:
                old_status = Booking.objects.get(pk=self.pk).status
            except Booking.DoesNotExist:
                pass

        if not self.booking_id:
            self.booking_id = f"RSA-{uuid.uuid4().hex[:8].upper()}"

        # Update staff name automatically
        if self.assigned_driver:
            self.assigned_staff_name = self.assigned_driver.user.get_full_name()
        elif self.assigned_service_man:
            self.assigned_staff_name = self.assigned_service_man.user.get_full_name()

        super().save(*args, **kwargs)

        # ── Send notifications AFTER the transaction commits ──────────────────
        # Using on_commit() ensures the DB lock is released BEFORE the slow
        # SMTP/WhatsApp call happens — this fixes "database is locked" errors.
        from django.db import transaction as db_transaction
        from .services import send_booking_notification, notify_status_change

        if is_new:
            def send_new_notifications():
                try:
                    send_booking_notification(self, 'EMAIL')
                except Exception as e:
                    print(f"DEBUG: Email notification error: {e}")
            db_transaction.on_commit(send_new_notifications)
        elif old_status and self.status != old_status:
            def send_status_notifications():
                try:
                    notify_status_change(self)
                except Exception as e:
                    print(f"DEBUG: Status notification error: {e}")
            db_transaction.on_commit(send_status_notifications)

    def __str__(self):
        return f"Booking {self.booking_id} - {self.customer_name}"

class NotificationLog(models.Model):
    NOTIFICATION_TYPE = [
        ('EMAIL', 'Email'),
        ('WHATSAPP', 'WhatsApp'),
    ]
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='notifications')
    notification_type = models.CharField(max_length=10, choices=NOTIFICATION_TYPE)
    sent_at = models.DateTimeField(auto_now_add=True)
    recipient = models.CharField(max_length=100)
    message = models.TextField()
    status = models.CharField(max_length=20, default='SENT')

    def __str__(self):
        return f"{self.notification_type} to {self.recipient} for {self.booking.booking_id}"

class ContactMessage(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField(max_length=100)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Message from {self.name}"

