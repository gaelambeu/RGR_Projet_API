"""OrderFlow — Admin Catalogue."""
from django.contrib import admin

from .models import Category, Product


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "parent", "product_count")
    search_fields = ("name",)
    list_select_related = ("parent",)
    readonly_fields = ("slug",)

    def product_count(self, obj):
        return obj.products.count()
    product_count.short_description = "Produits"


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "sku", "name", "price", "stock", "is_active", "category"
    )
    list_filter = ("is_active", "category")
    search_fields = ("name", "sku", "description")
    list_select_related = ("category",)
    list_editable = ("is_active",)
    readonly_fields = ("created_at", "updated_at")