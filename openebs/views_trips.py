"""
Ritaanpassingen per lijn: a simple overview of today's trips on one line, where any trip can be cancelled or restored with a single click.

Only sends KV17 (cancel/recover), so it works for any line without configuring stops, unlike the ferry page.
"""
import logging
import re
from datetime import timedelta

from django.contrib import messages
from django.db import transaction
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.timezone import localtime, now
from django.utils.translation import gettext as _, gettext_lazy
from django.views import View
from django.views.generic import TemplateView

from kv1.models import Kv1Journey, Kv1Line
from openebs.models import Kv17Change
from openebs.views_push import Kv17PushMixin
from utils.time import get_operator_date
from utils.views import AccessMixin

log = logging.getLogger('openebs.views.trips')

DIRECTIONS = {1: gettext_lazy("Heen"), 2: gettext_lazy("Terug")}


def natural_key(line):
    """ Sort line 2 before line 10, and keep letters (N30, 300s) in a sensible order """
    parts = re.split(r'(\d+)', line.publiclinenumber or '')
    return [int(part) if part.isdigit() else part.lower() for part in parts], line.headsign


def seconds_into_operating_day(operating_day):
    """ Now as seconds since midnight of the operating day, so it can be compared to a journey's departuretime,
    which runs past 24:00 for trips after midnight """
    current = localtime(now())
    return (current.date() - operating_day).days * 86400 + current.hour * 3600 + current.minute * 60 + current.second


def format_departure(seconds):
    hours, minutes = seconds // 3600, (seconds % 3600) // 60
    if hours >= 24:
        return "%02d:%02d (+1)" % (hours - 24, minutes)
    return "%02d:%02d" % (hours, minutes)


class TripListView(AccessMixin, TemplateView):
    template_name = 'openebs/trips.html'
    permission_required = 'openebs.add_change'

    def get_context_data(self, **kwargs):
        ctx = super(TripListView, self).get_context_data(**kwargs)
        company = self.request.user.userprofile.company
        operating_day = get_operator_date()

        lines = sorted(Kv1Line.objects.filter(dataownercode=company, journeys__dates__date=operating_day).distinct(),
                       key=natural_key)
        ctx['lines'] = lines
        ctx['operating_day'] = operating_day

        line = None
        line_pk = self.request.GET.get('lijn', '')
        if line_pk.isdigit():
            line = next((candidate for candidate in lines if candidate.pk == int(line_pk)), None)
        ctx['line'] = line
        if line is None:
            return ctx

        # Line-wide cancels are made on the Ritaanpassingen page; only point them out here
        ctx['line_cancelled'] = Kv17Change.objects.filter(dataownercode=company, operatingday=operating_day,
                                                          is_recovered=False, is_cancel=True,
                                                          is_alljourneysofline=True, line=line).exists()
        ctx['company_cancelled'] = Kv17Change.objects.filter(dataownercode=company, operatingday=operating_day,
                                                             is_recovered=False, is_cancel=True,
                                                             is_alllines=True).exists()

        cancelled = set(Kv17Change.objects.filter(dataownercode=company, operatingday=operating_day, line=line,
                                                  journey__isnull=False, is_recovered=False, is_cancel=True)
                        .values_list('journey_id', flat=True))
        current = seconds_into_operating_day(operating_day)

        groups = {}
        journeys = line.journeys.filter(dates__date=operating_day).order_by('departuretime', 'journeynumber')
        for journey in journeys:
            groups.setdefault(journey.direction, []).append({
                'journey': journey,
                'departure': format_departure(journey.departuretime),
                'cancelled': journey.pk in cancelled,
                'departed': journey.departuretime < current,
            })
        # Heen and Terug first, then any other direction (some operators only use 0)
        ctx['directions'] = [{'label': DIRECTIONS.get(direction, _("Richting %s") % direction), 'trips': trips}
                             for direction, trips in sorted(groups.items(), key=lambda item: (item[0] not in DIRECTIONS, item[0]))]
        ctx['trip_count'] = len(journeys)
        ctx['cancelled_count'] = len(cancelled)
        return ctx


class PushFailed(Exception):
    """ Rolls the change back when the subscribers didn't accept it """


class TripActionView(AccessMixin, Kv17PushMixin, View):
    """ Base for the cancel and restore buttons: finds the journey, sends the KV17 and goes back to the list """
    permission_required = 'openebs.add_change'
    http_method_names = ['post']
    action = ''  # For the logs
    done_message = gettext_lazy("%(trip)s is aangepast")
    nothing_message = gettext_lazy("%(trip)s was al aangepast")

    def post(self, request, *args, **kwargs):
        company = request.user.userprofile.company
        operating_day = get_operator_date()
        journey = get_object_or_404(Kv1Journey, pk=request.POST.get('journey', ''), dataownercode=company,
                                    dates__date=operating_day)
        label = _("Rit %(journeynumber)s (%(departure)s)") % {'journeynumber': journey.journeynumber,
                                                              'departure': format_departure(journey.departuretime)}
        try:
            with transaction.atomic():
                xml = self.change(journey, company, operating_day)
                if xml and not self.push_message(xml):
                    raise PushFailed()
        except PushFailed:
            log.error("Failed to communicate %s of %s to subscribers" % (self.action, journey))
            messages.error(request, _("%(trip)s: versturen is mislukt, er is niets aangepast") % {'trip': label})
        else:
            if xml:
                log.info("Sent KV17 %s of %s to subscribers" % (self.action, journey))
                messages.success(request, self.done_message % {'trip': label})
            else:
                messages.info(request, self.nothing_message % {'trip': label})

        return HttpResponseRedirect("%s?lijn=%s#rit-%s" % (reverse('trip_index'), journey.line_id, journey.pk))

    def change(self, journey, company, operating_day):
        """ Make the change and return the KV17 to send, or an empty list if there's nothing to do """
        raise NotImplementedError


class TripCancelView(TripActionView):
    action = 'cancel'
    done_message = gettext_lazy("%(trip)s is opgeheven")
    nothing_message = gettext_lazy("%(trip)s was al opgeheven")

    def change(self, journey, company, operating_day):
        active = Kv17Change.objects.filter(dataownercode=company, operatingday=operating_day, journey=journey,
                                           is_recovered=False)
        if active.filter(is_cancel=True).exists():
            return []

        xml = []
        # A "not monitored" mark is replaced by the cancel, as the Ritaanpassingen form does
        for not_monitored in active.filter(is_cancel=False):
            not_monitored.recover()
            xml.append(not_monitored.to_xml())

        # An earlier, restored cancel of this trip would clash with the new one once that's restored too
        Kv17Change.objects.filter(dataownercode=company, operatingday=operating_day, journey=journey,
                                  is_recovered=True, is_cancel=True).delete()

        change = Kv17Change.objects.create(dataownercode=company, operatingday=operating_day, line=journey.line,
                                           journey=journey, is_cancel=True, begintime=None, endtime=None)
        xml.append(change.to_xml())
        return xml


class TripRestoreView(TripActionView):
    action = 'recover'
    done_message = gettext_lazy("%(trip)s rijdt weer")
    nothing_message = gettext_lazy("%(trip)s was niet opgeheven")

    def change(self, journey, company, operating_day):
        xml = []
        for change in Kv17Change.objects.filter(dataownercode=company, operatingday=operating_day, journey=journey,
                                                is_recovered=False, is_cancel=True):
            change.recover()
            xml.append(change.to_xml())
        return xml
