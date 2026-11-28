from django.contrib import admin
from django.contrib.gis.admin import OSMGeoAdmin
from kv1.models import *


class LineAdmin(admin.ModelAdmin):
    model = Kv1Line
    list_display = ('lineplanningnumber', 'publiclinenumber', 'headsign', 'dataownercode')
    list_filter = ('dataownercode', 'publiclinenumber')
    search_fields = ('headsign',)


admin.site.register(Kv1Line, LineAdmin)


class DataOwnerAdmin(admin.ModelAdmin):
    model = DataOwner
    list_display = ('code', 'name', 'active')
    list_filter = ('active',)
    search_fields = ('code', 'name')


admin.site.register(DataOwner, DataOwnerAdmin)


class StopAdmin(OSMGeoAdmin):
    model = Kv1Stop
    list_display = ('name', 'userstopcode', 'dataownercode')
    list_filter = ('dataownercode',)
    search_fields = ('name', 'userstopcode',)
    default_zoom = 30


admin.site.register(Kv1Stop, StopAdmin)


class JourneyStopInline(admin.StackedInline):
    model = Kv1JourneyStop
    raw_id_fields = ('stop',)
    extra = 1


class JourneyDatesInline(admin.TabularInline):
    model = Kv1JourneyDate
    extra = 1


class JourneyAdmin(admin.ModelAdmin):
    model = Kv1Journey
    inlines = [JourneyStopInline, JourneyDatesInline]
    list_display = ('dataownercode', 'line', 'journeynumber',)
    list_filter = ('dataownercode',)


admin.site.register(Kv1Journey, JourneyAdmin)
