"""OrderFlow — Admin Panier."""
from django.contrib import admin

from .models import Cart, CartItem


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0
    autocomplete_fields = ("product",)


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ("user", "item_count", "created_at", "updated_at")
    search_fields = ("user__username", "user__email")
    inlines = [CartItemInline]
    list_select_related = ("user",)
    readonly_fields = ("created_at", "updated_at")

    def item_count(self, obj):
        return obj.items.count()
    item_count.short_description = "Articles"


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ("cart", "product", "quantity", "created_at")
    search_fields = ("cart__user__username", "product__name")
    list_select_related = ("cart__user", "product")