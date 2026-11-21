from django.contrib import admin
from .models import To_do, Comment, Project, Team, TeamMember

admin.site.register(To_do)
admin.site.register(Comment)
admin.site.register(Project)
admin.site.register(Team)
admin.site.register(TeamMember)