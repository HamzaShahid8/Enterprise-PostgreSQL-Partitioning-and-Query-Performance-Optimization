from django.contrib import admin
from django.db import models
from django.utils.html import format_html
from .models import Order

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "customer_id",
        "amount",
        "status",
        "order_date",
        "created_at",
    )

    list_filter = (
        "status",
        "order_date",
    )

    search_fields = (
        "id",
        "customer_id",
        "status",
    )

    ordering = ("-order_date",)

    list_per_page = 50

    readonly_fields = (
        "id",
        "customer_id",
        "amount",
        "status",
        "order_date",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
