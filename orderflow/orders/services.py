"""
OrderFlow — Services métier des commandes.
"""
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Order, Payment


def pay_order(*, order: Order, payment_method: str = "card") -> Order:
    """Passe la commande de `pending` à `paid` + valide le Payment."""
    if order.status != Order.Status.PENDING:
        raise ValidationError(
            {"detail": f"Impossible de payer une commande '{order.status}'."}
        )

    with transaction.atomic():
        payment, _ = Payment.objects.get_or_create(
            order=order,
            defaults={
                "method": payment_method,
                "amount": order.total_amount,
            },
        )
        payment.method = payment_method
        payment.status = Payment.Status.SUCCESS
        payment.paid_at = timezone.now()
        payment.save()

        order.transition_to(Order.Status.PAID)

    order.refresh_from_db()
    return order


def ship_order(*, order: Order) -> Order:
    order.transition_to(Order.Status.SHIPPED)
    order.refresh_from_db()
    return order


def deliver_order(*, order: Order) -> Order:
    order.transition_to(Order.Status.DELIVERED)
    order.refresh_from_db()
    return order


def cancel_order(*, order: Order) -> Order:
    order.transition_to(Order.Status.CANCELLED)
    order.refresh_from_db()
    return order