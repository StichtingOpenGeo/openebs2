import logging

from django.urls import reverse_lazy
from django.shortcuts import redirect
from django.views.generic import RedirectView, ListView
from django.views.generic.edit import UpdateView

from ferry.models import FerryKv6Messages, FerryLine
from openebs.models import Kv17Change
from openebs.views_generic import TemplateRequestView
from openebs.views_push import Kv6PushMixin, Kv17PushMixin, Kv15PushMixin
from utils.time import get_operator_date
from utils.views import AccessMixin, JSONListResponseMixin

log = logging.getLogger('openebs.ferry.views')


class FerryHomeView(AccessMixin, TemplateRequestView):
    template_name = "ferry/ferry_home.html"
    permission_required = 'openebs.add_messages'

    def get_context_data(self, **kwargs):
        ctx = super(FerryHomeView, self).get_context_data(**kwargs)
        # TODO: This gets restored and messes with stuff
        ctx['lines'] = FerryLine.objects.filter(line__dataownercode=self.request.user.userprofile.company)
        return ctx


class FerryUpdateView(UpdateView):
    # Generic view for finding/creating a trip

    model = FerryKv6Messages

    def get_object(self, queryset=None):
        line = FerryLine.objects.get(pk=self.request.POST.get('ferry', None))
        obj, created = self.model.objects.get_or_create(ferry=line,
                                                        operatingday=get_operator_date(),
                                                        journeynumber=self.request.POST.get('journeynumber', None))
        return obj


class FerryDepartedView(AccessMixin, Kv6PushMixin, FerryUpdateView):
    permission_required = 'openebs.add_messages'
    model = FerryKv6Messages
    success_url = reverse_lazy('ferry_home')
    fields = ['ferry', 'journeynumber', 'status']

    def form_valid(self, form):
        # TODO Add validation for cancelled somehow. Hard because FerryUpdateView already creates
        resp = super(FerryDepartedView, self).form_valid(form)
        xml = []
        self.object.set_status(FerryKv6Messages.Status.DEPARTED)
        # TODO: Figure out if this is valid kv6
        xml.append(self.object.to_kv6_ready())
        xml.append(self.object.to_kv6_departed())
        if self.push_message(xml):
            log.info("Sent KV6 ferry departed message to subscribers: %s" % self.object.journeynumber)
        else:
            log.error("Failed to communicate Kv6 departed to subscribers: %s" % xml)
        return resp


class FerryDelayedView(AccessMixin, Kv6PushMixin, FerryUpdateView):
    permission_required = 'openebs.add_messages'
    model = FerryKv6Messages
    success_url = reverse_lazy('ferry_home')
    fields = ['ferry', 'journeynumber', 'delay']

    def form_valid(self, form):
        resp = super(FerryDelayedView, self).form_valid(form)
        xml = self.object.to_kv6_delay()
        if self.push_message(xml):
            log.info("Sent KV6 ferry departed message to subscribers: %s" % self.object.journeynumber)
        else:
            log.error("Failed to communicate Kv6 departed to subscribers: %s" % xml)
        return resp


class FerryCancelledView(AccessMixin, Kv17PushMixin, FerryUpdateView):
    permission_required = 'openebs.add_change'
    success_url = reverse_lazy('ferry_home')
    fields = ['ferry', 'journeynumber']

    def form_valid(self, form):
        resp = super(FerryCancelledView, self).form_valid(form)
        xml = self.object.to_cancel()
        if xml and self.push_message(xml):
            log.info("Sent KV17 ferry journey cancelled message to subscribers: %s" % self.object.journeynumber)
        else:
            log.error("Failed to communicate KV17 ferry journey cancelled to subscribers: %s" % xml)
        return resp


class FerrySuspendedView(AccessMixin, Kv17PushMixin, RedirectView):
    permanent = False
    permission_required = 'openebs.add_change'
    url = reverse_lazy('ferry_home')  # ty: ignore[invalid-assignment]  # Django accepts a lazy URL; its stubs only allow str
    kv15_push = Kv15PushMixin()

    def get(self, request, *args, **kwargs):
        resp = super(FerrySuspendedView, self).get(request, *args, **kwargs)
        ferry_pk = self.request.POST.get('ferry', None)
        kv17_xml = FerryKv6Messages.cancel_all(ferry_pk)
        # A RedirectView has no self.object, so log the ferry instead of a journey
        if len(kv17_xml) > 0 and self.push_message(''.join(kv17_xml)):
            log.info("Sent KV17 ferry journeys cancelled message to subscribers for ferry %s" % ferry_pk)
        else:
            log.error("Failed to communicate KV17 ferry journey cancelled to subscribers: %s" % kv17_xml)
        kv15_xml = FerryKv6Messages.send_cancel_scenario(ferry_pk, self.request.user)
        if len(kv15_xml) > 0 and self.kv15_push.push_message(''.join(kv15_xml)):
            log.info("Sent KV15 ferries cancelled stop scenario to subscribers for ferry %s" % ferry_pk)
        else:
            log.error("Failed to communicate KV15 ferries cancelled stop scenario to subscribers: %s" % kv15_xml)
        return resp


class FerryFullView(AccessMixin, Kv6PushMixin, FerryUpdateView):
    permission_required = 'openebs.add_messages'
    model = FerryKv6Messages
    success_url = reverse_lazy('ferry_home')
    fields = ['ferry', 'journeynumber', 'full']

    def form_valid(self, form):
        resp = super(FerryFullView, self).form_valid(form)
        xml = self.object.to_full()
        if self.push_message(xml):
            log.info("Sent KV17 MutationMessage to subscribers: %s" % self.object.journeynumber)
        else:
            log.error("Failed to communicate KV17 MutationMessage to subscribers: %s" % xml)
        return resp


class FerryRecoveredView(AccessMixin, Kv17PushMixin, RedirectView):
    permanent = False
    permission_required = 'openebs.add_change'
    url = reverse_lazy('ferry_home')  # ty: ignore[invalid-assignment]  # Django accepts a lazy URL; its stubs only allow str
    kv15_push = Kv15PushMixin()

    def post(self, request, *args, **kwargs):
        resp = super(FerryRecoveredView, self).get(request, *args, **kwargs)
        messages = FerryKv6Messages.objects.filter(ferry=self.request.POST.get('ferry', None),
                                                   operatingday=get_operator_date(),
                                                   journeynumber=self.request.POST.get('journeynumber', None))
        xml = []
        for message in messages:
            output = message.to_recover()
            if output:
                xml.append(output)
            else:
                log.info("Couldn't delete message %s" % message)
        if len(xml) > 0 and self.push_message(''.join(xml)):
            log.info("Sent KV17 ferry journey recovered message to subscribers: %s" % self.request.POST.get('journeynumber', None))
        else:
            log.error("Failed to communicate KV17 ferry journey cancelled to subscribers: %s" % xml)

        # Try to delete any KV15 message about less ferries
        if messages and messages[0].ferry.scenario_cancelled:
            kv15_xml = messages[0].ferry.scenario_cancelled.delete_all()
            if len(kv15_xml) > 0 and self.kv15_push.push_message(kv15_xml):
                log.info("Sent KV15 delete for cancellation message: %s" % self.request.POST.get('journeynumber', None))
            else:
                log.info("Failed to send KV15 delete for cancellation message: %s" % self.request.POST.get('journeynumber', None))

        return resp


class FerryTripJsonView(AccessMixin, JSONListResponseMixin, ListView):
    permission_required = 'ferry.add_ferrykv6messages'
    model = FerryLine
    render_object = 'object'

    def get_context_data(self, **kwargs):
        ctx = super(FerryTripJsonView, self).get_context_data(**kwargs)
        ctx[self.render_object] = self.get_object()
        return ctx

    def get_object(self):
        """
        Forces our output as json and do some queries
        """
        obj = self.get_queryset().get(pk=self.kwargs.get('pk', None))
        if obj:
            # TODO : This is a slight hacky way to join three tables
            changes = Kv17Change.objects.filter(line=obj.line, operatingday=get_operator_date())
            changed_trips = {t.journey.journeynumber: t for t in changes}
            ferry = FerryKv6Messages.objects.filter(ferry=obj, operatingday=get_operator_date())
            ferry_trips = {t.journeynumber: t for t in ferry}

            journeys = obj.line.journeys.filter(dates__date=get_operator_date()).order_by('departuretime') \
                .values('id', 'journeynumber', 'direction', 'departuretime')
            return {'outward': self.merge_filter_direction(journeys, 1, ferry_trips, changed_trips),
                    'return': self.merge_filter_direction(journeys, 2, ferry_trips, changed_trips)}

    @staticmethod
    def merge_filter_direction(journeys, direction, ferry_trips, changed_trips):
        lst = list(journeys.filter(direction=direction))
        for journey in lst:
            if journey['journeynumber'] in ferry_trips:
                journey['status'] = ferry_trips[journey['journeynumber']].status
                journey['cancelled'] = ferry_trips[journey['journeynumber']].cancelled
                journey['full'] = ferry_trips[journey['journeynumber']].full
                journey['delay'] = ferry_trips[journey['journeynumber']].delay
            if journey['journeynumber'] in changed_trips:
                journey['recovered'] = changed_trips[journey['journeynumber']].is_recovered
                journey['cancelled_date'] = changed_trips[journey['journeynumber']].created  # Date/time the cancel was created
        return lst
