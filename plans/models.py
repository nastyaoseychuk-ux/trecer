
from django.db import models
from django.utils import timezone
from django.core.exceptions import ValidationError
from datetime import timedelta
import uuid


class Team(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    owner = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='owned_teams')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class TeamMember(models.Model):
    ROLE_CHOICES = [
        ('admin', 'Адміністратор'),
        ('member', 'Учасник'),
    ]

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='members')
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='team_memberships')
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='member')
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['team', 'user'], name='unique_team_member')
        ]

    def __str__(self):
        return f'{self.user.username} - {self.team.name}'


def invite_expiration():
    return timezone.now() + timedelta(minutes=5)


class TeamInvite(models.Model):
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='invites')
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_by = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='created_team_invites')
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(default=invite_expiration)
    accepted_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    def is_valid(self):
        return self.accepted_at is None and self.revoked_at is None and timezone.now() < self.expires_at

    def __str__(self):
        return f'Запрошення до {self.team.name}'


class Project(models.Model):
    STATUS_CHOICES = [
        ('planning', 'Планування'),
        ('active', 'Активний'),
        ('completed', 'Завершений'),
    ]

    team = models.ForeignKey(
        Team,
        on_delete=models.SET_NULL,
        related_name='projects',
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='planning')
    created_by = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='created_projects')
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class To_do(models.Model):
    STATUS_CHOICES = [
        ('pending', 'До виконання'),
        ('in_progress', 'У процесі'),
        ('completed', 'Виконано'),
    ]

    PRIORITY_CHOICES = [
        ('low', 'Низький'),
        ('medium', 'Середній'),
        ('high', 'Високий'),
    ]

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='tasks')
    title = models.CharField(max_length=100)
    description = models.TextField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='medium')
    author = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='tasks')
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='tasks', null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    attachments = models.FileField(upload_to='attachments/', null=True, blank=True)
    executors = models.ManyToManyField('auth.User', related_name='assigned_tasks', blank=True)

    def clean(self):
        if self.project and self.project.team_id != self.team_id:
            raise ValidationError('Проєкт має належати цій самій команді.')

    def __str__(self):
        return self.title

    class Meta:
        ordering = ['-updated_at', '-created_at']


class Comment(models.Model):
    task = models.ForeignKey(To_do, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='comments')
    content = models.TextField()
    attachments = models.FileField(upload_to='comment_attachments/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Comment on {self.task.title}'
