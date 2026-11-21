"""
OrderFlow — Serializers du domaine Catalogue.

- CategorySerializer : CRUD catégorie (slug read-only).
- ProductSerializer : CRUD produit (validations prix + stock).
- ProductListSerializer : version allégée pour les listes (perf).
"""
from rest_framework import serializers

from .models import Category, Product


class CategorySerializer(serializers.ModelSerializer):
    """Catégorie hiérarchique. `slug` est auto-généré côté modèle."""

    parent_name = serializers.CharField(source="parent.name", read_only=True)

    class Meta:
        model = Category
        fields = (
            "id",
            "name",
            "slug",
            "parent",
            "parent_name",
            "description",
            "created_at",
        )
        read_only_fields = ("id", "slug", "created_at")


class ProductSerializer(serializers.ModelSerializer):
    """Produit complet avec validations métier."""

    category_name = serializers.CharField(source="category.name", read_only=True)
    in_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = Product
        fields = (
            "id",
            "name",
            "sku",
            "description",
            "price",
            "stock",
            "is_active",
            "category",
            "category_name",
            "in_stock",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "in_stock", "created_at", "updated_at")

    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError("Le prix doit être strictement positif.")
        return value

    def validate_stock(self, value):
        if value < 0:
            raise serializers.ValidationError("Le stock ne peut pas être négatif.")
        return value

    def validate_sku(self, value: str) -> str:
        """SKU unique insensible à la casse."""
        value = value.strip().upper()
        qs = Product.objects.filter(sku=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Ce SKU existe déjà.")
        return value


class ProductListSerializer(serializers.ModelSerializer):
    """Version allégée pour les listes (moins de champs, plus rapide)."""

    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Product
        fields = ("id", "name", "sku", "price", "stock", "is_active", "category_name")