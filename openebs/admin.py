from builtins import object
from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin, GroupAdmin
from django.contrib.auth.models import User, Group
from django.contrib.sites.models import Site

from django.utils.translation import gettext_lazy as _
from kv1.models import DataOwner
from openebs.models import Kv15Stopmessage, Kv15Log, Kv15Scenario, UserProfile, Kv15MessageStop, Kv15ScenarioMessage, \
    Kv17Change, Kv17JourneyChange, \
    Kv1StopFilter, Kv1StopFilterStop


# KV15 Default
class MessageStopInline(admin.StackedInline):
    model = Kv15MessageStop
    verbose_name_plural = _("haltes")
    raw_id_fields = ('stop',)
    extra = 1


class Kv15MessageAdmin(admin.ModelAdmin):
    model = Kv15Stopmessage
    inlines = (MessageStopInline,)
    list_display = ('dataownercode', 'messagecodedate', 'messagecodenumber', 'messagecontent', 'status')
    list_filter = ['dataownercode', 'status', 'messagecodedate', 'messagetype', 'messagepriority']


admin.site.register(Kv15Stopmessage, Kv15MessageAdmin)


# KV15 Scenarios
class ScenarioMessageInline(admin.StackedInline):
    model = Kv15ScenarioMessage
    verbose_name = _("bericht")
    verbose_name_plural = _("berichten")
    extra = 0


class Kv15ScenarioAdmin(admin.ModelAdmin):
    model = Kv15Scenario
    inlines = (ScenarioMessageInline,)


admin.site.register(Kv15Scenario, Kv15ScenarioAdmin)
admin.site.register(Kv15Log)


# KV17
class Kv17JourneyChangeInline(admin.StackedInline):
    model = Kv17JourneyChange
    extra = 0


class Kv17ChangeAdmin(admin.ModelAdmin):
    model = Kv17Change
    inlines = (Kv17JourneyChangeInline,)
    list_display = ('dataownercode', 'operatingday', 'line', 'journey')
    list_filter = ('dataownercode', 'operatingday')
    list_per_page = 500
    raw_id_fields = ('line', 'journey')


admin.site.register(Kv17Change, Kv17ChangeAdmin)


class Kv1StopFilterStopInline(admin.TabularInline):
    model = Kv1StopFilterStop
    raw_id_fields = ("stop",)


class Kv1StopFilterAdmin(admin.ModelAdmin):
    model = Kv1StopFilter
    verbose_name = _("filter")
    inlines = [Kv1StopFilterStopInline, ]
    extra = 3


admin.site.register(Kv1StopFilter, Kv1StopFilterAdmin)


# Hack...
class PermissionFilterMixin(object):
    def formfield_for_manytomany(self, db_field, request=None, **kwargs):
        if db_field.name in ('permissions', 'user_permissions'):
            qs = kwargs.get('queryset', db_field.remote_field.model.objects)
            if not request.user.is_superuser:  # This hides all the other permissions if we're "just" staff
                qs = qs.exclude(name__startswith="Can")
            kwargs['queryset'] = qs

        return super(PermissionFilterMixin, self).formfield_for_manytomany(db_field, request, **kwargs)


class MyGroupAdmin(PermissionFilterMixin, GroupAdmin):
    pass


class UserProfileForm(forms.ModelForm):
    company = forms.ChoiceField(choices=DataOwner.choices, label=_("Vervoerder"))

    class Meta(object):
        model = UserProfile
        fields = '__all__'


class ProfileInline(admin.StackedInline):
    model = UserProfile
    form = UserProfileForm
    can_delete = False
    verbose_name_plural = _("profiel")


class OpenEbsUserAdmin(PermissionFilterMixin, UserAdmin):
    inlines = (ProfileInline,)


# Re-register Group and User Admins
admin.site.unregister(Group)
admin.site.register(Group, MyGroupAdmin)
admin.site.unregister(User)
admin.site.register(User, OpenEbsUserAdmin)

# Remove this
admin.site.unregister(Site)
