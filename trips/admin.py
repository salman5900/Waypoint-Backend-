from django.contrib import admin

from .models import TripPlan


@admin.register(TripPlan)
class TripPlanAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'origin',
        'destination',
        'days',
        'members',
        'budget',
        'currency',
        'user',
        'created_at',
    )
    list_filter = ('currency', 'days', 'created_at')
    search_fields = ('origin', 'destination', 'travel_style', 'user__username', 'user__email')
    readonly_fields = ('created_at',)
    raw_id_fields = ('user',)
    ordering = ('-created_at',)
