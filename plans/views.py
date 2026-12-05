from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseForbidden, HttpResponseBadRequest, HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import (
    ListView,
    DetailView,
    CreateView,
    UpdateView,
    DeleteView,
)

from .forms import TaskForm, TeamForm, ProjectForm
from .models import To_do, Comment, Team, TeamMember, TeamInvite, Project


# ---------------------------------------------------------------------
# ЗАВДАННЯ
# ---------------------------------------------------------------------

class TaskListView(LoginRequiredMixin, ListView):
    model = To_do
    template_name = 'task_list.html'
    context_object_name = 'tasks'
    ordering = ['-created_at']

    def get_queryset(self):
        return To_do.objects.filter(
            Q(author=self.request.user) |
            Q(executors=self.request.user)
        ).distinct()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context['statuses'] = [
            ('pending', 'До виконання'),
            ('in_progress', 'У процесі'),
            ('completed', 'Виконано'),
        ]

        context['pending_count'] = self.object_list.filter(status='pending').count()
        context['in_progress_count'] = self.object_list.filter(status='in_progress').count()
        context['completed_count'] = self.object_list.filter(status='completed').count()

        return context


class TaskDetailView(LoginRequiredMixin, DetailView):
    model = To_do
    template_name = 'task_detail.html'
    context_object_name = 'task'

    def get_queryset(self):
        return To_do.objects.filter(
            Q(author=self.request.user) |
            Q(executors=self.request.user)
        ).distinct()


class AddCommentView(LoginRequiredMixin, CreateView):
    model = Comment
    template_name = 'task_detail.html'
    fields = ['content']

    def form_valid(self, form):
        task = get_object_or_404(
            To_do.objects.filter(
                Q(author=self.request.user) |
                Q(executors=self.request.user)
            ).distinct(),
            pk=self.kwargs['pk'],
        )

        form.instance.author = self.request.user
        form.instance.task = task
        return super().form_valid(form)

    def get_success_url(self):
        return reverse(
            'plans:task_detail',
            kwargs={'pk': self.kwargs['pk']},
        )


class TaskCreateView(LoginRequiredMixin, CreateView):
    model = To_do
    form_class = TaskForm
    template_name = 'task_create.html'
    success_url = reverse_lazy('plans:task_list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.author = self.request.user
        form.instance.team = form.cleaned_data["team"]
        return super().form_valid(form)


class TaskEditView(LoginRequiredMixin, UpdateView):
    model = To_do
    form_class = TaskForm
    template_name = 'task_edit.html'
    success_url = reverse_lazy('plans:task_list')

    def get_queryset(self):
        return To_do.objects.filter(author=self.request.user)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs


class TaskDeleteView(LoginRequiredMixin, DeleteView):
    model = To_do
    template_name = 'task_confirm_delete.html'
    context_object_name = 'task'
    success_url = reverse_lazy('plans:task_list')

    # Видаляти завдання може лише його автор.
    # Учасники команди та облікові записи користувачів не видаляються.
    def get_queryset(self):
        return To_do.objects.filter(author=self.request.user)


class TeamExecutorsView(LoginRequiredMixin, View):
    """Повертає активних учасників лише тієї команди, до якої має доступ користувач."""

    def get(self, request, *args, **kwargs):
        team_id = request.GET.get("team_id")
        if not team_id:
            return JsonResponse({"users": []})

        # Перевірка доступу обов'язкова: не можна запросити учасників довільної команди.
        team = get_object_or_404(
            Team.objects.filter(
                Q(owner=request.user) | Q(members__user=request.user)
            ).distinct(),
            pk=team_id,
        )

        users = User.objects.filter(
            Q(team_memberships__team=team) | Q(pk=team.owner_id),
            is_active=True,
        ).distinct().order_by("username")

        return JsonResponse({
            "users": [
                {
                    "id": person.pk,
                    "username": person.username,
                    "full_name": person.get_full_name(),
                }
                for person in users
            ]
        })


# ---------------------------------------------------------------------
# ДОСТУП ДО КОМАНД
# ---------------------------------------------------------------------

class TeamAccessMixin:
    """Дозволяє доступ власнику команди та її учасникам."""

    def dispatch(self, request, *args, **kwargs):
        self.team = get_object_or_404(Team, pk=kwargs['team_id'])

        if not self.has_team_access():
            return HttpResponseForbidden('У вас немає доступу до цієї команди.')

        return super().dispatch(request, *args, **kwargs)

    def has_team_access(self):
        return (
            self.team.owner_id == self.request.user.id or
            self.team.members.filter(user=self.request.user).exists()
        )


class TeamAdminRequiredMixin(TeamAccessMixin):
    """Доступ до керування учасниками має власник або адмін команди."""

    def has_team_access(self):
        return (
            self.team.owner_id == self.request.user.id or
            self.team.members.filter(
                user=self.request.user,
                role='admin',
            ).exists()
        )


# ---------------------------------------------------------------------
# КОМАНДИ
# ---------------------------------------------------------------------

class TeamListView(LoginRequiredMixin, ListView):
    model = Team
    template_name = 'team_list.html'
    context_object_name = 'teams'

    def get_queryset(self):
        return Team.objects.filter(
            Q(owner=self.request.user) |
            Q(members__user=self.request.user)
        ).distinct().order_by('-created_at')


class TeamCreateView(LoginRequiredMixin, CreateView):
    model = Team
    form_class = TeamForm
    template_name = 'team_create.html'

    def form_valid(self, form):
        with transaction.atomic():
            self.object = form.save(commit=False)
            self.object.owner = self.request.user
            self.object.save()
            form.save_m2m()

            # Власник також записується до учасників команди як адміністратор.
            TeamMember.objects.get_or_create(
                team=self.object,
                user=self.request.user,
                defaults={'role': 'admin'},
            )

        return HttpResponseRedirect(self.get_success_url())

    def get_success_url(self):
        return reverse(
            'plans:team_detail',
            kwargs={'team_id': self.object.pk},
        )


class TeamDetailView(LoginRequiredMixin, TeamAccessMixin, DetailView):
    model = Team
    template_name = 'team_detail.html'
    context_object_name = 'team'
    pk_url_kwarg = 'team_id'

    def get_queryset(self):
        return Team.objects.filter(pk=self.team.pk)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['members'] = self.object.members.select_related('user').all()
        context['can_manage_members'] = (
            self.team.owner_id == self.request.user.id or
            self.team.members.filter(
                user=self.request.user,
                role='admin',
            ).exists()
        )
        return context

class ProjectCreateView(LoginRequiredMixin, CreateView):
    model = Project
    form_class = ProjectForm
    template_name = 'project_create.html'
    success_url = reverse_lazy('plans:task_list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        # Автор проєкту завжди поточний користувач.
        form.instance.created_by = self.request.user
        return super().form_valid(form)

class RemoveTeamMemberView(
    LoginRequiredMixin,
    TeamAdminRequiredMixin,
    View,
):
    http_method_names = ['post']

    def post(self, request, *args, **kwargs):
        member = get_object_or_404(
            TeamMember.objects.select_related('user'),
            pk=self.kwargs['member_id'],
            team=self.team,
        )

        if member.user_id == self.team.owner_id:
            return HttpResponseBadRequest(
                'Не можна видалити власника команди.'
            )

        with transaction.atomic():
            tasks = self.team.tasks.filter(executors=member.user)
            for task in tasks:
                task.executors.remove(member.user)

            member.delete()

        return redirect('plans:team_detail', team_id=self.team.pk)



class TeamInvitesView(LoginRequiredMixin, TeamAccessMixin, View):
    def get(self, request, *args, **kwargs):
        invites = self.team.invites.select_related(
            'created_by'
        ).order_by('-created_at')

        invite_links = []
        for invite in invites:
            link = None
            if invite.is_valid():
                link = request.build_absolute_uri(
                    reverse(
                        'plans:accept_team_invite',
                        kwargs={'token': invite.token},
                    )
                )

            invite_links.append({
                'invite': invite,
                'link': link,
            })

        return render(request, 'team_invites.html', {
            'team': self.team,
            'invite_links': invite_links,
        })

    def post(self, request, *args, **kwargs):
        TeamInvite.objects.create(
            team=self.team,
            created_by=request.user,
        )
        return redirect('plans:team_invites', team_id=self.team.pk)


class RevokeTeamInviteView(LoginRequiredMixin, TeamAccessMixin, View):
    http_method_names = ['post']

    def post(self, request, *args, **kwargs):
        invite = get_object_or_404(
            TeamInvite,
            pk=self.kwargs['invite_id'],
            team=self.team,
        )

        if invite.accepted_at is None and invite.revoked_at is None:
            invite.revoked_at = timezone.now()
            invite.save(update_fields=['revoked_at'])

        return redirect('plans:team_invites', team_id=self.team.pk)


class AcceptTeamInviteView(LoginRequiredMixin, View):
    def get_invite(self):
        return get_object_or_404(
            TeamInvite.objects.select_related('team'),
            token=self.kwargs['token'],
        )

    def get(self, request, *args, **kwargs):
        invite = self.get_invite()
        return render(request, 'invite_accept.html', {
            'invite': invite,
            'valid': invite.is_valid(),
        })

    def post(self, request, *args, **kwargs):
        with transaction.atomic():
            invite = get_object_or_404(
                TeamInvite.objects.select_for_update().select_related('team'),
                token=self.kwargs['token'],
            )

            if not invite.is_valid():
                return render(request, 'invite_accept.html', {
                    'invite': invite,
                    'valid': False,
                }, status=400)

            TeamMember.objects.get_or_create(
                team=invite.team,
                user=request.user,
                defaults={'role': 'member'},
            )

            invite.accepted_at = timezone.now()
            invite.save(update_fields=['accepted_at'])

        return redirect('plans:team_detail', team_id=invite.team_id)
