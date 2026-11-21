"""
OrderFlow — Endpoints de statistiques (bonus).

- GET /api/stats/sales/   (CA total, top produits)
- GET /api/stats/stock/   (produits en rupture)
"""
from decimal import Decimal

from django.db.models import Count, Sum
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from api.permissions import IsStaffOrAdmin
from catalog.models import Product
from orders.models import Order, OrderItem


@api_view(["GET"])
@permission_classes([IsAuthenticated, IsStaffOrAdmin])
def sales_stats(request):
    """Statistiques de ventes."""
    # CA total (commandes payées, expédiées, livrées)
    revenue = (
        Order.objects.filter(
            status__in=["paid", "shipped", "delivered"]
        ).aggregate(total=Sum("total_amount"))["total"]
        or Decimal("0.00")
    )

    # Top 5 produits vendus (par quantité)
    top_products = (
        OrderItem.objects.filter(order__status__in=["paid", "shipped", "delivered"])
        .values("product__name", "product__sku")
        .annotate(
            qty=Sum("quantity"),
            revenue=Sum("line_total"),
        )
        .order_by("-qty")[:5]
    )

    return Response(
        {
            "total_revenue": float(revenue),
            "orders_paid": Order.objects.filter(
                status__in=["paid", "shipped", "delivered"]
            ).count(),
            "top_products": list(top_products),
        }
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated, IsStaffOrAdmin])
def stock_stats(request):
    """Statistiques de stock."""
    out_of_stock = Product.objects.filter(stock=0, is_active=True)
    low_stock = Product.objects.filter(stock__gt=0, stock__lt=10, is_active=True)

    return Response(
        {
            "out_of_stock_count": out_of_stock.count(),
            "out_of_stock": [
                {"sku": p.sku, "name": p.name} for p in out_of_stock[:20]
            ],
            "low_stock_count": low_stock.count(),
            "low_stock": [
                {"sku": p.sku, "name": p.name, "stock": p.stock}
                for p in low_stock[:20]
            ],
        }
    )