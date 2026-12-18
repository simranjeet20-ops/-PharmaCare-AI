from django.urls import path
from . import views

urlpatterns = [
    path("", views.medicine_list, name="medicine_list"),
    path("add/", views.medicine_add, name="medicine_add"),
    path("<int:pk>/edit/", views.medicine_edit, name="medicine_edit"),
    path("<int:pk>/delete/", views.medicine_delete, name="medicine_delete"),

    path("billing/", views.billing, name="billing"),
    path("sales/", views.sales, name="sales"),
    path("forecast/", views.forecast, name="forecast"),
    path("sales/<int:pk>/pdf/", views.invoice_pdf, name="invoice_pdf"),

    path("register/", views.customer_register, name="customer_register"),
    path("customer/", views.customer_dashboard, name="customer_dashboard"),

    path("cart/", views.customer_cart, name="customer_cart"),
    path("cart/add/<int:pk>/", views.customer_add_to_cart, name="customer_add_to_cart"),
    path("cart/update/<int:pk>/", views.customer_update_cart, name="customer_update_cart"),
    path("cart/remove/<int:pk>/", views.customer_remove_from_cart, name="customer_remove_from_cart"),

    path("checkout/", views.customer_checkout, name="customer_checkout"),
    path("orders/", views.customer_orders, name="customer_orders"),
    path("manage-orders/", views.owner_orders, name="owner_orders"),
]