"""OrderFlow — Admin Commandes & Paiements."""
from django.contrib import admin
from django.utils.html import format_html

from .models import Order, OrderItem, Payment


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    fields = ("product", "quantity", "unit_price", "line_total")
    readonly_fields = ("line_total",)
    autocomplete_fields = ("product",)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "customer",
        "status_badge",
        "total_amount",
        "created_at",
    )
    list_filter = ("status", "created_at")
    search_fields = ("reference", "customer__username", "customer__email")
    inlines = [OrderItemInline]
    readonly_fields = ("reference", "total_amount", "created_at", "updated_at")
    date_hierarchy = "created_at"
    list_select_related = ("customer",)

    fieldsets = (
        ("Référence", {"fields": ("reference", "status")}),
        ("Client", {"fields": ("customer", "shipping_address")}),
        ("Montants", {"fields": ("total_amount",)}),
        ("Dates", {"fields": ("created_at", "updated_at")}),
    )

    def status_badge(self, obj):
        colors = {
            "pending": "#f59e0b",
            "paid": "#3b82f6",
            "shipped": "#8b5cf6",
            "delivered": "#10b981",
            "cancelled": "#ef4444",
        }
        color = colors.get(obj.status, "#6b7280")
        return format_html(
            '<span style="background:{};color:white;padding:2px 8px;'
            'border-radius:4px;font-size:11px;">{}</span>',
            color,
            obj.get_status_display(),
        )
    status_badge.short_description = "Statut"


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ("order", "product", "quantity", "unit_price", "line_total")
    search_fields = ("order__reference", "product__name", "product__sku")
    list_select_related = ("order", "product")
    readonly_fields = ("line_total",)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("order", "method", "status", "amount", "paid_at")
    list_filter = ("method", "status")
    search_fields = ("order__reference", "transaction_id")
    list_select_related = ("order",)
    readonly_fields = ("created_at",)