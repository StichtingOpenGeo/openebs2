from unittest import mock

from django.contrib.auth.models import Permission, User
from django.contrib.gis.geos import Point
from django.test import TestCase
from django.urls import reverse

from ferry.models import FerryLine, FerryKv6Messages
from kv1.models import Kv1Line, Kv1Stop, Kv1Journey, Kv1JourneyDate
from openebs.models import UserProfile
from utils.time import get_operator_date
from utils.views import ExternalMessagePushMixin


# Pretend every push succeeds, as it does in production: the log lines that only run on success are where
# these views used to crash
@mock.patch.object(ExternalMessagePushMixin, 'push_message', return_value=True)
class TestFerryActionViews(TestCase):

    @classmethod
    def setUpTestData(cls):
        stop_depart = Kv1Stop.objects.create(dataownercode="WSF", userstopcode=1, location=Point(1, 1))
        stop_arrive = Kv1Stop.objects.create(dataownercode="WSF", userstopcode=2, location=Point(1, 1))
        line = Kv1Line.objects.create(dataownercode="WSF", lineplanningnumber=1, publiclinenumber="WSF", headsign="WSF")
        cls.ferry = FerryLine.objects.create(line=line, stop_depart=stop_depart, stop_arrival=stop_arrive)
        # A journey late in the day, so it hasn't departed whenever the test runs
        cls.journey = Kv1Journey.objects.create(dataownercode="WSF", line=line, journeynumber=1, direction=1,
                                                scheduleref=1, departuretime=23 * 3600)
        Kv1JourneyDate.objects.create(journey=cls.journey, date=get_operator_date())

        cls.user = User.objects.create_user('ferry')
        UserProfile.objects.create(user=cls.user, company='WSF')
        cls.user.user_permissions.add(*Permission.objects.filter(content_type__app_label='openebs',
                                                                 codename__in=['add_messages', 'add_change']))

    def setUp(self):
        self.client.force_login(self.user)

    def test_suspend_cancels_remaining_journeys(self, push):
        response = self.client.post(reverse('ferry_suspend'), {'ferry': self.ferry.pk})

        self.assertRedirects(response, reverse('ferry_home'), fetch_redirect_response=False)
        message = FerryKv6Messages.objects.get(ferry=self.ferry, journeynumber=self.journey.journeynumber)
        self.assertTrue(message.cancelled)
        push.assert_called_once()

    def test_recover_without_messages(self, push):
        response = self.client.post(reverse('ferry_recover'), {'ferry': self.ferry.pk,
                                                               'journeynumber': self.journey.journeynumber})

        self.assertRedirects(response, reverse('ferry_home'), fetch_redirect_response=False)
        push.assert_not_called()

    def test_recover_after_cancel(self, push):
        self.client.post(reverse('ferry_cancel'), {'ferry': self.ferry.pk,
                                                   'journeynumber': self.journey.journeynumber})
        response = self.client.post(reverse('ferry_recover'), {'ferry': self.ferry.pk,
                                                               'journeynumber': self.journey.journeynumber})

        self.assertRedirects(response, reverse('ferry_home'), fetch_redirect_response=False)
        message = FerryKv6Messages.objects.get(ferry=self.ferry, journeynumber=self.journey.journeynumber)
        self.assertFalse(message.cancelled)
