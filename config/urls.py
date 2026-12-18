from django.contrib import admin
from django.urls import path, include
from pharmacy import views

urlpatterns = [
    path("admin/", admin.site.urls),

    # Login selection page
    path("", views.login_portal, name="login_portal"),

    # Separate login pages
    path("owner-login/", views.owner_login, name="owner_login"),
    path("customer-login/", views.customer_login, name="customer_login"),

    # Owner dashboard
    path("dashboard/", views.dashboard, name="dashboard"),

    # Django authentication and logout
    path("accounts/login/", views.login_portal),
    path("accounts/", include("django.contrib.auth.urls")),

    # Pharmacy application
    path("medicines/", include("pharmacy.urls")),
]