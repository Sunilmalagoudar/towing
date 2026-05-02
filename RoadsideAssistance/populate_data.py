import os
import django
import sys

# Set up Django environment
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'RoadsideAssistance.settings')
django.setup()

from django.contrib.auth.models import User
from core.models import Driver, Booking

def create_sample_data():
    print("Creating sample data...")

    # Create Superuser
    if not User.objects.filter(username='admin').exists():
        User.objects.create_superuser('admin', 'admin@example.com', 'admin123')
        print("Created admin: admin / admin123")

    # Create Drivers
    drivers_data = [
        ('driver1', 'password123', 'John', 'Smith', '+1987654321', 'XYZ-1234'),
        ('driver2', 'password123', 'Sarah', 'Wilson', '+1122334455', 'ABC-5678'),
    ]

    for username, password, first, last, mobile, vehicle in drivers_data:
        if not User.objects.filter(username=username).exists():
            user = User.objects.create_user(username=username, password=password, first_name=first, last_name=last)
            Driver.objects.create(user=user, mobile=mobile, vehicle_number=vehicle)
            print(f"Created driver: {username}")
        else:
            print(f"Driver {username} already exists")

    # Create Bookings
    bookings_data = [
        ('Alice Johnson', '+1555111222', 'Toyota Camry (Blue)', 'Main St, Downtown', 'Flat Tire'),
        ('Bob Miller', '+1555333444', 'Honda Civic (Silver)', 'Oak Rd, Suburb', 'Engine Overheating'),
    ]

    for name, mobile, vehicle, loc, prob in bookings_data:
        Booking.objects.create(
            customer_name=name,
            mobile=mobile,
            vehicle_details=vehicle,
            location=loc,
            problem_description=prob,
            status='PENDING'
        )
        print(f"Created booking for: {name}")

    print("Sample data creation complete!")

if __name__ == '__main__':
    create_sample_data()
