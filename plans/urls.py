from django.http import HttpResponse
from django.urls import path
from .views import TaskListView, TaskDetailView, AddComentView, TaskCreateView, TaskEditView
from .views import create_team_invite, accept_team_invite

def task_list(request):
    return HttpResponse("Task list")


def task_detail(request, pk):
    return HttpResponse(f"Task detail: {pk}")


def task_create(request):
    return HttpResponse("Create task")


def task_update(request, pk):
    return HttpResponse(f"Update task: {pk}")


def task_delete(request, pk):
    return HttpResponse(f"Delete task: {pk}")


app_name = "plans"

urlpatterns = [
    path("", TaskListView.as_view(), name="task_list"),
    path("task/create/", TaskCreateView.as_view(), name="task_create"),
    path("task/<int:pk>/", TaskDetailView.as_view(), name="task_detail"),
    path("task/<int:pk>/edit/", TaskEditView.as_view(), name="task_update"),
    path("task/<int:pk>/delete/", task_delete, name="task_delete"),
    path("task/<int:pk>/comment/", AddComentView.as_view(), name="comment_create"),
    path('team/<int:team_id>/invite/', create_team_invite, name='create_team_invite'),
    path('invite/<uuid:token>/', accept_team_invite, name='accept_team_invite'),
]

