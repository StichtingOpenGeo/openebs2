from allauth.core import context
from allauth.socialaccount.adapter import get_adapter
from allauth.socialaccount.helpers import complete_social_login
from allauth.socialaccount.models import SocialAccount, SocialApp, SocialLogin
from django.contrib.auth.middleware import AuthenticationMiddleware
from django.contrib.auth.models import User
from django.contrib.messages.middleware import MessageMiddleware
from django.contrib.sessions.middleware import SessionMiddleware
from django.contrib.sites.models import Site
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse


@override_settings(SOCIAL_LOGIN_ENABLED=True)
class TestSocialLogin(TestCase):
    """A Keycloak login for someone who already has a local account must log them in, not ask them to sign up."""

    def setUp(self):
        app = SocialApp.objects.create(provider='openid_connect', provider_id='keycloak', name='Keycloak',
                                       client_id='openebs', settings={'server_url': 'https://sso.example.test/realms/x'})
        app.sites.add(Site.objects.get_current())
        self.user = User.objects.create_user(username='simon@example.nl', email='simon@example.nl', password='old')

    def _request(self):
        request = RequestFactory().get('/accounts/keycloak/login/callback/')
        SessionMiddleware(lambda r: None).process_request(request)
        MessageMiddleware(lambda r: None).process_request(request)
        AuthenticationMiddleware(lambda r: None).process_request(request)
        return request

    def _sociallogin(self, request, email_verified=True):
        provider = get_adapter().get_provider(request, 'keycloak')
        sociallogin = provider.sociallogin_from_response(request, {
            'sub': 'kc-123', 'email': 'simon@example.nl', 'email_verified': email_verified,
            'preferred_username': 'simon@example.nl', 'realm_access': {'roles': ['KV15']},
        })
        sociallogin.state = SocialLogin.state_from_request(request)
        return sociallogin

    def test_existing_user_is_linked_and_logged_in(self):
        request = self._request()
        with context.request_context(request):
            response = complete_social_login(request, self._sociallogin(request))

        self.assertNotEqual(response.url, reverse('socialaccount_signup'))
        self.assertEqual(request.user, self.user)
        self.assertEqual(User.objects.count(), 1)
        self.assertTrue(SocialAccount.objects.filter(user=self.user, uid='kc-123').exists())
        # Roles from Keycloak are applied
        self.assertTrue(self.user.has_perm('openebs.add_messages'))

    def test_signup_page_uses_site_layout(self):
        request = self._request()
        with context.request_context(request):
            sociallogin = self._sociallogin(request, email_verified=False)
            response = complete_social_login(request, sociallogin)
        self.assertEqual(response.url, reverse('socialaccount_signup'))

        client = Client()
        session = client.session
        session['socialaccount_sociallogin'] = sociallogin.serialize()
        session.save()
        response = client.get(reverse('socialaccount_signup'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'base.html')
        self.assertContains(response, 'navbar')
        self.assertContains(response, 'btn btn-primary')
