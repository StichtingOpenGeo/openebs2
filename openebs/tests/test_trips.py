from unittest import mock

from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse

from kv1.models import Kv1Journey, Kv1JourneyDate, Kv1Line
from openebs.models import Kv17Change, UserProfile
from openebs.views_trips import format_departure
from utils.time import get_operator_date
from utils.views import ExternalMessagePushMixin


@mock.patch.object(ExternalMessagePushMixin, 'push_message', return_value=True)
class TestTripViews(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.day = get_operator_date()
        cls.line = Kv1Line.objects.create(dataownercode='WSF', lineplanningnumber='1', publiclinenumber='1',
                                          headsign='Vlissingen - Breskens')
        cls.outward = cls.journey(cls.line, 101, 1, 6 * 3600)
        cls.back = cls.journey(cls.line, 102, 2, 7 * 3600)
        cls.other = cls.journey(cls.line, 103, 0, 25 * 3600 + 15 * 60)  # Some operators only use direction 0

        # A line of another operator, and a line that doesn't run today
        other_line = Kv1Line.objects.create(dataownercode='WPD', lineplanningnumber='1', publiclinenumber='1',
                                            headsign='Holwerd - Ameland')
        cls.foreign = cls.journey(other_line, 201, 1, 6 * 3600)
        Kv1Line.objects.create(dataownercode='WSF', lineplanningnumber='9', publiclinenumber='9', headsign='Niet vandaag')

        cls.user = User.objects.create_user('trips')
        UserProfile.objects.create(user=cls.user, company='WSF')
        cls.user.user_permissions.add(*Permission.objects.filter(content_type__app_label='openebs',
                                                                 codename='add_change'))

    @classmethod
    def journey(cls, line, number, direction, departure):
        journey = Kv1Journey.objects.create(dataownercode=line.dataownercode, line=line, journeynumber=number,
                                            direction=direction, scheduleref=1, departuretime=departure)
        Kv1JourneyDate.objects.create(journey=journey, date=cls.day)
        return journey

    def setUp(self):
        self.client.force_login(self.user)

    def active_cancels(self, journey):
        return Kv17Change.objects.filter(journey=journey, is_cancel=True, is_recovered=False)

    def test_lists_only_own_lines_running_today(self, push):
        response = self.client.get(reverse('trip_index'))

        self.assertEqual(200, response.status_code)
        self.assertEqual([self.line], response.context['lines'])
        self.assertIsNone(response.context['line'])

    def test_groups_trips_by_direction(self, push):
        response = self.client.get(reverse('trip_index'), {'lijn': self.line.pk})

        directions = response.context['directions']
        self.assertEqual(['Heen', 'Terug', 'Richting 0'], [str(direction['label']) for direction in directions])
        self.assertEqual([[101], [102], [103]],
                         [[trip['journey'].journeynumber for trip in direction['trips']] for direction in directions])

    def test_cannot_open_another_operators_line(self, push):
        response = self.client.get(reverse('trip_index'), {'lijn': self.foreign.line_id})

        self.assertIsNone(response.context['line'])

    def test_cancel_and_restore(self, push):
        response = self.client.post(reverse('trip_cancel'), {'journey': self.outward.pk})

        self.assertRedirects(response, "%s?lijn=%s#rit-%s" % (reverse('trip_index'), self.line.pk, self.outward.pk),
                             fetch_redirect_response=False)
        change = self.active_cancels(self.outward).get()
        self.assertIsNone(change.begintime)
        self.assertIn('<CANCEL', push.call_args.args[0][0])
        listing = self.client.get(reverse('trip_index'), {'lijn': self.line.pk})
        self.assertTrue(listing.context['directions'][0]['trips'][0]['cancelled'])

        self.client.post(reverse('trip_restore'), {'journey': self.outward.pk})

        self.assertFalse(self.active_cancels(self.outward).exists())
        self.assertIn('<RECOVER', push.call_args.args[0][0])

    def test_cancel_twice_sends_once(self, push):
        self.client.post(reverse('trip_cancel'), {'journey': self.outward.pk})
        self.client.post(reverse('trip_cancel'), {'journey': self.outward.pk})

        self.assertEqual(1, self.active_cancels(self.outward).count())
        push.assert_called_once()

    def test_cancel_again_after_restore(self, push):
        # Restoring twice used to leave two recovered changes for the same trip, which the unique constraint refuses
        for _ in range(2):
            self.client.post(reverse('trip_cancel'), {'journey': self.outward.pk})
            self.client.post(reverse('trip_restore'), {'journey': self.outward.pk})
        self.client.post(reverse('trip_cancel'), {'journey': self.outward.pk})

        self.assertEqual(1, self.active_cancels(self.outward).count())

    def test_failed_push_changes_nothing(self, push):
        push.return_value = False

        self.client.post(reverse('trip_cancel'), {'journey': self.outward.pk})

        self.assertFalse(Kv17Change.objects.filter(journey=self.outward).exists())

    def test_cannot_cancel_another_operators_trip(self, push):
        response = self.client.post(reverse('trip_cancel'), {'journey': self.foreign.pk})

        self.assertEqual(404, response.status_code)
        push.assert_not_called()

    def test_needs_permission(self, push):
        self.user.user_permissions.clear()

        response = self.client.post(reverse('trip_cancel'), {'journey': self.outward.pk})

        self.assertRedirects(response, reverse('app_nopermission'), fetch_redirect_response=False)
        push.assert_not_called()


class TestFormatDeparture(TestCase):
    def test_format(self):
        self.assertEqual("06:05", format_departure(6 * 3600 + 5 * 60))
        self.assertEqual("01:15 (+1)", format_departure(25 * 3600 + 15 * 60))
