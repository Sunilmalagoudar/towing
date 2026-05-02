# Roadside Assistance System

A full-stack real-time roadside assistance application with Admin, Driver, and User workflows.

## Features

- **User Portal:** Public form for submitting breakdown requests, real-time status tracking with a dynamic progress bar, and a service rating/feedback system.
- **Admin Panel:** Dashboard for managing bookings, direct driver assignment, custom driver CRUD (Create, Read, Update, Delete), data export to CSV, and detailed performance reports.
- **Driver Panel:** Secure interface for drivers to accept tasks, update status (Accepted, On the way, Completed), and view task history.
- **Notifications:** Automated mock notifications via WhatsApp and Email for booking confirmations and status updates.
- **REST API:** JSON endpoints for programmatic booking creation and status tracking.
- **Real-time Simulation:** Simulated GPS tracking and auto-refreshing status pages.
- **Professional UI:** Responsive design with custom 404 and 500 error pages.

## Tech Stack

- **Backend:** Python, Django
- **Frontend:** HTML5, CSS3 (Bootstrap 5), JavaScript
- **Database:** SQLite (can be migrated to MySQL)

## Getting Started

### Prerequisites

- Python 3.10+
- Virtual environment (`venv`)

### Docker Installation (Recommended)

1. Make sure you have Docker and Docker Compose installed.
2. Build and start the containers:
   ```bash
   docker-compose up --build
   ```
3. The app will be available at `http://localhost:8000`.

### Manual Installation

1. Create a virtual environment:
   ```bash
   python -m venv venv
   ```
2. Activate the virtual environment:
   - Windows: `.\venv\Scripts\activate`
   - Linux/Mac: `source venv/bin/activate`
3. Install dependencies:
   ```bash
   pip install Django
   ```
4. Run migrations:
   ```bash
   python manage.py migrate
   ```
5. Create a superuser:
   ```bash
   python manage.py createsuperuser
   ```
6. Start the development server:
   ```bash
   python manage.py runserver
   ```

## Key API Endpoints

### User & Admin
- `GET /`: Home page (Breakdown request form).
- `GET /track/`: Track booking status.
- `GET /admin-dashboard/`: Admin summary dashboard.
- `GET /admin-reports/`: System performance reports.
- `GET /admin-notifications/`: View WhatsApp/Email notification history.
- `GET /admin-export-csv/`: Export all bookings to CSV.
- `GET /admin-assign/<booking_id>/`: Assign drivers to bookings.
- `GET /admin-driver-list/`: Manage (List/Edit/Delete) all drivers.
- `GET /admin-driver-reg/`: Driver registration form.

### REST API (JSON)
- `GET /api/track/<booking_id>/`: Get live status data for any booking.
- `POST /api/booking/create/`: Create a new breakdown request programmatically.

### Driver
- `GET /driver/login/`: Driver authentication page.
- `GET /driver/dashboard/`: Driver task management.
- `POST /driver/update-status/<booking_id>/`: Update status of an assigned task.

## Default Credentials

- **Admin:** `admin` / `admin123`
- **Driver 1:** `driver1` / `password123`
- **Driver 2:** `driver2` / `password123`
