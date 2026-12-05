from django.urls import path

from .views import (
    TaskListView,
    TaskDetailView,
    AddCommentView,
    TaskCreateView,
    TaskEditView,
    TaskDeleteView,
    ProjectCreateView,
    TeamListView,
    TeamCreateView,
    TeamDetailView,
    RemoveTeamMemberView,
    TeamInvitesView,
    RevokeTeamInviteView,
    AcceptTeamInviteView,
    TeamExecutorsView,
)

app_name = 'plans'

urlpatterns = [
    # Завдання
    path('', TaskListView.as_view(), name='task_list'),
    path('task/create/', TaskCreateView.as_view(), name='task_create'),
    path('ajax/team-executors/', TeamExecutorsView.as_view(), name='team_executors'),
    path('projects/create/', ProjectCreateView.as_view(), name='project_create'),
    path('task/<int:pk>/', TaskDetailView.as_view(), name='task_detail'),
    path('task/<int:pk>/edit/', TaskEditView.as_view(), name='task_update'),
    path('task/<int:pk>/delete/', TaskDeleteView.as_view(), name='task_delete'),
    path('task/<int:pk>/comment/', AddCommentView.as_view(), name='comment_create'),

    # Команди
    path('teams/', TeamListView.as_view(), name='team_list'),
    path('teams/create/', TeamCreateView.as_view(), name='team_create'),
    path('teams/<int:team_id>/', TeamDetailView.as_view(), name='team_detail'),
    path(
        'teams/<int:team_id>/members/<int:member_id>/remove/',
        RemoveTeamMemberView.as_view(),
        name='remove_team_member',
    ),

    # Запрошення
    path(
        'teams/<int:team_id>/invites/',
        TeamInvitesView.as_view(),
        name='team_invites',
    ),
    path(
        'teams/<int:team_id>/invites/<int:invite_id>/revoke/',
        RevokeTeamInviteView.as_view(),
        name='revoke_team_invite',
    ),
    path(
        'invite/<uuid:token>/',
        AcceptTeamInviteView.as_view(),
        name='accept_team_invite',
    ),
]
