from django.contrib import admin
from .models import Medicine, Sale, SaleItem
admin.site.register(Medicine)
admin.site.register(Sale)
admin.site.register(SaleItem)
