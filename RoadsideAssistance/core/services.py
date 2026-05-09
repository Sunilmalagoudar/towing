from .models import NotificationLog, Booking
from django.conf import settings
from django.core.mail import send_mail
from datetime import datetime

# Initialize Google Maps client (optional - fall back to demo mode)
gmaps = None
try:
    import googlemaps
    if hasattr(settings, 'GOOGLE_MAPS_API_KEY') and settings.GOOGLE_MAPS_API_KEY != 'YOUR_GOOGLE_MAPS_API_KEY_HERE':
        gmaps = googlemaps.Client(key=settings.GOOGLE_MAPS_API_KEY)
except ImportError:
    print("--- googlemaps library not installed. Running in demo mode. ---")
    gmaps = None

def geocode_osm(address):
    import requests
    # Check if address is already lat,lng
    if isinstance(address, str) and ',' in address:
        parts = address.split(',')
        if len(parts) == 2:
            try:
                return float(parts[0].strip()), float(parts[1].strip())
            except ValueError:
                pass
                
    url = "https://nominatim.openstreetmap.org/search"
    headers = {"User-Agent": "RoadsideAssistanceApp/1.0"}
    # Remove extremely specific parts like "NH48" or specific street names if it fails,
    # but initially try the whole address
    params = {"q": address, "format": "json", "limit": 1}
    try:
        response = requests.get(url, headers=headers, params=params, timeout=5)
        data = response.json()
        if data:
            return float(data[0]['lat']), float(data[0]['lon'])
        # Retry with just the city/town if full address fails
        parts = [p.strip() for p in address.split(',')]
        if len(parts) > 1:
            params['q'] = ", ".join(parts[-2:]) # Try last two parts (e.g. city, state)
            response = requests.get(url, headers=headers, params=params, timeout=5)
            data = response.json()
            if data:
                return float(data[0]['lat']), float(data[0]['lon'])
            
            # Try just the very last part (usually city or state)
            params['q'] = parts[-1]
            response = requests.get(url, headers=headers, params=params, timeout=5)
            data = response.json()
            if data:
                return float(data[0]['lat']), float(data[0]['lon'])
    except Exception as e:
        print(f"OSM Geocode Error: {e}")
    return None, None

def get_distance_and_duration(origin, destination):
    """
    Get distance (in km) and duration (in minutes) between two locations using Google Maps Distance Matrix API.
    """
    if not gmaps:
        return (None, None)
    
    try:
        if gmaps:
            result = gmaps.distance_matrix(
                origins=[origin],
                destinations=[destination],
                mode='driving',
                departure_time=datetime.now()
            )
            
            if result['status'] == 'OK':
                element = result['rows'][0]['elements'][0]
                if element['status'] == 'OK':
                    distance_km = element['distance']['value'] / 1000  # Convert meters to km
                    duration_min = element['duration']['value'] / 60  # Convert seconds to minutes
                    return (round(distance_km, 1), round(duration_min, 0))
    except Exception as e:
        print(f"--- Google Maps API Error: {str(e)} ---")
    
    # --- FALLBACK: OSRM (Open Source Routing Machine) ---
    import requests
    print("--- Using OSRM Distance Fallback ---")
    try:

        lat1, lon1 = geocode_osm(origin)
        lat2, lon2 = geocode_osm(destination)
        
        if lat1 and lon1 and lat2 and lon2:
            osrm_url = f"http://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}?overview=false"
            res = requests.get(osrm_url, timeout=5)
            route_data = res.json()
            if route_data.get('code') == 'Ok':
                route = route_data['routes'][0]
                distance_km = route['distance'] / 1000.0
                duration_min = route['duration'] / 60.0
                return round(distance_km, 1), round(duration_min, 0)
    except Exception as e:
        print(f"--- OSRM Fallback Error: {str(e)} ---")

    return (None, None)

def get_route_details(origin, destination, waypoints=None):
    """
    Get detailed route information including polyline, steps, and distance.
    Waypoints should be a list of location strings.
    """
    if not gmaps:
        return None
    
    try:
        result = gmaps.directions(
            origin=origin,
            destination=destination,
            waypoints=waypoints,
            mode='driving',
            departure_time=datetime.now(),
            optimize_waypoints=True
        )
        
        if result and len(result) > 0:
            return result[0]
    except Exception as e:
        print(f"--- Google Maps Directions API Error: {str(e)} ---")
    
    return None

def geocode_address(address):
    """
    Convert an address to geographic coordinates (lat, lng).
    """
    if not gmaps:
        return (None, None)
    
    try:
        result = gmaps.geocode(address)
        if result and len(result) > 0:
            location = result[0]['geometry']['location']
            return (location['lat'], location['lng'])
    except Exception as e:
        print(f"--- Google Maps Geocoding API Error: {str(e)} ---")
    
    return (None, None)

def get_route_hubli_to_belagavi(stations=None):
    """
    Get a route from Hubli to Belagavi with optional intermediate stations.
    Returns demo data if API key is not configured.
    """
    origin = "Hubli, Karnataka, India"
    destination = "Belagavi, Karnataka, India"
    
    waypoints = stations if stations else []
    
    # Get real route from API
    real_route = get_route_details(origin, destination, waypoints)
    
    if real_route:
        return real_route
    
    # Fallback to demo data if API not available
    return get_demo_route_hubli_to_belagavi(stations)

def get_demo_route_hubli_to_belagavi(stations=None):
    """
    Generate demo route data for Hubli to Belagavi when API is not available.
    """
    demo_legs = []
    
    # Default stations if none provided
    default_stations = ["Dharwad, Karnataka", "Khanapur, Karnataka"]
    all_stations = stations if stations else default_stations
    
    # Create route with waypoints
    points = ["Hubli, Karnataka, India"] + all_stations + ["Belagavi, Karnataka, India"]
    
    total_distance = 0
    total_duration = 0
    
    for i in range(len(points) - 1):
        start = points[i]
        end = points[i + 1]
        
        # Generate realistic distances and durations
        if i == 0:  # Hubli to first station
            dist_km = 20.5
            dur_min = 35
        elif i == len(points) - 2:  # Last station to Belagavi
            dist_km = 45.0
            dur_min = 60
        else:  # Between stations
            dist_km = 30.0
            dur_min = 45
        
        total_distance += dist_km
        total_duration += dur_min
        
        # Generate demo steps
        demo_steps = [
            {
                'html_instructions': f'Start on main road heading toward {end}',
                'distance': {'text': f'{dist_km * 0.2} km'},
                'duration': {'text': f'{int(dur_min * 0.2)} mins'}
            },
            {
                'html_instructions': 'Continue straight on the highway',
                'distance': {'text': f'{dist_km * 0.6} km'},
                'duration': {'text': f'{int(dur_min * 0.6)} mins'}
            },
            {
                'html_instructions': f'Turn right to reach {end}',
                'distance': {'text': f'{dist_km * 0.2} km'},
                'duration': {'text': f'{int(dur_min * 0.2)} mins'}
            }
        ]
        
        demo_legs.append({
            'start_address': start,
            'end_address': end,
            'distance': {'text': f'{dist_km} km', 'value': int(dist_km * 1000)},
            'duration': {'text': f'{dur_min} mins', 'value': int(dur_min * 60)},
            'steps': demo_steps
        })
    
    return {
        'summary': 'NH48 Highway',
        'legs': demo_legs
    }

def send_booking_notification(booking, notification_type):
    """
    Send notifications via WhatsApp (log only) or Email (real SMTP).
    """
    if notification_type == 'WHATSAPP':
        recipient = booking.mobile
        message = (
            f"Hello {booking.customer_name}, your roadside assistance request "
            f"(ID: {booking.booking_id}) has been received. "
            f"Track status: http://127.0.0.1:8000/track/?booking_id={booking.booking_id}"
        )
        NotificationLog.objects.create(
            booking=booking,
            notification_type='WHATSAPP',
            recipient=recipient,
            message=message,
            status='SENT'
        )
        print(f"--- WHATSAPP Notification logged for {booking.booking_id} ---")
        return

    # ── EMAIL ──
    recipient = booking.customer_email
    subject = f"✅ Booking Confirmed — {booking.booking_id} | Roadside Assistance"
    track_url = f"http://127.0.0.1:8000/track/?booking_id={booking.booking_id}"

    plain_text = f"""Dear {booking.customer_name},

Your breakdown request has been received successfully!

Booking ID : {booking.booking_id}
Location   : {booking.location}
Vehicle    : {booking.vehicle_details}
Problem    : {booking.problem_description}

Track your request live here:
{track_url}

Our team will assign the nearest driver shortly.

— Roadside Assistance Team
"""

    html_body = f"""
<!DOCTYPE html>
<html>
<body style="margin:0;padding:0;font-family:Arial,sans-serif;background:#f5f5f5;">
  <table width="100%" cellpadding="0" cellspacing="0">
    <tr><td align="center" style="padding:30px 10px;">
      <table width="600" cellpadding="0" cellspacing="0" style="background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 4px 20px rgba(0,0,0,.1);">
        <!-- Header -->
        <tr><td style="background:#1a1a2e;padding:30px 40px;text-align:center;">
          <h1 style="color:#ffc107;margin:0;font-size:24px;">🚗 Roadside Assistance</h1>
          <p style="color:#aaa;margin:6px 0 0;">Your Safety, Our Priority</p>
        </td></tr>
        <!-- Green Banner -->
        <tr><td style="background:#28a745;padding:16px 40px;text-align:center;">
          <h2 style="color:#fff;margin:0;font-size:18px;">✅ Request Received Successfully</h2>
        </td></tr>
        <!-- Body -->
        <tr><td style="padding:30px 40px;">
          <p style="font-size:16px;color:#333;">Dear <strong>{booking.customer_name}</strong>,</p>
          <p style="color:#555;">Your breakdown assistance request has been submitted. Here are your booking details:</p>
          <table width="100%" style="background:#f8f9fa;border-radius:8px;padding:16px;margin:16px 0;" cellpadding="8">
            <tr><td style="color:#666;width:40%;">Booking ID</td><td style="font-weight:bold;color:#1a1a2e;">{booking.booking_id}</td></tr>
            <tr><td style="color:#666;">Location</td><td style="color:#333;">{booking.location}</td></tr>
            <tr><td style="color:#666;">Vehicle</td><td style="color:#333;">{booking.vehicle_details}</td></tr>
            <tr><td style="color:#666;">Problem</td><td style="color:#333;">{booking.problem_description}</td></tr>
          </table>
          <div style="text-align:center;margin:28px 0;">
            <a href="{track_url}" style="background:#ffc107;color:#1a1a2e;padding:14px 36px;border-radius:8px;text-decoration:none;font-weight:bold;font-size:16px;display:inline-block;">
              📍 Track My Request Live
            </a>
          </div>
          <p style="color:#888;font-size:13px;text-align:center;">A driver will be assigned to you shortly. You will receive another email with driver details.</p>
        </td></tr>
        <!-- Footer -->
        <tr><td style="background:#f0f0f0;padding:16px 40px;text-align:center;">
          <p style="color:#aaa;font-size:12px;margin:0;">© 2026 Roadside Assistance | Hubli, Karnataka</p>
        </td></tr>
      </table>
    </td></tr>
  </table>
</body>
</html>"""

    try:
        from django.core.mail import EmailMultiAlternatives
        msg = EmailMultiAlternatives(subject, plain_text, settings.DEFAULT_FROM_EMAIL, [recipient])
        msg.attach_alternative(html_body, "text/html")
        msg.send()
        # Also notify admin
        admin_msg = (
            f"New Request: {booking.booking_id}\n"
            f"Customer: {booking.customer_name} ({booking.customer_email})\n"
            f"Mobile: {booking.mobile}\n"
            f"Location: {booking.location}\n"
            f"Problem: {booking.problem_description}\n"
            f"Admin panel: http://127.0.0.1:8000/admin-dashboard/"
        )
        send_mail(
            f"🆕 New Assistance Request: {booking.booking_id}",
            admin_msg,
            settings.DEFAULT_FROM_EMAIL,
            [settings.EMAIL_HOST_USER],
            fail_silently=True,
        )

        # Notify assigned driver if any
        if booking.assigned_driver and booking.assigned_driver.user.email:
            driver_msg = (
                f"Hello {booking.assigned_driver.user.first_name},\n\n"
                f"You have been assigned a new roadside assistance request.\n\n"
                f"Booking ID: {booking.booking_id}\n"
                f"Customer: {booking.customer_name}\n"
                f"Mobile: {booking.mobile}\n"
                f"Location: {booking.location}\n"
                f"Problem: {booking.problem_description}\n\n"
                f"Please check your driver dashboard for more details: http://127.0.0.1:8000/driver-dashboard/\n"
            )
            send_mail(
                f"🚗 New Job Assigned: {booking.booking_id}",
                driver_msg,
                settings.DEFAULT_FROM_EMAIL,
                [booking.assigned_driver.user.email],
                fail_silently=True,
            )
            print(f"--- ✅ EMAIL sent to assigned driver {booking.assigned_driver.user.email} ---")

        print(f"--- ✅ REAL EMAIL sent to {recipient} ---")
    except Exception as e:
        print(f"--- ❌ EMAIL ERROR: {e} ---")

    # Log AFTER email attempt so the DB write doesn't race with the booking transaction
    try:
        NotificationLog.objects.create(
            booking=booking,
            notification_type='EMAIL',
            recipient=recipient,
            message=plain_text,
            status='SENT'
        )
    except Exception as e:
        print(f"--- ❌ NotificationLog write error: {e} ---")

    print(f"--- EMAIL Notification logged for {booking.booking_id} ---")


def notify_status_change(booking):
    """
    Send a real status-update email to the customer whenever booking status changes.
    Triggered automatically by Booking.save() on status change.
    """
    driver = booking.assigned_driver

    status_labels = {
        'APPROVED':   ('🔔 Request Approved', '#17a2b8',   'Your request has been approved! A driver is being assigned.'),
        'ASSIGNED':   ('🚗 Driver Assigned',   '#007bff',   f'Driver <strong>{driver.user.get_full_name() if driver else "N/A"}</strong> has been assigned to your request.'),
        'ACCEPTED':   ('✔️ Driver Accepted',   '#6f42c1',   f'<strong>{driver.user.get_full_name() if driver else "Driver"}</strong> has accepted your job and will be heading to you soon.'),
        'ON_THE_WAY': ('🛣️ Driver On the Way', '#fd7e14',   f'<strong>{driver.user.get_full_name() if driver else "Driver"}</strong> is now on the way to your location! Track the live map for real-time position.'),
        'COMPLETED':  ('✅ Service Completed',  '#28a745',   'Your service has been completed. Thank you for choosing Roadside Assistance!'),
        'REJECTED':   ('❌ Request Rejected',   '#dc3545',   'Your request has been rejected. Please contact our support team.'),
    }

    if booking.status not in status_labels:
        return

    label, color, body_msg = status_labels[booking.status]
    track_url = f"http://127.0.0.1:8000/track/?booking_id={booking.booking_id}"

    # Build driver detail block
    driver_block = ""
    if driver and booking.status in ['ASSIGNED', 'ACCEPTED', 'ON_THE_WAY']:
        driver_block = f"""
        <table width="100%" style="background:#f8f9fa;border-radius:8px;padding:16px;margin:16px 0;" cellpadding="8">
          <tr><td style="color:#666;width:40%;">Driver Name</td><td><strong>{driver.user.get_full_name()}</strong></td></tr>
          <tr><td style="color:#666;">Vehicle No.</td><td>{driver.vehicle_number}</td></tr>
          <tr><td style="color:#666;">Mobile</td><td><a href="tel:{driver.mobile}">{driver.mobile}</a></td></tr>
        </table>"""

    plain_msg = (
        f"Dear {booking.customer_name},\n\n"
        f"Status Update for Booking {booking.booking_id}: {label}\n\n"
        + (f"Driver: {driver.user.get_full_name()} | Vehicle: {driver.vehicle_number} | Mobile: {driver.mobile}\n\n" if driver and booking.status in ['ASSIGNED','ACCEPTED','ON_THE_WAY'] else "")
        + f"Track live: {track_url}\n\n— Roadside Assistance Team"
    )

    html_body = f"""
<!DOCTYPE html>
<html>
<body style="margin:0;padding:0;font-family:Arial,sans-serif;background:#f5f5f5;">
  <table width="100%" cellpadding="0" cellspacing="0">
    <tr><td align="center" style="padding:30px 10px;">
      <table width="600" cellpadding="0" cellspacing="0" style="background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 4px 20px rgba(0,0,0,.1);">
        <tr><td style="background:#1a1a2e;padding:30px 40px;text-align:center;">
          <h1 style="color:#ffc107;margin:0;font-size:24px;">🚗 Roadside Assistance</h1>
        </td></tr>
        <tr><td style="background:{color};padding:16px 40px;text-align:center;">
          <h2 style="color:#fff;margin:0;font-size:18px;">{label}</h2>
        </td></tr>
        <tr><td style="padding:30px 40px;">
          <p style="font-size:16px;color:#333;">Dear <strong>{booking.customer_name}</strong>,</p>
          <p style="color:#555;">{body_msg}</p>
          {driver_block}
          <div style="text-align:center;margin:28px 0;">
            <a href="{track_url}" style="background:#ffc107;color:#1a1a2e;padding:14px 36px;border-radius:8px;text-decoration:none;font-weight:bold;font-size:16px;display:inline-block;">
              📍 Track Live Now
            </a>
          </div>
          <p style="color:#888;font-size:12px;text-align:center;">Booking ID: <strong>{booking.booking_id}</strong></p>
        </td></tr>
        <tr><td style="background:#f0f0f0;padding:16px 40px;text-align:center;">
          <p style="color:#aaa;font-size:12px;margin:0;">© 2026 Roadside Assistance | Hubli, Karnataka</p>
        </td></tr>
      </table>
    </td></tr>
  </table>
</body>
</html>"""

    # Log notifications AFTER email attempt to avoid racing the booking transaction lock

    # Send real email
    try:
        from django.core.mail import EmailMultiAlternatives
        msg = EmailMultiAlternatives(
            subject=f"[{booking.booking_id}] {label} — Roadside Assistance",
            body=plain_msg,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[booking.customer_email],
        )
        msg.attach_alternative(html_body, "text/html")
        msg.send()
        print(f"--- ✅ STATUS EMAIL sent to {booking.customer_email} — {label} ---")
    except Exception as e:
        print(f"--- ❌ EMAIL ERROR: {e} ---")

    try:
        NotificationLog.objects.create(
            booking=booking,
            notification_type='EMAIL',
            recipient=booking.customer_email,
            message=plain_msg,
            status='SENT'
        )
        NotificationLog.objects.create(
            booking=booking,
            notification_type='WHATSAPP',
            recipient=booking.mobile,
            message=plain_msg,
            status='SENT'
        )
    except Exception as e:
        print(f"--- ❌ NotificationLog write error: {e} ---")

