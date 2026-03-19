from django import forms
from .models import Election, Candidacy
from apps.politician.models import Politician


class ElectionForm(forms.ModelForm):
    class Meta:
        model = Election
        fields = ["name", "country", "election_type", "date", "description"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 3}),
        }


class CandidacyForm(forms.ModelForm):
    class Meta:
        model = Candidacy
        fields = ["politician", "result"]

    def __init__(self, *args, election=None, **kwargs):
        super().__init__(*args, **kwargs)
        if election:
            existing = election.candidacies.values_list("politician_id", flat=True)
            self.fields["politician"].queryset = Politician.objects.exclude(id__in=existing)
