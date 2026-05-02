#!/usr/bin/env python
"""Simple script to test the Django application and start server."""

import os
import sys
import subprocess
import time

def main():
    print("=" * 60)
    print("Roadside Assistance - Starting Server")
    print("=" * 60)
    print()
    
    # Check if virtual environment is active
    if sys.prefix == sys.base_prefix:
        print("WARNING: Virtual environment not detected!")
        print("It's recommended to use the virtual environment.")
        print()
    
    # Install dependencies if needed
    print("Checking dependencies...")
    try:
        import django
        print(f"✓ Django {django.get_version()} is installed")
    except ImportError:
        print("Installing dependencies...")
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], check=True)
    
    try:
        import googlemaps
        print("✓ googlemaps is installed")
    except ImportError:
        print("Installing googlemaps...")
        subprocess.run([sys.executable, "-m", "pip", "install", "googlemaps==4.10.0"], check=True)
    
    print()
    print("✓ All dependencies are installed!")
    print()
    
    # Run database migrations (just in case)
    print("Running database migrations...")
    subprocess.run([sys.executable, "manage.py", "migrate"], check=True)
    print("✓ Database migrations complete!")
    print()
    
    # Start the server
    print("Starting Django development server...")
    print("Server will be available at: http://127.0.0.1:8000/")
    print("Route Planner: http://127.0.0.1:8000/route/")
    print()
    print("Press Ctrl+C to stop the server")
    print("=" * 60)
    print()
    
    try:
        subprocess.run([sys.executable, "manage.py", "runserver", "127.0.0.1:8000"])
    except KeyboardInterrupt:
        print()
        print("Server stopped.")

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    main()