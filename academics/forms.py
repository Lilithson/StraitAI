from django import forms

from .models import Assessment, AssessmentLOMapping, Grade, LearningOutcome, LOPOMapping


class GradeForm(forms.ModelForm):
    original_score = forms.DecimalField(required=False, widget=forms.HiddenInput)

    class Meta:
        model = Grade
        fields = ("score",)
        help_texts = {"score": "Enter a score from 0 to 100 with up to two decimal places."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.initial["original_score"] = self.instance.score

    def clean(self):
        cleaned = super().clean()
        if "original_score" in cleaned and cleaned["original_score"] != self.instance.score:
            raise forms.ValidationError("Grade changed since you opened this page. Reload before saving.")
        return cleaned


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


class LOPOMappingForm(forms.ModelForm):
    class Meta:
        model = LOPOMapping
        fields = ("learning_outcome", "program_outcome", "weight")
        labels = {"weight": "Contribution weight"}
        help_texts = {"weight": "Enter a whole number from 1 to 5."}

    def __init__(self, *args, offering, **kwargs):
        super().__init__(*args, **kwargs)
        learning_outcome = self.fields["learning_outcome"]
        learning_outcome.queryset = offering.learning_outcomes.all()
        learning_outcome.label_from_instance = lambda lo: f"LO {lo.number} — {lo.description}"
        program_outcome = self.fields["program_outcome"]
        program_outcome.queryset = offering.course.department.program_outcomes.all()
        program_outcome.label_from_instance = lambda po: f"PO {po.number} — {po.wording}"


class AssessmentForm(forms.ModelForm):
    class Meta:
        model = Assessment
        fields = ("title", "weight")
        labels = {"weight": "Assessment weight"}
        help_texts = {"weight": "Enter a positive value up to 100, with up to four decimal places."}

    def clean_title(self):
        title = self.cleaned_data["title"]
        assessments = self.instance.offering.assessments.filter(title=title)
        if assessments.exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This assessment title is already used in this offering.")
        return title


class AssessmentLOMappingForm(forms.ModelForm):
    class Meta:
        model = AssessmentLOMapping
        fields = ("learning_outcome", "weight")
        labels = {"weight": "Mapping weight"}
        help_texts = {"weight": "Enter a positive value up to 100, with up to four decimal places."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["learning_outcome"].queryset = self.instance.assessment.offering.learning_outcomes.all()

    def clean_learning_outcome(self):
        outcome = self.cleaned_data["learning_outcome"]
        mappings = self.instance.assessment.mappings.filter(learning_outcome=outcome)
        if mappings.exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This assessment already maps to this outcome.")
        return outcome
