from django.contrib.auth.mixins import AccessMixin, LoginRequiredMixin


class UserHasAccessMixin(LoginRequiredMixin):

    def dispatch(self, request, *args, **kwargs):
        obj = self.get_object()
        if obj.author != self.request.user and not self.request.is_superuser:
            return self.handle_no_permission()
        return super().dispatch(request, *args, **kwargs)