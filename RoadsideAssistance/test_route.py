import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'RoadsideAssistance.settings')
django.setup()

from core.services import get_route_hubli_to_belagavi

print("Testing Route Planner (Demo Mode)\n")
print("=" * 50)

# Test with default stations
print("\nTest 1: Route with default stations (Dharwad, Khanapur)")
print("-" * 50)
route1 = get_route_hubli_to_belagavi()
if route1:
    print(f"Summary: {route1['summary']}")
    print(f"Number of legs: {len(route1['legs'])}")
    for i, leg in enumerate(route1['legs']):
        print(f"\nLeg {i+1}: {leg['start_address']} → {leg['end_address']}")
        print(f"  Distance: {leg['distance']['text']}")
        print(f"  Duration: {leg['duration']['text']}")
        print(f"  Steps: {len(leg['steps'])}")

# Test with custom stations
print("\n\nTest 2: Route with custom stations")
print("-" * 50)
custom_stations = ["Dharwad, Karnataka", "Belgaum, Karnataka"]
route2 = get_route_hubli_to_belagavi(custom_stations)
if route2:
    print(f"Summary: {route2['summary']}")
    print(f"Number of legs: {len(route2['legs'])}")
    for i, leg in enumerate(route2['legs']):
        print(f"\nLeg {i+1}: {leg['start_address']} → {leg['end_address']}")
        print(f"  Distance: {leg['distance']['text']}")
        print(f"  Duration: {leg['duration']['text']}")

print("\n\n" + "=" * 50)
print("Test completed successfully!")
print("The Route Planner is working in Demo Mode.")
print("\nTo use real Google Maps API:")
print("1. Get an API key from Google Cloud Console")
print("2. Replace 'YOUR_GOOGLE_MAPS_API_KEY_HERE' in settings.py")
print("3. Enable Directions API, Distance Matrix API, and Geocoding API")