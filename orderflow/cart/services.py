"""
OrderFlow — Services métier du panier.

Contient :
- checkout() : transforme un panier en commande (R6), atomiquement.
"""
from decimal import Decimal

from django.db import transaction
from django.db.models import F, Sum
from rest_framework.exceptions import ValidationError

from accounts.models import Address
from catalog.models import Product
from orders.models import Order, OrderItem, Payment

from .models import Cart


def checkout(
    *,
    cart: Cart,
    shipping_address_id: int,
    payment_method: str,
) -> Order:
    """
    Transforme le panier en commande, atomiquement.

    Étapes :
    1. Valider panier non vide, adresse, méthode de paiement.
    2. Verrouiller les produits (select_for_update).
    3. Vérifier stock.
    4. Créer Order + OrderItem (snapshot prix + line_total calculé).
    5. Recalculer Order.total_amount via Sum("line_total").
    6. Décrémenter stock (F() atomique).
    7. Créer Payment initial (pending).
    8. Vider panier.

    Lève
    ----
    ValidationError (DRF, → HTTP 400)
        - panier vide
        - adresse invalide
        - stock insuffisant
        - méthode de paiement invalide
    """
    items = list(cart.items.select_related("product").order_by("product_id"))

    if not items:
        raise ValidationError({"detail": "Le panier est vide."})

    try:
        shipping_address = Address.objects.get(
            pk=shipping_address_id, user=cart.user
        )
    except Address.DoesNotExist:
        raise ValidationError(
            {"shipping_address": "Adresse de livraison invalide."}
        )

    if payment_method not in dict(Payment.Method.choices):
        raise ValidationError(
            {"payment_method": f"Méthode de paiement invalide : {payment_method}."}
        )

    with transaction.atomic():
        # 1. Verrouiller les produits et vérifier le stock
        product_ids = [item.product_id for item in items]
        locked_products = (
            Product.objects.select_for_update().filter(pk__in=product_ids)
        )
        products_by_id = {p.pk: p for p in locked_products}

        for item in items:
            product = products_by_id.get(item.product_id)
            if product is None or not product.is_active:
                raise ValidationError(
                    {"detail": f"Produit indisponible : {item.product.name}."}
                )
            if product.stock < item.quantity:
                raise ValidationError(
                    {
                        "detail": (
                            f"Stock insuffisant pour '{product.name}': "
                            f"demandé {item.quantity}, disponible {product.stock}."
                        )
                    }
                )

        # 2. Créer la commande
        order = Order.objects.create(
            customer=cart.user,
            shipping_address=shipping_address,
            status=Order.Status.PENDING,
            total_amount=Decimal("0.00"),
        )

        # 3. Créer les OrderItem (snapshot prix + line_total explicite)
        order_items = []
        for item in items:
            product = products_by_id[item.product_id]
            oi = OrderItem(
                order=order,
                product=product,
                quantity=item.quantity,
                unit_price=product.price,
            )
            oi.compute_line_total()  # ← crucial : bulk_create contourne save()
            order_items.append(oi)
        OrderItem.objects.bulk_create(order_items)

        # 4. Recalculer total_amount (bulk_create ne déclenche pas les signaux)
        total = (
            OrderItem.objects.filter(order=order)
            .aggregate(total=Sum("line_total"))["total"]
            or Decimal("0.00")
        )
        Order.objects.filter(pk=order.pk).update(total_amount=total)
        order.refresh_from_db()

        # 5. Décrémenter stock (F() atomique)
        for item in items:
            Product.objects.filter(pk=item.product_id).update(
                stock=F("stock") - item.quantity
            )

        # 6. Payment initial
        Payment.objects.create(
            order=order,
            method=payment_method,
            status=Payment.Status.PENDING,
            amount=order.total_amount,
        )

        # 7. Vider panier
        cart.items.all().delete()

        order.refresh_from_db()
        return order