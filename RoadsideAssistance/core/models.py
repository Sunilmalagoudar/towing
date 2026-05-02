from django.db import models
from django.contrib.auth.models import User
import uuid

class Driver(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='driver_profile')
    mobile = models.CharField(max_length=15)
    vehicle_number = models.CharField(max_length=20)
    is_active = models.BooleanField(default=True)
    current_lat = models.FloatField(default=15.3647)  # Default to Hubli
    current_lng = models.FloatField(default=75.1240)

    def __str__(self):
        return f"{self.user.get_full_name()} ({self.vehicle_number})"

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

    booking_id = models.CharField(max_length=12, unique=True, editable=False)
    customer_name = models.CharField(max_length=100)
    customer_email = models.EmailField(max_length=100, default='customer@example.com')
    mobile = models.CharField(max_length=15)
    vehicle_details = models.TextField()
    location = models.CharField(max_length=255)
    problem_description = models.TextField()
    distance = models.FloatField(default=0.0)
    nearest_station = models.CharField(max_length=100, blank=True, default='')   # Closest service hub
    station_distance = models.FloatField(null=True, blank=True)                  # km from hub to customer
    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.0)
    payment_status = models.CharField(max_length=20, default='PENDING')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    assigned_driver = models.ForeignKey(Driver, on_delete=models.SET_NULL, null=True, blank=True, related_name='bookings')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Rating and Feedback
    rating = models.IntegerField(null=True, blank=True, choices=[(i, str(i)) for i in range(1, 6)])
    feedback = models.TextField(null=True, blank=True)

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        old_status = None
        if not is_new:
            old_status = Booking.objects.get(pk=self.pk).status

        if not self.booking_id:
            # Simple unique ID generation: RSA-XXXX-XXXX
            self.booking_id = f"RSA-{uuid.uuid4().hex[:8].upper()}"
        
        super().save(*args, **kwargs)

        # Trigger notifications on status change or creation
        from .services import send_booking_notification, notify_status_change
        if is_new:
            send_booking_notification(self, 'WHATSAPP')
            send_booking_notification(self, 'EMAIL')
        elif self.status != old_status:
            notify_status_change(self)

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
