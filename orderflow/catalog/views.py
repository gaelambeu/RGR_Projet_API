"""
OrderFlow — Vues du domaine Catalogue.

- CategoryViewSet : /api/categories/ (lecture publique, écriture admin)
- ProductViewSet : /api/products/ (lecture publique, écriture staff)
"""
from rest_framework import viewsets
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import OrderingFilter, SearchFilter
from drf_spectacular.utils import extend_schema, extend_schema_view

from api.permissions import IsAdminOrReadOnly, IsStaffOrReadOnly
from .filters import ProductFilter  # créé ci-dessous
from .models import Category, Product
from .serializers import (
    CategorySerializer,
    ProductListSerializer,
    ProductSerializer,
)


@extend_schema_view(
    list=extend_schema(description="Liste des catégories (public)."),
    retrieve=extend_schema(description="Détail d'une catégorie (public)."),
    create=extend_schema(description="Créer une catégorie (admin)."),
    update=extend_schema(description="Modifier une catégorie (admin)."),
    destroy=extend_schema(description="Supprimer une catégorie (admin)."),
)
class CategoryViewSet(viewsets.ModelViewSet):
    """CRUD catégories (lecture publique, écriture admin)."""

    queryset = Category.objects.all().select_related("parent")
    serializer_class = CategorySerializer
    permission_classes = [IsAdminOrReadOnly]
    search_fields = ("name", "description")
    ordering_fields = ("name", "created_at")
    ordering = ("name",)


@extend_schema_view(
    list=extend_schema(description="Liste des produits (public, filtrable)."),
    retrieve=extend_schema(description="Détail d'un produit (public)."),
    create=extend_schema(description="Créer un produit (staff)."),
    update=extend_schema(description="Modifier un produit (staff)."),
    destroy=extend_schema(description="Supprimer un produit (admin)."),
)
class ProductViewSet(viewsets.ModelViewSet):
    """CRUD produits (lecture publique, écriture staff, suppression admin)."""

    queryset = Product.objects.all().select_related("category")
    permission_classes = [IsStaffOrReadOnly]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_class = ProductFilter
    search_fields = ("name", "sku", "description")
    ordering_fields = ("name", "price", "stock", "created_at")
    ordering = ("name",)

    def get_serializer_class(self):
        if self.action == "list":
            return ProductListSerializer
        return ProductSerializer

    def get_permissions(self):
        """DELETE réservé admin, autres écritures staff/admin."""
        if self.action == "destroy":
            from api.permissions import IsAdminOrReadOnly

            return [IsAdminOrReadOnly()]
        return super().get_permissions()