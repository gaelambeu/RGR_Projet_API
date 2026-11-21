"""
OrderFlow — Signaux du domaine Commandes.

R2 : recalcul automatique de Order.total_amount à chaque mutation
d'un OrderItem (save / delete).

Note : signaux synchrones, dans la même transaction que l'appelant.
Pour des traitements lourds, préférer Celery.
"""
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import OrderItem


def _recalculate_order_total(order):
    """
    Recalcule Order.total_amount = sum(item.line_total).

    Utilise une agrégation SQL (Sum) pour éviter de charger tous les
    items en Python (performance sur commandes à forte cardinalité).
    """
    from django.db.models import Sum
    from decimal import Decimal

    total = (
        order.items.aggregate(total=Sum("line_total"))["total"]
        or Decimal("0.00")
    )
    # Update direct pour éviter de re-déclencher save() d'Order
    # (qui elle-même n'a pas de signal mais c'est plus sûr).
    order.__class__.objects.filter(pk=order.pk).update(total_amount=total)


@receiver(post_save, sender=OrderItem)
def order_item_saved(sender, instance: OrderItem, **kwargs):
    """Déclenché à chaque création / mise à jour d'un OrderItem."""
    _recalculate_order_total(instance.order)


@receiver(post_delete, sender=OrderItem)
def order_item_deleted(sender, instance: OrderItem, **kwargs):
    """Déclenché à chaque suppression d'un OrderItem."""
    _recalculate_order_total(instance.order)