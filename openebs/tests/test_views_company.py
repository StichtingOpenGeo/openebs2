from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from kv1.models import DataOwner
from openebs.models import UserProfile


class TestChangeCompany(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser(username="admin", password="test", email="")
        UserProfile.objects.update_or_create(user=cls.admin, defaults={'company': 'HTM'})

    def setUp(self):
        self.client.force_login(self.admin)

    def test_seeded(self):
        for code in ('REGEGO', 'MLN', 'OVCN'):
            self.assertTrue(DataOwner.objects.filter(code=code, active=True).exists())

    def test_menu_lists_active_dataowners(self):
        DataOwner.objects.create(code='HIDDEN', name='Hidden operator', active=False)
        response = self.client.get(reverse('index'), follow=True)
        self.assertContains(response, '?company=REGEGO')
        self.assertNotContains(response, '?company=HIDDEN')

    def test_switch_to_known_dataowner(self):
        self.client.get(reverse('company_change') + '?company=REGEGO')
        self.admin.userprofile.refresh_from_db()
        self.assertEqual(self.admin.userprofile.company, 'REGEGO')

    def test_switch_to_unknown_dataowner_is_ignored(self):
        self.client.get(reverse('company_change') + '?company=NOPE')
        self.admin.userprofile.refresh_from_db()
        self.assertEqual(self.admin.userprofile.company, 'HTM')
