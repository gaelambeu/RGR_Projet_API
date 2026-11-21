"""
OrderFlow — Filtres du catalogue.

ProductFilter : filtrage par catégorie, prix, stock, actif.
"""
import django_filters as filters

from .models import Product


class ProductFilter(filters.FilterSet):
    """Filtres disponibles sur /api/products/."""

    category = filters.NumberFilter(field_name="category_id")
    min_price = filters.NumberFilter(field_name="price", lookup_expr="gte")
    max_price = filters.NumberFilter(field_name="price", lookup_expr="lte")
    in_stock = filters.BooleanFilter(method="filter_in_stock")

    class Meta:
        model = Product
        fields = ["category", "is_active", "min_price", "max_price", "in_stock"]

    def filter_in_stock(self, queryset, name, value):
        if value is True:
            return queryset.filter(stock__gt=0)
        if value is False:
            return queryset.filter(stock=0)
        return queryset