import logging
from braces.views import SuperuserRequiredMixin, LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import RedirectView, TemplateView
from kv1.models import DataOwner

log = logging.getLogger('openebs.views.scenario')


class ChangeCompanyView(LoginRequiredMixin, SuperuserRequiredMixin, RedirectView):
    """
    Allow superusers (and only superusers) to easily change the company they're currently logged in as.
    We use the time before redirect to set the new company
    """
    permanent = False
    url = reverse_lazy('index')  # ty: ignore[invalid-assignment]  # Django accepts a lazy URL; its stubs only allow str

    def get_redirect_url(self, **kwargs):
        if self.request.user.is_superuser:
            company = self.request.GET.get('company', None)
            if company is not None and DataOwner.objects.filter(code=company).exists():
                log.info("User '%s' (should be a superuser) changed his company from '%s' to '%s'" %
                         (self.request.user, self.request.user.userprofile.company, company))
                self.request.user.userprofile.company = company
                self.request.user.userprofile.save()
        return super(ChangeCompanyView, self).get_redirect_url()


class TemplateRequestView(TemplateView):

    def get_context_data(self, **kwargs):
        context = super(TemplateRequestView, self).get_context_data(**kwargs)
        context['request'] = self.request
        return context
