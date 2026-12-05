from django import forms
from django.db.models import Q
from django.contrib.auth.models import User

from .models import To_do, Project, Team


class ProjectSelect(forms.Select):
    """Додає до option ID команди проєкту для синхронізації полів у браузері."""

    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(
            name, value, label, selected, index, subindex=subindex, attrs=attrs
        )
        raw_value = getattr(value, "value", value)
        if raw_value not in (None, ""):
            project = self.choices.queryset.filter(pk=raw_value).only("team_id").first()
            if project and project.team_id:
                option["attrs"]["data-team-id"] = str(project.team_id)
        return option


class TaskForm(forms.ModelForm):
    # Команда обов'язкова; проєкт і виконавці необов'язкові.
    team = forms.ModelChoiceField(
        queryset=Team.objects.none(),
        label="Команда",
        empty_label="Оберіть команду",
        widget=forms.Select(),
    )

    class Meta:
        model = To_do
        fields = [
            "team", "title", "description", "status", "priority",
            "project", "executors", "due_date", "attachments",
        ]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Введіть назву завдання"}),
            "description": forms.Textarea(attrs={"placeholder": "Опишіть завдання"}),
            "status": forms.Select(),
            "priority": forms.Select(),
            "project": ProjectSelect(),
            "executors": forms.CheckboxSelectMultiple(),
            "due_date": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)

        self.fields["project"].required = False
        self.fields["executors"].required = False

        selected_team_id = (
            self.data.get("team")
            or self.initial.get("team")
            or getattr(self.instance, "team_id", None)
        )

        if not (user and user.is_authenticated):
            self.fields["team"].queryset = Team.objects.none()
            self.fields["project"].queryset = Project.objects.none()
            self.fields["executors"].queryset = User.objects.none()
            return

        # У командах можна працювати власнику або доданому учаснику.
        available_teams = Team.objects.filter(
            Q(owner=user) | Q(members__user=user)
        ).distinct().order_by("name")
        self.fields["team"].queryset = available_teams

        # Список проєктів містить лише проєкти доступних команд.
        # Відповідність обраній команді додатково контролюється clean().
        self.fields["project"].queryset = Project.objects.filter(
            team__in=available_teams
        ).select_related("team").order_by("name")

        selected_team = (
            available_teams.filter(pk=selected_team_id).first()
            if selected_team_id else None
        )

        self.fields["executors"].queryset = self._team_users(selected_team)

        if self.instance.pk and self.instance.team_id:
            self.initial.setdefault("team", self.instance.team_id)

    @staticmethod
    def _team_users(team):
        if not team:
            return User.objects.none()

        # Власник також є учасником команди; додаємо його окремо як
        # сумісність зі старими командами, де запис TeamMember міг бути відсутній.
        return User.objects.filter(
            Q(team_memberships__team=team) | Q(pk=team.owner_id),
            is_active=True,
        ).distinct().order_by("username")

    def _post_clean(self):
        # Перед Model.clean() передаємо команду, вибрану у формі.
        if self.cleaned_data.get("team"):
            self.instance.team = self.cleaned_data["team"]
        super()._post_clean()

    def clean(self):
        cleaned_data = super().clean()
        team = cleaned_data.get("team")
        project = cleaned_data.get("project")
        executors = cleaned_data.get("executors")

        if project and (not team or project.team_id != team.pk):
            self.add_error(
                "project",
                "Команда завдання має збігатися з командою вибраного проєкту.",
            )

        if executors is not None:
            allowed_ids = set(self._team_users(team).values_list("pk", flat=True))
            if any(person.pk not in allowed_ids for person in executors):
                self.add_error(
                    "executors",
                    "Можна призначати лише активних учасників команди завдання.",
                )

        return cleaned_data


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ["team", "name", "description", "status", "start_date", "end_date"]
        widgets = {
            "team": forms.Select(),
            "name": forms.TextInput(attrs={"placeholder": "Назва проєкту"}),
            "description": forms.Textarea(attrs={"placeholder": "Короткий опис проєкту"}),
            "status": forms.Select(),
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)
        self.fields["team"].required = False

        if user and user.is_authenticated:
            # Можна прив'язати власну команду або команду, до якої користувача
            # запросили. Чужі команди, де користувач не є учасником, недоступні.
            self.fields["team"].queryset = Team.objects.filter(
                Q(owner=user) | Q(members__user=user)
            ).distinct().order_by("name")
        else:
            self.fields["team"].queryset = Team.objects.none()

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get("start_date")
        end_date = cleaned_data.get("end_date")

        if start_date and end_date and end_date < start_date:
            self.add_error(
                "end_date",
                "Дата завершення не може бути раніше дати початку.",
            )
        return cleaned_data


class TeamForm(forms.ModelForm):
    class Meta:
        model = Team
        fields = ["name", "description"]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Назва команди"}),
            "description": forms.Textarea(attrs={"placeholder": "Опис команди"}),
        }
