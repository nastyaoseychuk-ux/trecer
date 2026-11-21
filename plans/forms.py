
from django import forms
from django.db.models import Q
from django.contrib.auth.models import User
from .models import To_do, Project


class TaskForm(forms.ModelForm):
    class Meta:
        model = To_do
        fields = [
            'title',
            'description',
            'status',
            'priority',
            'project',
            'executors',
            'due_date',
            'attachments'
        ]

        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'Введіть назву завдання'}),
            'description': forms.Textarea(attrs={'placeholder': 'Опишіть завдання'}),
            'status': forms.Select(),
            'priority': forms.Select(),
            'project': forms.Select(),
            'executors': forms.SelectMultiple(),
            'due_date': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)

        self.fields['project'].required = False
        self.fields['executors'].required = False

        if user and user.is_authenticated:
            self.fields['project'].queryset = Project.objects.filter(
                Q(team__owner=user) | Q(team__members__user=user)
            ).distinct()
        else:
            self.fields['project'].queryset = Project.objects.none()

        self.fields['executors'].queryset = User.objects.none()

        project_id = self.data.get('project') or self.initial.get('project')

        if not project_id and self.instance.pk and self.instance.project:
            project_id = self.instance.project_id

        if project_id and user:
            project = self.fields['project'].queryset.filter(
                pk=project_id
            ).first()

            if project:
                self.fields['executors'].queryset = User.objects.filter(
                    team_memberships__team=project.team
                ).distinct()
