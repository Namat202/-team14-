from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError
from django.db.models import Q

from .models import (
    Conference, ReviewerAssignment, User, EvaluationCriteria,
    CriteriaAssignment, Presentation
)


class EmailLoginForm(AuthenticationForm):
    username = forms.CharField(widget=forms.TextInput(attrs={
        'class': 'form-input',
        'placeholder': 'user@ac.sce.ac.il'
    }))
    password = forms.CharField(widget=forms.PasswordInput(attrs={
        'class': 'form-input',
        'placeholder': 'Enter your password',
        'id': 'password-field'
    }))

    def clean_username(self):
        username = (self.cleaned_data.get('username') or '').strip().lower()
        if not username.endswith('@ac.sce.ac.il'):
            raise ValidationError("Access restricted to institutional emails (@ac.sce.ac.il) only.")
        return username



class ConferenceForm(forms.ModelForm):
    reviewers = forms.ModelMultipleChoiceField(
        queryset=User.objects.filter(role='JUDGE', is_available=True).order_by('first_name', 'last_name', 'email'),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Select Judges for this Conference"
    )

    class Meta:
        model = Conference
        fields = ['name', 'description', 'presenter_name', 'start_date', 'end_date', 'submission_deadline']
        labels = {'presenter_name': 'Presenter Name'}
        widgets = {
            'name': forms.TextInput(attrs={'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg'}),
            'description': forms.Textarea(attrs={'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg', 'rows': 4}),
            'presenter_name': forms.TextInput(attrs={'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg'}),
            'start_date': forms.DateTimeInput(attrs={'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg', 'type': 'datetime-local'}),
            'end_date': forms.DateTimeInput(attrs={'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg', 'type': 'datetime-local'}),
            'submission_deadline': forms.DateTimeInput(attrs={'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg', 'type': 'datetime-local'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        submission_deadline = cleaned_data.get('submission_deadline')

        if start_date and end_date and start_date >= end_date:
            raise ValidationError("End date must be after start date.")

        if submission_deadline and start_date and submission_deadline > start_date:
            raise ValidationError("Submission deadline should be before or equal to start date.")

        return cleaned_data


class ReviewerAssignmentForm(forms.Form):
    reviewers = forms.ModelMultipleChoiceField(
        queryset=User.objects.filter(role='JUDGE'),
        widget=forms.CheckboxSelectMultiple,
        required=False
    )



class CreateJudgeForm(forms.ModelForm):
    full_name = forms.CharField(
        label="Judge Name",
        widget=forms.TextInput(attrs={
            'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg',
            'placeholder': 'e.g., Ahmad Ali'
        })
    )

    conferences = forms.ModelMultipleChoiceField(
        queryset=Conference.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Assign this judge to conferences (optional)"
    )

    class Meta:
        model = User
        fields = ['full_name', 'email', 'expertise', 'is_available', 'conferences']
        labels = {
            'email': 'Email',
            'expertise': 'Expertise',
            'is_available': 'Available for Evaluation',
        }
        widgets = {
            'email': forms.EmailInput(attrs={
                'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg',
                'placeholder': 'judge@ac.sce.ac.il',
                'autocomplete': 'off'
            }),
            'expertise': forms.TextInput(attrs={
                'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg',
                'placeholder': 'e.g., AI, Cyber, Software Engineering'
            }),
            'is_available': forms.CheckboxInput(attrs={
                'class': 'w-5 h-5 text-indigo-600 rounded'
            }),
        }

    def __init__(self, *args, **kwargs):
        organizer = kwargs.pop('organizer', None)
        super().__init__(*args, **kwargs)

        if organizer:
            self.fields['conferences'].queryset = Conference.objects.filter(
                organizer=organizer
            ).order_by('-created_at')

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip().lower()
        if not email.endswith('@ac.sce.ac.il'):
            raise ValidationError("Email must end with @ac.sce.ac.il")
        if User.objects.filter(username=email).exists():
            raise ValidationError("A judge with this email already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)

        email = self.cleaned_data['email'].strip().lower()
        user.username = email
        user.email = email
        user.role = 'JUDGE'

        name = (self.cleaned_data.get('full_name') or '').strip()
        parts = name.split()
        user.first_name = parts[0] if parts else ''
        user.last_name = ' '.join(parts[1:]) if len(parts) > 1 else ''

        user.set_unusable_password()

        if commit:
            user.save()

        return user


class PresentationForm(forms.ModelForm):
    class Meta:
        model = Presentation
        fields = ['title', 'presenter_name', 'required_judges']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg'}),
            'presenter_name': forms.TextInput(attrs={'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg'}),
            'required_judges': forms.NumberInput(attrs={'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg', 'min': 1}),
        }


class EvaluationCriteriaForm(forms.ModelForm):
    class Meta:
        model = EvaluationCriteria
        fields = ['name', 'description', 'max_score', 'conference', 'order', 'is_active']

    def __init__(self, *args, **kwargs):
        organizer = kwargs.pop('organizer', None)
        super().__init__(*args, **kwargs)

        if organizer:
            self.fields['conference'].queryset = Conference.objects.filter(organizer=organizer)



class CriteriaAssignmentForm(forms.ModelForm):
    criteria = forms.ModelMultipleChoiceField(
        queryset=EvaluationCriteria.objects.filter(is_active=True),
        widget=forms.CheckboxSelectMultiple,
        required=True
    )

    class Meta:
        model = CriteriaAssignment
        fields = ['judge', 'criteria']

    def __init__(self, *args, **kwargs):
        conference = kwargs.pop('conference', None)
        super().__init__(*args, **kwargs)

        if conference:
            assigned_reviewers = ReviewerAssignment.objects.filter(conference=conference).values_list('reviewer', flat=True)
            self.fields['judge'].queryset = User.objects.filter(role='JUDGE', id__in=assigned_reviewers)
            self.fields['criteria'].queryset = EvaluationCriteria.objects.filter(
                Q(conference=conference) | Q(conference__isnull=True),
                is_active=True
            )
