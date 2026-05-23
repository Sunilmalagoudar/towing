from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('contact/', views.contact_team, name='contact_team'),
    path('track/', views.track_status, name='track_status'),
    path('submit-rating/<str:booking_id>/', views.submit_rating, name='submit_rating'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('admin-reports/', views.admin_reports, name='admin_reports'),
    path('admin-notifications/', views.admin_notification_logs, name='admin_notification_logs'),
    path('admin-export-csv/', views.export_bookings_csv, name='export_bookings_csv'),
    path('admin-assign/<int:booking_id>/', views.admin_assign_driver, name='admin_assign_driver'),
    path('admin-driver-list/', views.admin_driver_list, name='admin_driver_list'),
    path('admin-driver-reg/', views.admin_driver_registration, name='admin_driver_registration'),
    path('admin-driver-edit/<int:driver_id>/', views.admin_driver_edit, name='admin_driver_edit'),
    path('admin-driver-delete/<int:driver_id>/', views.admin_driver_delete, name='admin_driver_delete'),
    
    path('admin-serviceman-list/', views.admin_serviceman_list, name='admin_serviceman_list'),
    path('admin-serviceman-reg/', views.admin_serviceman_registration, name='admin_serviceman_registration'),
    path('admin-serviceman-edit/<int:serviceman_id>/', views.admin_serviceman_edit, name='admin_serviceman_edit'),
    path('admin-serviceman-delete/<int:serviceman_id>/', views.admin_serviceman_delete, name='admin_serviceman_delete'),

    path('api/track/<str:booking_id>/', views.api_track_status, name='api_track_status'),
    path('api/driver/update-location/', views.api_update_driver_location, name='api_update_driver_location'),
    path('api/booking/create/', views.api_create_booking, name='api_create_booking'),
    path('driver/login/', views.driver_login, name='driver_login'),
    path('driver/dashboard/', views.driver_dashboard, name='driver_dashboard'),
    path('driver/update-status/<int:booking_id>/', views.update_task_status, name='update_task_status'),
    path('logout/', views.logout_view, name='logout'),
]
