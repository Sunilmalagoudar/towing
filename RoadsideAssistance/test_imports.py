import sys
import django

print("Python:", sys.version)
print("Django:", django.get_version())

try:
    import googlemaps
    print("googlemaps: OK")
except ImportError as e:
    print("googlemaps: NOT FOUND -", str(e))

print("\nTesting core.services import...")
try:
    import os
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'RoadsideAssistance.settings')
    django.setup()
    from core.services import get_route_hubli_to_belagavi
    print("core.services: OK")
    
    # Test demo route
    route = get_route_hubli_to_belagavi()
    if route:
        print("Demo route: OK")
        print(f"Number of legs: {len(route['legs'])}")
        
except Exception as e:
    print("Error:", str(e))
    import traceback
    traceback.print_exc()