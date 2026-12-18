from django import forms
from .models import Medicine

class MedicineForm(forms.ModelForm):
    class Meta:
        model = Medicine
        fields = ["name", "category", "company", "batch_number", "expiry_date",
                  "purchase_price", "selling_price", "quantity", "reorder_level"]
        widgets = {"expiry_date": forms.DateInput(attrs={"type": "date"})}
