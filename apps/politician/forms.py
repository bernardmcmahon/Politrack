from django import forms
from .models import Politician


class PoliticianForm(forms.ModelForm):
    class Meta:
        model = Politician
        fields = ["name", "party", "country", "photo", "bio", "website"]
        widgets = {
            "bio": forms.Textarea(attrs={"rows": 4}),
        }
