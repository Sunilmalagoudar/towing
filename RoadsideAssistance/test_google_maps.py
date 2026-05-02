import os
import django
import googlemaps
from datetime import datetime

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'RoadsideAssistance.settings')
django.setup()

from django.conf import settings

print("=== Google Maps API Test ===")
print()

api_key = getattr(settings, 'GOOGLE_MAPS_API_KEY', None)
print(f"API Key configured: {'Yes' if api_key and api_key != 'YOUR_GOOGLE_MAPS_API_KEY_HERE' else 'No'}")
if api_key:
    print(f"API Key: {api_key[:10]}...")
print()

if not api_key or api_key == 'YOUR_GOOGLE_MAPS_API_KEY_HERE':
    print("ERROR: Please set a valid GOOGLE_MAPS_API_KEY in settings.py")
    exit(1)

gmaps = googlemaps.Client(key=api_key)

print("Testing Distance Matrix API...")
origin = "Hubli, Karnataka, India"
destination = "Belagavi, Karnataka, India"

try:
    result = gmaps.distance_matrix(
        origins=[origin],
        destinations=[destination],
        mode='driving',
        departure_time=datetime.now()
    )
    
    print(f"Status: {result['status']}")
    if result['status'] == 'OK':
        element = result['rows'][0]['elements'][0]
        if element['status'] == 'OK':
            print(f"Distance: {element['distance']['text']}")
            print(f"Duration: {element['duration']['text']}")
        else:
            print(f"Element status: {element['status']}")
except Exception as e:
    print(f"Error: {str(e)}")

print()
print("Testing Directions API...")
try:
    route = gmaps.directions(
        origin=origin,
        destination=destination,
        mode='driving',
        departure_time=datetime.now()
    )
    
    if route and len(route) > 0:
        print("Success! Route found.")
        print(f"Summary: {route[0].get('summary', 'No summary')}")
        leg = route[0]['legs'][0]
        print(f"Total distance: {leg['distance']['text']}")
        print(f"Total duration: {leg['duration']['text']}")
        print(f"Number of steps: {len(leg['steps'])}")
    else:
        print("No route found.")
except Exception as e:
    print(f"Error: {str(e)}")
    import traceback
    traceback.print_exc()

print()
print("=== Test Complete ===")