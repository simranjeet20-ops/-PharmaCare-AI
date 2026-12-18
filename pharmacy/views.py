
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape
import base64
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction
from django.db.models import Sum
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.http import HttpResponse

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
)

from .models import (
    Medicine, Sale, SaleItem,
    CustomerOrder, CustomerOrderItem
)
from .forms import MedicineForm


# Owner-only access protection
staff_required = user_passes_test(
    lambda user: user.is_staff,
    login_url="customer_dashboard"
)
def login_portal(request):
    if request.user.is_authenticated:
        if request.user.is_staff:
            return redirect("dashboard")
        return redirect("customer_dashboard")

    return render(request, "registration/login.html")


def owner_login(request):
    if request.user.is_authenticated:
        if request.user.is_staff:
            return redirect("dashboard")
        return redirect("customer_dashboard")

    error = ""

    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None and user.is_staff:
            login(request, user)
            return redirect("dashboard")

        error = "Invalid owner username or password."

    return render(
        request,
        "registration/owner_login.html",
        {"error": error}
    )

def customer_login(request):
    if request.user.is_authenticated:
        if request.user.is_staff:
            return redirect("dashboard")
        return redirect("customer_dashboard")

    error = ""

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        user = authenticate(
            request,
            username=username,
            password=password
        )

        # Temporary debugging (password is never printed)
        print(
            "CUSTOMER LOGIN DEBUG:",
            repr(username),
            "AUTHENTICATED:", user is not None,
            "IS_STAFF:", getattr(user, "is_staff", None)
        )

        if user is not None and not user.is_staff:
            login(request, user)
            return redirect("customer_dashboard")

        error = "Invalid customer username or password."

    return render(
        request,
        "registration/customer_login.html",
        {"error": error}
    )

@login_required
def dashboard(request):
    if not request.user.is_staff:
        return redirect("customer_dashboard")

    today = timezone.localdate()
    medicines = Medicine.objects.all()

    sales_today = Sale.objects.filter(
        created_at__date=today
    ).aggregate(v=Sum("total"))["v"] or Decimal("0")

    expired_items = medicines.filter(
        expiry_date__lt=today
    ).order_by("expiry_date")

    expiring_items = medicines.filter(
        expiry_date__gte=today,
        expiry_date__lte=today + timedelta(days=30)
    ).order_by("expiry_date")

    # 1. Sales Trend Graph - Last 7 Days
    sales_labels = []
    sales_values = []

    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        amount = Sale.objects.filter(
            created_at__date=day
        ).aggregate(v=Sum("total"))["v"] or Decimal("0")

        sales_labels.append(day.strftime("%d %b"))
        sales_values.append(float(amount))

    plt.figure(figsize=(8, 3.5))
    plt.plot(
        sales_labels,
        sales_values,
        marker="o",
        linewidth=2
    )
    plt.title("Sales Trend - Last 7 Days")
    plt.xlabel("Date")
    plt.ylabel("Sales (Rs.)")
    plt.grid(True, alpha=0.3)
    plt.tight_layout()

    sales_buffer = BytesIO()
    plt.savefig(sales_buffer, format="png", dpi=120)
    plt.close()
    sales_graph = base64.b64encode(
        sales_buffer.getvalue()
    ).decode("utf-8")
    sales_buffer.close()

    # 2. Medicine Stock Graph - Top 10 Medicines
    stock_medicines = medicines.order_by("-quantity")[:10]
    stock_labels = [m.name for m in stock_medicines]
    stock_values = [m.quantity for m in stock_medicines]

    plt.figure(figsize=(8, 3.5))
    plt.bar(stock_labels, stock_values)
    plt.title("Medicine Stock Overview")
    plt.xlabel("Medicine")
    plt.ylabel("Available Quantity")
    plt.xticks(rotation=25, ha="right")
    plt.tight_layout()

    stock_buffer = BytesIO()
    plt.savefig(stock_buffer, format="png", dpi=120)
    plt.close()
    stock_graph = base64.b64encode(
        stock_buffer.getvalue()
    ).decode("utf-8")
    stock_buffer.close()

    # 3. Order Status Graph
    status_labels = ["Pending", "Accepted", "Packed", "Delivered"]
    status_values = [
        CustomerOrder.objects.filter(status=status).count()
        for status in status_labels
    ]

    plt.figure(figsize=(6, 4))
    if sum(status_values) > 0:
        plt.pie(
            status_values,
            labels=status_labels,
            autopct="%1.1f%%",
            startangle=90
        )
        plt.title("Customer Order Status")
    else:
        plt.text(0.5, 0.5, "No customer orders yet",
                 ha="center", va="center")
        plt.title("Customer Order Status")
    plt.tight_layout()

    order_buffer = BytesIO()
    plt.savefig(order_buffer, format="png", dpi=120)
    plt.close()
    order_graph = base64.b64encode(
        order_buffer.getvalue()
    ).decode("utf-8")
    order_buffer.close()

    context = {
        "medicine_count": medicines.count(),
        "sales_today": sales_today,
        "low_stock": medicines.filter(quantity__lte=10).count(),
        "near_expiry": expiring_items.count(),
        "expired_count": expired_items.count(),
        "expired_items": expired_items,
        "expiring_items": expiring_items,
        "recent_sales": Sale.objects.order_by("-created_at")[:5],
        "low_items": medicines.filter(quantity__lte=10)[:5],

        # Matplotlib graphs
        "sales_graph": sales_graph,
        "stock_graph": stock_graph,
        "order_graph": order_graph,
    }

    return render(request, "pharmacy/dashboard.html", context)

@login_required
@staff_required
def medicine_list(request):
    q = request.GET.get("q", "").strip()
    medicines = Medicine.objects.all().order_by("name")

    if q:
        medicines = (
            medicines.filter(name__icontains=q)
            | medicines.filter(category__icontains=q)
        )

    return render(
        request,
        "pharmacy/medicine_list.html",
        {"medicines": medicines, "q": q}
    )


@login_required
@staff_required
def medicine_add(request):
    form = MedicineForm(request.POST or None)

    if form.is_valid():
        form.save()
        messages.success(request, "Medicine added successfully.")
        return redirect("medicine_list")

    return render(
        request,
        "pharmacy/medicine_form.html",
        {"form": form, "heading": "Add Medicine"}
    )


@login_required
@staff_required
def medicine_edit(request, pk):
    obj = get_object_or_404(Medicine, pk=pk)
    form = MedicineForm(request.POST or None, instance=obj)

    if form.is_valid():
        form.save()
        messages.success(request, "Medicine updated.")
        return redirect("medicine_list")

    return render(
        request,
        "pharmacy/medicine_form.html",
        {"form": form, "heading": "Edit Medicine"}
    )


@login_required
@staff_required
def medicine_delete(request, pk):
    obj = get_object_or_404(Medicine, pk=pk)

    if request.method == "POST":
        obj.delete()
        messages.success(request, "Medicine deleted.")
        return redirect("medicine_list")

    return render(
        request,
        "pharmacy/confirm_delete.html",
        {"object": obj}
    )


@login_required
@staff_required
def billing(request):
    medicines = Medicine.objects.filter(
        quantity__gt=0,
        expiry_date__gte=timezone.localdate()
    ).order_by("name")

    if request.method == "POST":
        ids = request.POST.getlist("medicine")
        qtys = request.POST.getlist("quantity")
        customer = (
            request.POST.get("customer_name", "Walk-in Customer").strip()
            or "Walk-in Customer"
        )

        try:
            with transaction.atomic():
                sale = Sale.objects.create(customer_name=customer)
                total = Decimal("0")

                for mid, qty_text in zip(ids, qtys):
                    qty = int(qty_text)

                    med = Medicine.objects.select_for_update().get(
                        pk=int(mid)
                    )

                    if (
                        qty <= 0
                        or qty > med.quantity
                        or med.expiry_date < timezone.localdate()
                    ):
                        raise ValueError(
                            f"Invalid quantity or expired medicine: {med.name}. "
                            f"Available: {med.quantity}"
                        )

                    line = med.selling_price * qty

                    SaleItem.objects.create(
                        sale=sale,
                        medicine=med,
                        quantity=qty,
                        unit_price=med.selling_price,
                        line_total=line
                    )

                    med.quantity -= qty
                    med.save(update_fields=["quantity"])
                    total += line

                if total <= 0:
                    raise ValueError(
                        "Add at least one medicine with a valid quantity."
                    )

                sale.total = total
                sale.save(update_fields=["total"])

            return redirect("sales")

        except (ValueError, Medicine.DoesNotExist) as exc:
            messages.error(request, str(exc))

    return render(
        request,
        "pharmacy/billing.html",
        {"medicines": medicines}
    )


@login_required
@staff_required
def sales(request):
    return render(
        request,
        "pharmacy/sales.html",
        {"sales": Sale.objects.order_by("-created_at")[:100]}
    )


@login_required
@staff_required
def invoice_pdf(request, pk):
    sale = get_object_or_404(
        Sale.objects.prefetch_related("items__medicine"),
        pk=pk
    )

    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40,
        title=f"PharmaCare Invoice #{sale.pk}"
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "InvoiceTitle",
        parent=styles["Title"],
        alignment=TA_CENTER,
        textColor=colors.HexColor("#4338CA"),
        fontSize=22,
        spaceAfter=10
    )

    normal = styles["BodyText"]
    elements = []

    elements.append(Paragraph("PharmaCare AI", title_style))
    elements.append(Paragraph(
        "Pharmacy Management System",
        ParagraphStyle(
            "Subtitle",
            parent=normal,
            alignment=TA_CENTER
        )
    ))
    elements.append(Spacer(1, 25))

    elements.append(Paragraph(
        f"<b>Invoice Number:</b> #{sale.pk}", normal
    ))
    elements.append(Paragraph(
        f"<b>Customer Name:</b> {escape(sale.customer_name)}", normal
    ))
    elements.append(Paragraph(
        f"<b>Date:</b> {sale.created_at.strftime('%d %b %Y, %I:%M %p')}",
        normal
    ))
    elements.append(Spacer(1, 20))

    data = [["Medicine", "Quantity", "Unit Price", "Amount"]]

    for item in sale.items.all():
        data.append([
            Paragraph(escape(item.medicine.name), normal),
            str(item.quantity),
            f"Rs. {item.unit_price}",
            f"Rs. {item.line_total}"
        ])

    data.append(["", "", "Grand Total", f"Rs. {sale.total}"])

    table = Table(
        data,
        colWidths=[230, 65, 100, 100],
        repeatRows=1
    )

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4338CA")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("PADDING", (0, 0), (-1, -1), 9),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#EDEBFF")),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("ALIGN", (1, 1), (-1, -1), "CENTER"),
    ]))

    elements.append(table)
    elements.append(Spacer(1, 30))
    elements.append(Paragraph(
        "Thank you for choosing PharmaCare AI!",
        ParagraphStyle(
            "Footer",
            parent=normal,
            alignment=TA_CENTER
        )
    ))

    doc.build(elements)

    pdf = buffer.getvalue()
    buffer.close()

    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = (
        f'attachment; filename="PharmaCare_Invoice_{sale.pk}.pdf"'
    )

    return response


@login_required
@staff_required
def forecast(request):
    results = []

    for med in Medicine.objects.all():
        rows = SaleItem.objects.filter(
            medicine=med,
            sale__created_at__gte=timezone.now() - timedelta(days=30)
        )

        sold = rows.aggregate(
            total=Sum("quantity")
        )["total"] or 0

        daily_avg = sold / 30
        suggested = max(0, round(daily_avg * 14 - med.quantity))

        results.append({
            "medicine": med,
            "sold": sold,
            "daily_avg": round(daily_avg, 2),
            "suggested": suggested
        })

    return render(
        request,
        "pharmacy/forecast.html",
        {"results": results}
    )


def customer_register(request):
    if request.user.is_authenticated:
        if request.user.is_staff:
            return redirect("dashboard")
        return redirect("customer_dashboard")

    form = UserCreationForm(request.POST or None)

    if form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("customer_dashboard")

    return render(
        request,
        "pharmacy/customer_register.html",
        {"form": form}
    )


@login_required
def customer_dashboard(request):
    if request.user.is_staff:
        return redirect("dashboard")

    q = request.GET.get("q", "").strip()

    medicines = Medicine.objects.filter(
        quantity__gt=0,
        expiry_date__gte=timezone.localdate()
    ).order_by("name")

    if q:
        medicines = (
            medicines.filter(name__icontains=q)
            | medicines.filter(category__icontains=q)
            | medicines.filter(company__icontains=q)
        )

    return render(
        request,
        "pharmacy/customer_dashboard.html",
        {
            "medicines": medicines,
            "q": q
        }
    )


def customer_add_to_cart(request, pk):
    if not request.user.is_authenticated:
        return redirect("login")

    if request.user.is_staff:
        return redirect("dashboard")

    if request.method != "POST":
        return redirect("customer_dashboard")

    medicine = get_object_or_404(
        Medicine,
        pk=pk,
        quantity__gt=0,
        expiry_date__gte=timezone.localdate()
    )

    try:
        quantity = int(request.POST.get("quantity", 1))

        if quantity < 1:
            raise ValueError

    except ValueError:
        messages.error(request, "Please enter a valid quantity.")
        return redirect("customer_dashboard")

    cart = request.session.get("cart", {})
    key = str(medicine.pk)
    new_quantity = int(cart.get(key, 0)) + quantity

    if new_quantity > medicine.quantity:
        messages.error(request, "Not enough stock available.")
        return redirect("customer_dashboard")

    cart[key] = new_quantity
    request.session["cart"] = cart
    request.session.modified = True

    messages.success(
        request,
        f"{medicine.name} added to cart."
    )

    return redirect("customer_cart")


@login_required
def customer_cart(request):
    if request.user.is_staff:
        return redirect("dashboard")

    cart = request.session.get("cart", {})
    cart_items = []
    total = Decimal("0.00")

    for medicine_id, quantity in list(cart.items()):
        medicine = Medicine.objects.filter(
            pk=medicine_id,
            quantity__gt=0,
            expiry_date__gte=timezone.localdate()
        ).first()

        if medicine is None:
            cart.pop(medicine_id, None)
            continue

        quantity = int(quantity)
        line_total = medicine.selling_price * quantity
        total += line_total

        cart_items.append({
            "medicine": medicine,
            "quantity": quantity,
            "line_total": line_total,
        })

    request.session["cart"] = cart
    request.session.modified = True

    return render(
        request,
        "pharmacy/customer_cart.html",
        {
            "cart_items": cart_items,
            "total": total
        }
    )


@login_required
def customer_update_cart(request, pk):
    if request.user.is_staff:
        return redirect("dashboard")

    if request.method != "POST":
        return redirect("customer_cart")

    cart = request.session.get("cart", {})
    key = str(pk)

    try:
        quantity = int(request.POST.get("quantity", 1))
        medicine = get_object_or_404(Medicine, pk=pk)

        if quantity <= 0:
            cart.pop(key, None)
            messages.success(request, "Item removed from cart.")

        elif quantity > medicine.quantity:
            messages.error(request, "Not enough stock available.")

        else:
            cart[key] = quantity
            messages.success(request, "Cart updated.")

    except ValueError:
        messages.error(request, "Please enter a valid quantity.")

    request.session["cart"] = cart
    request.session.modified = True

    return redirect("customer_cart")


@login_required
def customer_remove_from_cart(request, pk):
    if request.user.is_staff:
        return redirect("dashboard")

    if request.method == "POST":
        cart = request.session.get("cart", {})
        cart.pop(str(pk), None)

        request.session["cart"] = cart
        request.session.modified = True

        messages.success(request, "Item removed from cart.")

    return redirect("customer_cart")


@login_required
def customer_checkout(request):
    if request.user.is_staff:
        return redirect("dashboard")

    if request.method != "POST":
        return redirect("customer_cart")

    cart = request.session.get("cart", {})

    if not cart:
        messages.error(request, "Your cart is empty.")
        return redirect("customer_cart")

    # Get and validate delivery address
    delivery_address = request.POST.get(
        "delivery_address", ""
    ).strip()

    if not delivery_address:
        messages.error(
            request,
            "Please enter your delivery address."
        )
        return redirect("customer_cart")

    try:
        with transaction.atomic():
            order_items = []
            total = Decimal("0.00")

            # Validate medicines and calculate total
            for medicine_id, quantity in cart.items():
                medicine = Medicine.objects.select_for_update().get(
                    pk=medicine_id
                )

                quantity = int(quantity)

                if quantity < 1:
                    raise ValueError("Invalid item quantity.")

                if medicine.expiry_date < timezone.localdate():
                    raise ValueError(
                        f"{medicine.name} has expired."
                    )

                if medicine.quantity < quantity:
                    raise ValueError(
                        f"Not enough stock for {medicine.name}."
                    )

                line_total = medicine.selling_price * quantity
                total += line_total

                order_items.append(
                    (medicine, quantity, line_total)
                )

            # Create customer order with delivery address
            order = CustomerOrder.objects.create(
                customer=request.user,
                total=total,
                payment_method="Cash on Delivery",
                delivery_address=delivery_address,
                status="Pending",
            )

            # Create sales record
            sale = Sale.objects.create(
                customer_name=request.user.username,
                total=total,
            )

            # Save order items and reduce stock
            for medicine, quantity, line_total in order_items:
                CustomerOrderItem.objects.create(
                    order=order,
                    medicine=medicine,
                    quantity=quantity,
                    unit_price=medicine.selling_price,
                    line_total=line_total,
                )

                SaleItem.objects.create(
                    sale=sale,
                    medicine=medicine,
                    quantity=quantity,
                    unit_price=medicine.selling_price,
                    line_total=line_total,
                )

                medicine.quantity -= quantity
                medicine.save(update_fields=["quantity"])

    except (ValueError, Medicine.DoesNotExist) as error:
        messages.error(request, str(error))
        return redirect("customer_cart")

    # Clear cart after successful order
    request.session["cart"] = {}
    request.session.modified = True

    messages.success(
        request,
        f"Order #{order.pk} placed successfully!"
    )

    return redirect("customer_orders")



@login_required
def customer_orders(request):
    if request.user.is_staff:
        return redirect("dashboard")

    orders = CustomerOrder.objects.filter(
        customer=request.user
    ).prefetch_related(
        "items__medicine"
    ).order_by("-created_at")

    return render(
        request,
        "pharmacy/customer_orders.html",
        {"orders": orders}
    )

@login_required
@staff_required
def owner_orders(request):
    if request.method == "POST":
        order_id = request.POST.get("order_id")
        new_status = request.POST.get("status")

        order = get_object_or_404(
            CustomerOrder,
            pk=order_id
        )

        allowed_transitions = {
            "Pending": "Accepted",
            "Accepted": "Packed",
            "Packed": "Delivered",
        }

        expected_status = allowed_transitions.get(order.status)

        if new_status == expected_status:
            order.status = new_status
            order.save(update_fields=["status"])

            messages.success(
                request,
                f"Order #{order.pk} updated to {new_status}."
            )
        else:
            messages.error(
                request,
                "Invalid order status update."
            )

        return redirect("owner_orders")

    orders = CustomerOrder.objects.select_related(
        "customer"
    ).prefetch_related(
        "items__medicine"
    ).order_by("-created_at")

    return render(
        request,
        "pharmacy/owner_orders.html",
        {"orders": orders}
    )
