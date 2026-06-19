from django.contrib import admin

from .models import (
    FuelRouteResult,
    FuelRouteStop,
    FuelStation,
    FuelStationImportRow,
    LocationCache,
    RouteCache,
)


@admin.register(FuelStation)
class FuelStationAdmin(admin.ModelAdmin):
    list_display = ("opis_id", "name", "city", "state", "fuel_price_per_gallon", "geocode_status", "is_active")
    search_fields = ("opis_id", "name", "city", "state")
    list_filter = ("country_code", "is_active", "geocode_status")


admin.site.register(FuelStationImportRow)
admin.site.register(LocationCache)
admin.site.register(RouteCache)
admin.site.register(FuelRouteResult)
admin.site.register(FuelRouteStop)

