import os
import django
import random

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'RoadsideAssistance.settings')
django.setup()

from core.models import Booking, Driver
from django.contrib.auth.models import User

def simulate_flow():
    # 1. Ensure we have at least one driver
    driver = Driver.objects.filter(is_active=True).first()
    if not driver:
        # Create a dummy driver if none exists
        user, created = User.objects.get_or_create(username='test_driver', defaults={
            'first_name': 'Sunil',
            'last_name': 'Malagoudar',
            'email': 'driver@example.com'
        })
        if created:
            user.set_password('password123')
            user.save()
        
        driver, _ = Driver.objects.get_or_create(user=user, defaults={
            'mobile': '9876543211',
            'vehicle_number': 'MH-12-AB-1234',
            'is_active': True
        })
        print(f"Created driver: {driver.user.get_full_name()}")
    else:
        print(f"Using existing driver: {driver.user.get_full_name()}")

    # 2. Find a pending booking or create one
    booking = Booking.objects.filter(status='PENDING').order_by('-created_at').first()
    if not booking:
        distance = round(random.uniform(5.0, 30.0), 1)
        total_price = distance * 70
        booking = Booking.objects.create(
            customer_name='John Doe',
            customer_email='john@example.com',
            mobile='9000000000',
            vehicle_details='Toyota Corolla, White, ABC-123',
            location='Main Street, City Center',
            problem_description='Engine overheating',
            distance=distance,
            total_price=total_price
        )
        print(f"Created new pending booking: {booking.booking_id}")
    else:
        print(f"Using pending booking: {booking.booking_id}")

    # 3. Assign Driver
    booking.assigned_driver = driver
    booking.status = 'ASSIGNED'
    booking.save()
    print(f"Assigned driver {driver.user.get_full_name()} to booking {booking.booking_id}")

    # 4. Progress to COMPLETED
    # We'll skip intermediate steps for the "complete the task" request
    booking.status = 'COMPLETED'
    booking.save()
    print(f"Booking {booking.booking_id} marked as COMPLETED")
    print(f"Final Details: Distance: {booking.distance}km, Total Price: ₹{booking.total_price}")

if __name__ == "__main__":
    simulate_flow()
