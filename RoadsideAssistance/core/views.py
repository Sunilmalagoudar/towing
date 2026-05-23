import csv
import json
import math
import base64
from django.core.files.base import ContentFile
from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.http import HttpResponse, JsonResponse, FileResponse
from django.views.decorators.csrf import csrf_exempt
from .models import Booking, Driver, ServiceMan, NotificationLog, ContactMessage
from .services import get_distance_and_duration, send_booking_notification
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Count, Q, Avg
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from datetime import timedelta
import google.generativeai as genai
from PIL import Image

def verify_image_genai(image_file):
    """
    Verifies if the uploaded image is a genuine vehicle breakdown photo.
    Combines AI analysis with strict heuristic checks (size, resolution, metadata).
    """
    # ── HEURISTIC CHECKS (Run even without AI) ───────────────────────────────
    try:
        img_temp = Image.open(image_file)
        width, height = img_temp.size
        
        # 1. Resolution check: Real phone photos are usually > 2MP
        # Modern phones are 12MP+, but we allow down to 0.4MP for high compression.
        if (width * height) < 400000:  # Less than ~0.4 Megapixel
             return False, "low_resolution_suspected_internet_thumbnail"

        # 2. File size check: Real photos are rarely under 100KB
        image_file.seek(0, 2) # Seek to end
        file_size = image_file.tell()
        image_file.seek(0)    # Reset
        if file_size < 100000: # Less than 100KB
            return False, "file_size_too_small_likely_compressed_web_image"

        # 3. EXIF Metadata check
        # NOTE: Many mobile browsers strip EXIF for privacy. 
        # We will NO LONGER hard-reject based on missing metadata.
        # Instead, we just note it for the AI to consider.
        exif_data = img_temp._getexif()
        has_exif = exif_data is not None
        
        # We only hard-reject if BOTH metadata is missing AND size is extremely small
        if not has_exif and (file_size < 80000):
            return False, "missing_metadata_and_very_small_size"

    except Exception as e:
        print(f"DEBUG: Heuristic check error: {e}")
        # If we can't even open the image, something is wrong
        return False, "invalid_image_format"

    # ── AI ANALYSIS (If Key is Configured) ──────────────────────────────────
    api_key = getattr(settings, 'GEMINI_API_KEY', None)
    if not api_key or api_key == 'YOUR_GEMINI_API_KEY':
        # If no AI key, we rely solely on heuristics
        print("DEBUG: Gemini API Key not configured -- using only heuristic checks.")
        return True, "verified_by_heuristics_only"

    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-1.5-flash')
        
        # Reset pointer for AI
        image_file.seek(0)
        img = Image.open(image_file)

        metadata_context = "The image HAS camera metadata." if has_exif else "The image has NO camera metadata (highly suspicious)."

        prompt = (
            f"Context: {metadata_context}\n"
            f"Image Stats: {width}x{height} pixels, {file_size/1024:.1f}KB file size.\n\n"
            "You are a PARANOID fraud-detection AI. Your ONLY job is to REJECT fake/internet images.\n"
            "Respond with 'YES' ONLY if you are 100% sure this is a real-life photo taken at a breakdown scene.\n\n"
            "REJECT ('NO') if you see ANY of these:\n"
            "  - Professional lighting, perfect car paint, showroom/studio backgrounds.\n"
            "  - Branded logos, watermarks, or text overlays (even small ones).\n"
            "  - High-resolution 'wallpaper' style or marketing photography.\n"
            "  - Perfectly centered, artistically composed shots.\n"
            "  - Clean, shiny cars with no context of being stuck on a road.\n"
            "  - Screenshots (look for UI elements or compression artifacts).\n\n"
            "ACCEPT ('YES') ONLY if:\n"
            "  - It looks like a messy, candid photo taken by a stressed driver.\n"
            "  - It shows a real road, dirt, grass, or outdoor environment with natural lighting.\n"
            "  - It shows clear evidence of a problem (flat tire, smoke, hood open).\n\n"
            "When in doubt, say NO. It is better to reject a real photo than to accept a fake one.\n"
            "Respond with ONLY one word: 'YES' or 'NO'."
        )

        response = model.generate_content([prompt, img])
        text = response.text.strip().upper()
        print(f"DEBUG: Strict Gemini AI response: {text}")

        if 'YES' in text:
            return True, "ai_verified"
        else:
            return False, "ai_rejected_suspected_fake"

    except Exception as e:
        print(f"DEBUG: GenAI Error: {e}")
        # On API error, we still fall back to the heuristic result we already got
        return True, "api_error_passed_by_heuristics"


# ── Service Stations on Hubli–Belagavi NH48 corridor ─────────────────────────
SERVICE_STATIONS = {
    'Hubli':    {'lat': 15.3647, 'lng': 75.1240, 'address': 'Hubli, Karnataka'},
    'Nugikeri': {'lat': 15.4385, 'lng': 74.9667, 'address': 'Nugikeri, Karnataka'},
    'Dharwad':  {'lat': 15.4589, 'lng': 74.9899, 'address': 'Dharwad New Bus Stand, Karnataka'},
    'Kittur':   {'lat': 15.6025, 'lng': 74.7915, 'address': 'Kittur, Karnataka'},
    'Belagavi': {'lat': 15.8497, 'lng': 74.4977, 'address': 'Belagavi, Karnataka'},
}

# Rough keyword → lat/lng mapping for locations the customer types
LOCATION_HINTS = [
    (['hubli', 'hubballi'],              (15.3647, 75.1240)),
    (['nugikeri'],                        (15.4385, 74.9667)),
    (['dharwad', 'dharward'],            (15.4589, 74.9899)),
    (['kittur', 'alnavar', 'munavalli'], (15.6025, 74.7915)),
    (['khanapur', 'londa'],              (15.6800, 74.6500)),
    (['gokak', 'ramdurg'],               (16.1700, 74.8200)),
    (['belgaum', 'belagavi', 'belgum'],  (15.8497, 74.4977)),
    (['saundatti', 'bailhongal'],        (15.7700, 74.9100)),
]

def _get_approx_coords(location_text):
    """Try to get approximate lat/lng for a typed location using keyword hints."""
    loc_lower = location_text.lower()
    for keywords, coords in LOCATION_HINTS:
        if any(kw in loc_lower for kw in keywords):
            return coords
    # Default to NH48 midpoint if no keyword match
    return (15.61, 74.82)

def find_nearest_station(location_text):
    """
    Given a customer's typed location, return (station_name, distance_km)
    for the nearest service hub using haversine distance.
    """
    cust_lat, cust_lng = _get_approx_coords(location_text)
    best_name = None
    best_dist = float('inf')
    for name, info in SERVICE_STATIONS.items():
        d = _haversine_km(cust_lat, cust_lng, info['lat'], info['lng'])
        if d < best_dist:
            best_dist = d
            best_name = name
    return best_name, round(best_dist, 1)

def home(request):
    if request.method == 'POST':
        customer_name = request.POST.get('customer_name')
        customer_email = request.POST.get('customer_email')
        mobile = request.POST.get('mobile')
        service_type = request.POST.get('service_type', 'TOWING')
        vehicle_brand = request.POST.get('vehicle_brand')
        vehicle_model = request.POST.get('vehicle_model')
        vehicle_details = f"{vehicle_brand} {vehicle_model}"
        
        # Handle both direct file upload and base64 camera capture
        breakdown_image = request.FILES.get('breakdown_image')
        image_base64 = request.POST.get('breakdown_image_base64')
        
        if not breakdown_image and image_base64:
            if 'base64,' in image_base64:
                format, imgstr = image_base64.split(';base64,')
                ext = format.split('/')[-1]
                breakdown_image = ContentFile(base64.b64decode(imgstr), name=f"capture.{ext}")

        location = request.POST.get('location')
        problem_description = request.POST.get('problem_description')

        # ── AI Image Verification ───────────────────────────────────────────────
        is_genuine = True
        if breakdown_image:
            # For ContentFile, seek(0) is fine but it's already at start
            if hasattr(breakdown_image, 'seek'):
                breakdown_image.seek(0)
            is_genuine, rejection_reason = verify_image_genai(breakdown_image)
            if hasattr(breakdown_image, 'seek'):
                breakdown_image.seek(0)  # Reset pointer before saving

            if not is_genuine:
                # Custom error message based on rejection reason
                error_msg = "🚫 Invalid Image: Our system detected this as a fake, stock, or internet image."
                if rejection_reason == "low_resolution_suspected_internet_thumbnail":
                    error_msg = "🚫 Image Rejected: Resolution is too low. Please take a high-quality photo with your camera."
                elif rejection_reason == "file_size_too_small_likely_compressed_web_image":
                    error_msg = "🚫 Image Rejected: File size is too small, suggesting it was downloaded from the web."
                elif rejection_reason == "missing_metadata_and_very_small_size":
                    error_msg = "🚫 Image Rejected: No camera metadata found and file size is extremely small."

                messages.error(
                    request,
                    f"{error_msg} We only accept genuine, real-life photos taken at the breakdown scene "
                    "(e.g., showing a flat tyre, open bonnet, smoke, damage, or the vehicle stuck on the roadside)."
                )
                return render(request, 'home.html')
        # ────────────────────────────────────────────────────────────────────────

        # ── Service Area Check: Hubli → Belagavi (NH48) corridor only ──────────
        # All towns/keywords on or near the Hubli–Belagavi route
        SERVICEABLE_LOCATIONS = [
            'nugikeri', 'hubli', 'hubballi', 'dharwad', 'dharward',
            'kittur', 'belgaum', 'belagavi', 'belgum',
            'alnavar', 'londa', 'khanapur', 'gokak', 'ramdurg',
            'saundatti', 'bailhongal', 'munavalli', 'shiggaon',
            'kalaghatgi', 'kalghatgi', 'navalgund', 'annigeri',
            'kundgol', 'yelahanka', 'haveri',
        ]
        location_lower = location.lower()
        is_serviceable = any(area in location_lower for area in SERVICEABLE_LOCATIONS)

        if not is_serviceable:
            messages.warning(
                request,
                f"⚠️ Sorry, we currently serve only the Hubli–Belagavi (NH48) corridor. "
                f"Your location '{location}' is outside our service area. "
                f"We will reach out to you soon as we expand!"
            )
            return render(request, 'home.html')
        # ────────────────────────────────────────────────────────────────────────

        # ── Customer GPS coords (from Swiggy-style detect button) ──────────────
        try:
            customer_lat = float(request.POST.get('customer_lat') or 0) or None
            customer_lng = float(request.POST.get('customer_lng') or 0) or None
        except (ValueError, TypeError):
            customer_lat = customer_lng = None
            
        destination = request.POST.get('final_destination')
        if service_type == 'REPAIR':
            # For repairs, the "destination" is the customer's location itself
            # but we use the nearest station as a reference for distance calculation
            nearest_hub_name, hub_dist = find_nearest_station(location)
            hub_info = SERVICE_STATIONS.get(nearest_hub_name, SERVICE_STATIONS['Hubli'])
            destination = f"{hub_info['lat']},{hub_info['lng']}"
        elif not destination:
            destination = "Hubli, Karnataka, India"

        # If live GPS coords exist, use them as origin, else use text location
        if customer_lat and customer_lng:
            origin = f"{customer_lat},{customer_lng}"
        else:
            origin = location
            
        distance, duration = get_distance_and_duration(origin, destination)
        
        if distance is None:
            import random
            distance = round(random.uniform(2.5, 45.0), 1)
        
        # Pricing: ₹70/km + ₹300 service fee for on-site repairs
        base_price = distance * 70
        if service_type == 'REPAIR':
            total_price = base_price + 300  # Flat ₹300 service fee for repair
        else:
            total_price = base_price

        # Fallback: keyword-based approximation if GPS not provided
        if not customer_lat or not customer_lng:
            customer_lat, customer_lng = _get_approx_coords(location)
        # ──────────────────────────────────────────────────────────────────────

        # Auto-assign an active driver
        assigned_driver = Driver.objects.filter(is_active=True).first()
        status = 'ASSIGNED' if assigned_driver else 'PENDING'

        booking = Booking.objects.create(
            customer_name=customer_name,
            customer_email=customer_email,
            mobile=mobile,
            service_type=service_type,
            vehicle_brand=vehicle_brand,
            vehicle_model=vehicle_model,
            vehicle_details=vehicle_details,
            breakdown_image=breakdown_image,
            is_genuine_breakdown=is_genuine,
            location=location,
            destination=destination,
            problem_description=problem_description,
            distance=distance,
            total_price=total_price,
            assigned_driver=assigned_driver,
            status=status,
            customer_lat=customer_lat,
            customer_lng=customer_lng,
        )
        print(f"DEBUG: Created booking {booking.booking_id} — distance: {distance} km")

        # Email is triggered automatically by Booking.save() in models.py
        messages.success(
            request,
            f"Your request has been submitted! Booking ID: {booking.booking_id}. "
            f"A confirmation email has been sent to {customer_email}."
        )
        return redirect(f"{reverse('track_status')}?booking_id={booking.booking_id}")

    return render(request, 'home.html')

def track_status(request):
    booking_id = request.GET.get('booking_id')
    booking = None
    origin_lat = origin_lng = dest_lat = dest_lng = None
    if booking_id:
        try:
            booking = Booking.objects.get(booking_id=booking_id)
            # We don't need nearest_station logic anymore for tracking
            
            # Get coordinates for the tracking map fallback
            from .services import geocode_osm
            
            if booking.customer_lat and booking.customer_lng:
                origin_lat, origin_lng = booking.customer_lat, booking.customer_lng
            else:
                lat, lng = geocode_osm(booking.location)
                if lat and lng:
                    origin_lat, origin_lng = lat, lng
                    
            lat, lng = geocode_osm(booking.destination or "Hubli, Karnataka")
            if lat and lng:
                dest_lat, dest_lng = lat, lng
                
        except Booking.DoesNotExist:
            pass

    context = {
        'booking': booking,
        'booking_id': booking_id,
        'origin_lat': origin_lat or 15.3647,
        'origin_lng': origin_lng or 75.1240,
        'dest_lat': dest_lat or 15.3647,
        'dest_lng': dest_lng or 75.1240,
        'google_maps_api_key': settings.GOOGLE_MAPS_API_KEY,
        'all_stations_json': json.dumps([
            {'name': n, **v} for n, v in SERVICE_STATIONS.items()
        ]),
    }
    return render(request, 'track_status.html', context)


def _haversine_km(lat1, lng1, lat2, lng2):
    """Calculate straight-line distance in km between two GPS points."""
    R = 6371
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

# REST API Endpoint for Status Tracking (enhanced with live driver GPS + ETA)
def api_track_status(request, booking_id):
    try:
        booking = Booking.objects.get(booking_id=booking_id)
        driver_lat = driver_lng = eta_minutes = None
        driver_name = driver_vehicle = driver_mobile = None

        if booking.assigned_driver:
            d = booking.assigned_driver
            driver_lat = d.current_lat
            driver_lng = d.current_lng
            driver_name = d.user.get_full_name()
            driver_vehicle = d.vehicle_number
            driver_mobile = d.mobile

            # Customer location: use real GPS coords stored at booking time
            CUSTOMER_LAT = booking.customer_lat or 15.4589
            CUSTOMER_LNG = booking.customer_lng or 75.0078
            dist_km = _haversine_km(driver_lat, driver_lng, CUSTOMER_LAT, CUSTOMER_LNG)
            # Avg speed 40 km/h
            eta_minutes = round((dist_km / 40) * 60, 1) if booking.status in ['ACCEPTED', 'ON_THE_WAY'] else None

        data = {
            'booking_id': booking.booking_id,
            'customer_name': booking.customer_name,
            'status': booking.status,
            'status_display': booking.get_status_display(),
            'location': booking.location,
            'driver': driver_name,
            'driver_vehicle': driver_vehicle,
            'driver_mobile': driver_mobile,
            'driver_lat': driver_lat,
            'driver_lng': driver_lng,
            'eta_minutes': eta_minutes,
            'created_at': booking.created_at.isoformat(),
        }
        return JsonResponse(data)
    except Booking.DoesNotExist:
        return JsonResponse({'error': 'Booking not found'}, status=404)

# API: Driver pushes live GPS location from browser
@login_required
@csrf_exempt
def api_update_driver_location(request):
    if request.method == 'POST':
        try:
            driver = Driver.objects.filter(user=request.user).first()
            serviceman = ServiceMan.objects.filter(user=request.user).first()
            
            profile = driver if driver else serviceman
            if not profile:
                return JsonResponse({'error': 'Not staff'}, status=403)
                
            data = json.loads(request.body)
            lat = float(data.get('lat'))
            lng = float(data.get('lng'))
            profile.current_lat = lat
            profile.current_lng = lng
            profile.save(update_fields=['current_lat', 'current_lng'])
            return JsonResponse({'success': True, 'lat': lat, 'lng': lng})
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)
    return JsonResponse({'error': 'POST only'}, status=405)


@staff_member_required
def export_bookings_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="roadside_bookings.csv"'

    writer = csv.writer(response)
    writer.writerow(['Booking ID', 'Customer Name', 'Mobile', 'Status', 'Driver/ServiceMan', 'Location', 'Created At'])

    bookings = Booking.objects.all().order_by('-created_at')
    for b in bookings:
        assigned_name = b.assigned_staff_name or 'N/A'
        writer.writerow([b.booking_id, b.customer_name, b.mobile, b.status, assigned_name, b.location, b.created_at])

    return response

@staff_member_required
def admin_dashboard(request):
    search_query = request.GET.get('search', '').strip()
    
    bookings_qs = Booking.objects.all()
    if search_query:
        bookings_qs = bookings_qs.filter(
            Q(booking_id__icontains=search_query) |
            Q(customer_name__icontains=search_query) |
            Q(mobile__icontains=search_query)
        )
    
    total_bookings = Booking.objects.count()
    pending_bookings = Booking.objects.filter(status='PENDING').count()
    completed_bookings = Booking.objects.filter(status='COMPLETED').count()
    active_drivers = Driver.objects.filter(is_active=True).count()
    active_servicemen = ServiceMan.objects.filter(is_active=True).count()
    recent_bookings = bookings_qs.order_by('-created_at')[:10]
    print(f"DEBUG: Admin Dashboard loaded. Total bookings: {total_bookings}, Recent in view: {len(recent_bookings)}")

    context = {
        'total_bookings': total_bookings,
        'pending_bookings': pending_bookings,
        'completed_bookings': completed_bookings,
        'active_drivers': active_drivers,
        'active_servicemen': active_servicemen,
        'recent_bookings': recent_bookings,
        'search_query': search_query,
    }
    return render(request, 'admin_dashboard.html', context)


@staff_member_required
def admin_notification_logs(request):
    logs = NotificationLog.objects.all().order_by('-sent_at')
    return render(request, 'admin_notification_logs.html', {'logs': logs})

@staff_member_required
def admin_reports(request):
    today = timezone.now().date()
    status_counts = Booking.objects.values('status').annotate(count=Count('id'))
    
    # Daily Report: Bookings from the last 24 hours
    daily_bookings = Booking.objects.filter(created_at__date=today).order_by('-created_at')
    daily_count = daily_bookings.count()
    
    # Performance Report with Ratings
    driver_performance = Driver.objects.annotate(
        completed_tasks=Count('bookings', filter=Q(bookings__status='COMPLETED')),
        avg_rating=Avg('bookings__rating')
    ).order_by('-avg_rating', '-completed_tasks')
    
    serviceman_performance = ServiceMan.objects.annotate(
        completed_tasks=Count('bookings', filter=Q(bookings__status='COMPLETED')),
        avg_rating=Avg('bookings__rating')
    ).order_by('-avg_rating', '-completed_tasks')
    
    context = {
        'status_counts': status_counts,
        'driver_performance': driver_performance,
        'serviceman_performance': serviceman_performance,
        'daily_bookings': daily_bookings,
        'daily_count': daily_count,
        'today': today,
    }
    return render(request, 'admin_reports.html', context)

def submit_rating(request, booking_id):
    booking = get_object_or_404(Booking, booking_id=booking_id)
    if request.method == 'POST' and booking.status == 'COMPLETED' and not booking.rating:
        rating = request.POST.get('rating')
        feedback = request.POST.get('feedback')
        if rating:
            booking.rating = int(rating)
            booking.feedback = feedback
            booking.save()
            messages.success(request, "Thank you for your rating!")
    return redirect('track_status')


@staff_member_required
def admin_driver_registration(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        mobile = request.POST.get('mobile')
        vehicle_number = request.POST.get('vehicle_number')

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists.")
        else:
            user = User.objects.create_user(username=username, email=email, password=password, first_name=first_name, last_name=last_name)
            Driver.objects.create(user=user, mobile=mobile, vehicle_number=vehicle_number)
            messages.success(request, f"Driver {first_name} {last_name} registered successfully!")
            return redirect('admin_driver_list')

    return render(request, 'admin_driver_registration.html')

@staff_member_required
def admin_driver_list(request):
    drivers = Driver.objects.all().select_related('user')
    return render(request, 'admin_driver_list.html', {'drivers': drivers})

@staff_member_required
def admin_driver_edit(request, driver_id):
    driver = get_object_or_404(Driver, id=driver_id)
    if request.method == 'POST':
        driver.user.first_name = request.POST.get('first_name')
        driver.user.last_name = request.POST.get('last_name')
        driver.user.email = request.POST.get('email')
        driver.mobile = request.POST.get('mobile')
        driver.vehicle_number = request.POST.get('vehicle_number')
        driver.is_active = request.POST.get('is_active') == 'on'
        driver.user.save()
        driver.save()
        messages.success(request, f"Driver {driver.user.get_full_name()} updated successfully.")
        return redirect('admin_driver_list')
    
    return render(request, 'admin_driver_edit.html', {'driver': driver})

@staff_member_required
def admin_driver_delete(request, driver_id):
    driver = get_object_or_404(Driver, id=driver_id)
    user = driver.user
    name = user.get_full_name()
    driver.delete()
    user.delete()
    messages.success(request, f"Driver {name} and associated user account deleted.")
    return redirect('admin_driver_list')

# --- Service Man Management ---

@staff_member_required
def admin_serviceman_registration(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        mobile = request.POST.get('mobile')
        specialization = request.POST.get('specialization', 'General Repair')

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists.")
        else:
            user = User.objects.create_user(username=username, email=email, password=password, first_name=first_name, last_name=last_name)
            ServiceMan.objects.create(user=user, mobile=mobile, specialization=specialization)
            messages.success(request, f"Service Man {first_name} {last_name} registered successfully!")
            return redirect('admin_serviceman_list')

    return render(request, 'admin_serviceman_registration.html')

@staff_member_required
def admin_serviceman_list(request):
    servicemen = ServiceMan.objects.all().select_related('user')
    return render(request, 'admin_serviceman_list.html', {'servicemen': servicemen})

@staff_member_required
def admin_serviceman_edit(request, serviceman_id):
    serviceman = get_object_or_404(ServiceMan, id=serviceman_id)
    if request.method == 'POST':
        serviceman.user.first_name = request.POST.get('first_name')
        serviceman.user.last_name = request.POST.get('last_name')
        serviceman.user.email = request.POST.get('email')
        serviceman.mobile = request.POST.get('mobile')
        serviceman.specialization = request.POST.get('specialization')
        serviceman.is_active = request.POST.get('is_active') == 'on'
        serviceman.user.save()
        serviceman.save()
        messages.success(request, f"Service Man {serviceman.user.get_full_name()} updated successfully.")
        return redirect('admin_serviceman_list')
    
    return render(request, 'admin_serviceman_edit.html', {'serviceman': serviceman})

@staff_member_required
def admin_serviceman_delete(request, serviceman_id):
    serviceman = get_object_or_404(ServiceMan, id=serviceman_id)
    user = serviceman.user
    name = user.get_full_name()
    serviceman.delete()
    user.delete()
    messages.success(request, f"Service Man {name} and associated user account deleted.")
    return redirect('admin_serviceman_list')

# REST API Endpoint for Creating a Booking

@csrf_exempt
def api_create_booking(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            booking = Booking.objects.create(
                customer_name=data.get('customer_name'),
                mobile=data.get('mobile'),
                vehicle_details=data.get('vehicle_details'),
                location=data.get('location'),
                problem_description=data.get('problem_description')
            )
            return JsonResponse({
                'message': 'Booking created successfully',
                'booking_id': booking.booking_id
            }, status=201)
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)
    return JsonResponse({'error': 'Only POST method allowed'}, status=405)

@staff_member_required
def admin_assign_driver(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    drivers = Driver.objects.filter(is_active=True)
    servicemen = ServiceMan.objects.filter(is_active=True)
    
    if request.method == 'POST':
        driver_id = request.POST.get('driver_id')
        serviceman_id = request.POST.get('serviceman_id')
        new_status = request.POST.get('status')
        
        if driver_id:
            driver = get_object_or_404(Driver, id=driver_id)
            booking.assigned_driver = driver
            booking.assigned_service_man = None
            if not new_status or new_status == 'PENDING':
                booking.status = 'ASSIGNED'
            else:
                booking.status = new_status
        elif serviceman_id:
            serviceman = get_object_or_404(ServiceMan, id=serviceman_id)
            booking.assigned_service_man = serviceman
            booking.assigned_driver = None
            if not new_status or new_status == 'PENDING':
                booking.status = 'ASSIGNED'
            else:
                booking.status = new_status
        elif new_status:
            booking.status = new_status
            
        booking.save()
        messages.success(request, f"Booking {booking.booking_id} updated successfully.")
        return redirect('admin_dashboard')
        
    context = {
        'booking': booking,
        'drivers': drivers,
        'servicemen': servicemen,
    }
    return render(request, 'admin_assign_driver.html', context)

def driver_login(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            # Check if user is Driver or ServiceMan
            is_driver = Driver.objects.filter(user=user).exists()
            is_serviceman = ServiceMan.objects.filter(user=user).exists()
            
            if is_driver or is_serviceman:
                return redirect('driver_dashboard')
            else:
                messages.error(request, "Invalid login for staff portal.")
                logout(request)
        else:
            messages.error(request, "Invalid username or password.")
    
    return render(request, 'driver_login.html')

@login_required
def driver_dashboard(request):
    driver = Driver.objects.filter(user=request.user).first()
    serviceman = ServiceMan.objects.filter(user=request.user).first()
    
    if not driver and not serviceman:
        messages.error(request, "Access denied. You are not registered as staff.")
        logout(request)
        return redirect('driver_login')
    
    if driver:
        active_tasks = Booking.objects.filter(assigned_driver=driver).exclude(status='COMPLETED').order_by('-created_at')
        task_history = Booking.objects.filter(assigned_driver=driver, status='COMPLETED').order_by('-updated_at')[:5]
        role = "Towing Driver"
        profile = driver
    else:
        active_tasks = Booking.objects.filter(assigned_service_man=serviceman).exclude(status='COMPLETED').order_by('-created_at')
        task_history = Booking.objects.filter(assigned_service_man=serviceman, status='COMPLETED').order_by('-updated_at')[:5]
        role = "Service Man"
        profile = serviceman
    
    context = {
        'profile': profile,
        'role': role,
        'active_tasks': active_tasks,
        'task_history': task_history,
        'assigned_tasks_count': active_tasks.count(),
        'completed_tasks_count': Booking.objects.filter(
            Q(assigned_driver=driver) if driver else Q(assigned_service_man=serviceman), 
            status='COMPLETED'
        ).count(),
    }
    return render(request, 'driver_dashboard.html', context)

@login_required
def update_task_status(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    
    driver = Driver.objects.filter(user=request.user).first()
    serviceman = ServiceMan.objects.filter(user=request.user).first()
    
    # Ensure the task is assigned to this user
    is_assigned = False
    if driver and booking.assigned_driver == driver:
        is_assigned = True
    elif serviceman and booking.assigned_service_man == serviceman:
        is_assigned = True
        
    if not is_assigned:
        return HttpResponse("Unauthorized", status=401)
    
    if request.method == 'POST':
        new_status = request.POST.get('status')
        if new_status in ['ACCEPTED', 'ON_THE_WAY', 'COMPLETED']:
            booking.status = new_status
            booking.save()
            messages.success(request, f"Status for booking {booking.booking_id} updated successfully.")
        
    return redirect('driver_dashboard')

def logout_view(request):
    logout(request)
    return redirect('home')

def error_404(request, exception):
    return render(request, '404.html', status=404)

def error_500(request):
    return render(request, '500.html', status=500)

def contact_team(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        email = request.POST.get('email')
        message = request.POST.get('message')

        try:
            from django.core.mail import EmailMultiAlternatives

            # Save the message to the database
            ContactMessage.objects.create(name=name, email=email, message=message)

            # ── 1. Notify the admin ──────────────────────────────────────────
            send_mail(
                subject=f"📩 Support Request from {name}",
                message=f"Name: {name}\nEmail: {email}\n\nMessage:\n{message}",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[settings.EMAIL_HOST_USER],
                fail_silently=False,
            )

            # ── 2. Send confirmation email to the user ───────────────────────
            user_subject = "✅ We received your message — Roadside Assistance"

            user_plain = f"""Dear {name},

Thank you for reaching out to Roadside Assistance!

We have received your message and our support team will get back to you
on {email} within 24 hours.

Your Message:
{message}

If this is an emergency, please call our hotline immediately:
📞 +1 (800) ROAD-HELP

— Roadside Assistance Support Team
"""

            user_html = f"""<!DOCTYPE html>
<html>
<body style="margin:0;padding:0;font-family:Arial,sans-serif;background:#f5f5f5;">
  <table width="100%" cellpadding="0" cellspacing="0">
    <tr><td align="center" style="padding:30px 10px;">
      <table width="600" cellpadding="0" cellspacing="0"
             style="background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 4px 20px rgba(0,0,0,.1);">

        <!-- Header -->
        <tr><td style="background:#1a1a2e;padding:30px 40px;text-align:center;">
          <h1 style="color:#ffc107;margin:0;font-size:24px;">🚗 Roadside Assistance</h1>
          <p style="color:#aaa;margin:6px 0 0;">Your Safety, Our Priority</p>
        </td></tr>

        <!-- Green Banner -->
        <tr><td style="background:#28a745;padding:16px 40px;text-align:center;">
          <h2 style="color:#fff;margin:0;font-size:18px;">✅ Message Received!</h2>
        </td></tr>

        <!-- Body -->
        <tr><td style="padding:30px 40px;">
          <p style="font-size:16px;color:#333;">Dear <strong>{name}</strong>,</p>
          <p style="color:#555;">
            Thank you for contacting <strong>Roadside Assistance</strong>. We have received your
            support request and our team will respond to <strong>{email}</strong> within
            <strong>24 hours</strong>.
          </p>

          <!-- Message recap -->
          <table width="100%"
                 style="background:#f8f9fa;border-radius:8px;padding:16px;margin:16px 0;"
                 cellpadding="8">
            <tr>
              <td style="color:#666;width:30%;vertical-align:top;">Your Message</td>
              <td style="color:#333;">{message}</td>
            </tr>
          </table>

          <!-- Emergency callout -->
          <div style="background:#fff3cd;border-left:4px solid #ffc107;
                      padding:14px 18px;border-radius:6px;margin:20px 0;">
            <p style="margin:0;color:#856404;">
              🚨 <strong>Emergency?</strong> Call our 24/7 hotline:
              <a href="tel:+18007623-4357" style="color:#856404;font-weight:bold;">
                +1 (800) ROAD-HELP
              </a>
            </p>
          </div>

          <p style="color:#888;font-size:13px;text-align:center;">
            We appreciate you choosing Roadside Assistance.
          </p>
        </td></tr>

        <!-- Footer -->
        <tr><td style="background:#f0f0f0;padding:16px 40px;text-align:center;">
          <p style="color:#aaa;font-size:12px;margin:0;">
            © 2026 Roadside Assistance | Hubli, Karnataka
          </p>
        </td></tr>

      </table>
    </td></tr>
  </table>
</body>
</html>"""

            user_msg = EmailMultiAlternatives(
                subject=user_subject,
                body=user_plain,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[email],
            )
            user_msg.attach_alternative(user_html, "text/html")
            user_msg.send()

            print(f"--- ✅ Support confirmation email sent to {email} ---")
            messages.success(request, "Message sent! A confirmation has been emailed to you.")

        except Exception as e:
            print(f"Error sending email: {e}")
            messages.error(request, "Failed to send message. Please try again later.")

    return redirect(f"{reverse('home')}#contact-us")
