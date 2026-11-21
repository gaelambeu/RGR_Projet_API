"""
OrderFlow — Modèles du domaine Catalogue.

Contient :
- Category : catégories hiérarchiques (auto-référencées).
- Product : produit vendu (prix, stock, SKU).
"""
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.text import slugify


class Category(models.Model):
    """Catégorie de produits, potentiellement imbriquée."""

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="children",
    )
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "catalog_category"
        verbose_name = "Catégorie"
        verbose_name_plural = "Catégories"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        """Génère un slug unique à partir du nom."""
        if not self.slug:
            base = slugify(self.name)[:100] or "category"
            slug = base
            counter = 1
            while Category.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                counter += 1
                slug = f"{base}-{counter}"
            self.slug = slug
        super().save(*args, **kwargs)


class Product(models.Model):
    """Produit du catalogue OrderFlow."""

    name = models.CharField(max_length=200)
    sku = models.CharField(
        max_length=50,
        unique=True,
        help_text="Référence unique du produit (Stock Keeping Unit).",
    )
    description = models.TextField(blank=True)
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
        help_text="Prix unitaire en euros (doit être > 0).",
    )
    stock = models.PositiveIntegerField(
        default=0,
        help_text="Quantité disponible en stock.",
    )
    is_active = models.BooleanField(
        default=True,
        help_text="Produit visible et commandable.",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "catalog_product"
        verbose_name = "Produit"
        verbose_name_plural = "Produits"
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} [{self.sku}]"

    @property
    def in_stock(self) -> bool:
        return self.stock > 0 and self.is_active