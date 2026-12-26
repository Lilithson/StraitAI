from django import forms

from .models import LearningOutcome


class LearningOutcomeForm(forms.ModelForm):
    class Meta:
        model = LearningOutcome
        fields = ("number", "description")
        labels = {"number": "Outcome number"}
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def clean_number(self):
        number = self.cleaned_data["number"]
        outcomes = self.instance.offering.learning_outcomes.filter(number=number)
        if outcomes.exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This outcome number is already used in this offering.")
        return number
