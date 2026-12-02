"""
UI regression tests for the Bootstrap 5 front-end.

These guard the Bootstrap 3 -> 5 migration: pages render with the vendored assets,
no Bootstrap 3-only markup creeps back in, and every static file a template
references actually exists (there is no bower install step any more).
"""
import re
from pathlib import Path

from crispy_forms.utils import render_crispy_form
from django import forms
from django.contrib.auth.models import User
from django.contrib.staticfiles import finders
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from openebs.models import UserProfile
from utils.widgets import TimeInput, ToggleButtons

ROOT = Path(__file__).resolve().parents[2]
APP_DIRS = ['openebs', 'kv1', 'ferry', 'openebs2', 'utils']


def source_files(*suffixes):
    for app in APP_DIRS:
        for path in (ROOT / app).rglob('*'):
            if path.suffix not in suffixes or not path.is_file():
                continue
            parts = set(path.parts)
            if parts & {'vendor', 'migrations', 'tests'} or path.name.endswith('.min.js'):
                continue
            yield path


# Classes/attributes that only exist in Bootstrap 3 (or were never valid in 5).
BS3_PATTERNS = {
    'glyphicon': r'\bglyphicon\b',
    'panel': r'(?<![\w-])panel(-heading|-body|-title|-footer|-default|-primary|-group|-collapse)?(?![\w-])',
    'pull-left/right': r'(?<![\w-])pull-(left|right)(?![\w-])',
    'btn-default/btn-xs': r'(?<![\w-])btn-(default|xs)(?![\w-])',
    'col-xs-*': r'(?<![\w-])col-xs-\d+',
    'col-*-offset-*': r'(?<![\w-])col-(sm|md|lg)-offset-\d+',
    'label-*': r'(?<![\w-])label label-\w+',
    'un-namespaced data attribute': r'(?<![\w-])data-(toggle|target|dismiss|parent|placement|content)=',
    'form-group/control-label': r'(?<![\w-])(form-group|control-label|form-horizontal)(?![\w-])',
    'help-block/input-group-addon': r'(?<![\w-])(help-block|input-group-addon|form-control-static)(?![\w-])',
    'table-condensed': r'(?<![\w-])table-condensed(?![\w-])',
    'bower': r'bower_components',
}


class TestNoBootstrap3Markup(SimpleTestCase):
    def test_sources_have_no_bootstrap3_markup(self):
        problems = []
        for path in source_files('.html', '.js', '.py'):
            text = path.read_text(encoding='utf-8')
            for name, pattern in BS3_PATTERNS.items():
                for match in re.finditer(pattern, text):
                    line = text.count('\n', 0, match.start()) + 1
                    problems.append('%s:%d %s (%s)' % (path.relative_to(ROOT), line, match.group(0), name))
        self.assertEqual(problems, [], 'Bootstrap 3 markup found:\n' + '\n'.join(problems))


class TestStaticReferences(SimpleTestCase):
    STATIC_RE = re.compile(r"""{%\s*static\s+['"]([^'"]+)['"]\s*%}""")

    def test_every_static_reference_resolves(self):
        missing = []
        for path in source_files('.html'):
            for ref in self.STATIC_RE.findall(path.read_text(encoding='utf-8')):
                if not finders.find(ref):
                    missing.append('%s -> %s' % (path.relative_to(ROOT), ref))
        self.assertEqual(missing, [], 'Missing static files:\n' + '\n'.join(missing))

    def test_vendored_assets_present(self):
        for ref in ['vendor/bootstrap/bootstrap.min.css', 'vendor/bootstrap/bootstrap.bundle.min.js',
                    'vendor/bootstrap-icons/bootstrap-icons.min.css',
                    'vendor/bootstrap-icons/fonts/bootstrap-icons.woff2', 'vendor/jquery/jquery.min.js']:
            self.assertIsNotNone(finders.find(ref), ref)


class _WidgetForm(forms.Form):
    priority = forms.ChoiceField(choices=[('1', 'Hoog'), ('2', 'Laag')], widget=ToggleButtons, initial='2')
    kind = forms.ChoiceField(choices=[('a', 'A'), ('b', 'B')], widget=forms.Select)
    text = forms.CharField(widget=forms.Textarea)
    begin = forms.TimeField(widget=TimeInput)


class TestWidgets(SimpleTestCase):
    """The forms render through crispy-forms, so check the widgets the way crispy renders them."""
    def setUp(self):
        self.html = render_crispy_form(_WidgetForm())

    def test_radio_renders_bootstrap5_toggle_buttons(self):
        self.assertIn('class="btn-check"', self.html)
        self.assertIn('class="btn btn-outline-primary"', self.html)
        self.assertRegex(self.html, r'value="2"[^>]*checked')
        self.assertNotIn('form-check', self.html)  # crispy's own radio list
        self.assertNotIn('data-toggle', self.html)

    def test_radio_ids_start_at_1(self):
        # add_msg.js and the halte picker look the buttons up by these ids
        self.assertIn('id="id_priority_1" value="1"', self.html)
        self.assertIn('id="id_priority_2" value="2"', self.html)

    def test_select_uses_form_select(self):
        self.assertRegex(self.html, r'<select name="kind" class="[^"]*\bform-select\b')

    def test_textarea_uses_form_control(self):
        self.assertRegex(self.html, r'<textarea name="text"[^>]* class="[^"]*\bform-control\b')

    def test_time_input_is_html5(self):
        self.assertIn('<input type="time" name="begin"', self.html)

    def test_one_class_attribute_per_widget(self):
        for tag in re.findall(r'<(?:input|select|textarea)\b[^>]*>', self.html):
            self.assertLessEqual(tag.count(' class="'), 1, tag)


class TestPages(TestCase):
    """Smoke-render the main pages as a superuser and check the shared layout."""
    PAGES = [
        'msg_index', 'msg_map', 'msg_add', 'msg_import',
        'scenario_index', 'scenario_add',
        'change_index', 'change_add', 'shorten_add',
        'ferry_home', 'filter_list', 'app_password_change',
        # kv1_imports is left out: its calendar needs the nl_NL locale installed.
    ]

    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser(username='ui_admin', password='test', email='')
        UserProfile.objects.update_or_create(user=cls.admin, defaults={'company': 'HTM'})

    def setUp(self):
        self.client.force_login(self.admin)

    def test_pages_render_with_bootstrap5(self):
        for name in self.PAGES:
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
                html = response.content.decode()
                self.assertIn('vendor/bootstrap/bootstrap.min.css', html)
                self.assertIn('vendor/bootstrap/bootstrap.bundle.min.js', html)
                self.assertIn('vendor/bootstrap-icons/bootstrap-icons.min.css', html)
                for pattern in ('glyphicon', 'bower_components', 'data-toggle=', 'navbar-default'):
                    self.assertNotIn(pattern, html)

    def test_navbar(self):
        html = self.client.get(reverse('msg_index')).content.decode()
        self.assertIn('navbar-expand-lg', html)
        self.assertIn('data-bs-target="#main-nav"', html)
        for nav_id in ('nav-bericht', 'nav-kaart', 'nav-scenario', 'nav-ritaanpassing', 'nav-ferry'):
            self.assertRegex(html, r'class="nav-link" id="%s"' % nav_id)
        self.assertIn('class="dropdown-item"', html)

    def test_logout_posts(self):
        # Django 5 only logs out on POST, so the navbar has to submit a form rather than follow a link
        html = self.client.get(reverse('msg_index')).content.decode()
        self.assertIn('<form method="post" action="%s">' % reverse('app_logout'), html)
        response = self.client.post(reverse('app_logout'))
        self.assertEqual(response.status_code, 302)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_popovers_allow_tables(self):
        # The stop popovers render HTML tables, which Bootstrap 5's sanitizer strips by default.
        html = self.client.get(reverse('msg_index')).content.decode()
        self.assertIn('bootstrap.Tooltip.Default.allowList', html)
        self.assertIn("initPopovers('.halte-count'", html)

    def test_message_form_uses_bootstrap5_widgets(self):
        html = self.client.get(reverse('msg_add')).content.decode()
        self.assertIn('btn-check', html)
        self.assertIn('accordion', html)
        self.assertIn('data-bs-parent="#my-accordion"', html)

    def test_password_form_shows_errors(self):
        response = self.client.post(reverse('app_password_change'), {
            'old_password': 'wrong', 'new_password1': 'x', 'new_password2': 'y'})
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn('invalid-feedback', html)
        self.assertIn('has-error', html)
