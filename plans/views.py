from django.shortcuts import render, get_object_or_404
from django.urls import reverse, reverse_lazy
from django.views.generic import ListView, DetailView, CreateView, UpdateView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from .models import To_do, Comment
from .forms import TaskForm
import uuid
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta
from .models import Team, TeamMember, TeamInvite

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


class AddComentView(LoginRequiredMixin, CreateView):
    model = Comment
    template_name = 'task_detail.html'
    fields = ['content']

    def form_valid(self, form):
        form.instance.author = self.request.user
        form.instance.task = get_object_or_404(
            To_do,
            pk=self.kwargs['pk']
        )
        return super().form_valid(form)

    def get_success_url(self):
        return reverse(
            'plans:task_detail',
            kwargs={'pk': self.kwargs['pk']}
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

@login_required
def create_team_invite(request, team_id):
    team = get_object_or_404(Team, pk=team_id)

    is_admin = TeamMember.objects.filter(
        team=team,
        user=request.user,
        role='admin'
    ).exists()

    if team.owner != request.user and not is_admin:
        return HttpResponse('У вас немає дозволу створювати запрошення.', status=403)

    if request.method == 'POST':
        invite = TeamInvite.objects.create(
            team=team,
            created_by=request.user,
            expires_at=timezone.now() + timedelta(days=7)
        )

        invite_url = request.build_absolute_uri(
            reverse('plans:accept_team_invite', kwargs={'token': invite.token})
        )

        return render(request, 'team_invite.html', {
            'team': team,
            'invite_url': invite_url
        })

    return render(request, 'team_invite.html', {'team': team})


@login_required
def accept_team_invite(request, token):
    invite = get_object_or_404(TeamInvite, token=token)

    if not invite.is_valid():
        return HttpResponse('Запрошення недійсне або термін його дії минув.')

    if request.method == 'POST':
        TeamMember.objects.get_or_create(
            team=invite.team,
            user=request.user,
            defaults={'role': 'member'}
        )

        invite.accepted_at = timezone.now()
        invite.save(update_fields=['accepted_at'])

        return HttpResponse(f'Ви приєдналися до команди {invite.team.name}!')

    return render(request, 'invite_accept.html', {'invite': invite})