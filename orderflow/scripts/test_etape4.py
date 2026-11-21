"""
OrderFlow — Tests ÉTAPE 4 : signaux, services, checkout.

Exécution :
    python manage.py shell < scripts/test_etape4.py
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import ValidationError as DRFValidationError

from accounts.models import Address
from cart.models import Cart, CartItem
from cart.services import checkout
from catalog.models import Category, Product
from orders.models import Order, OrderItem, Payment
from orders.services import cancel_order, deliver_order, pay_order, ship_order

User = get_user_model()

# Exception combinée : un service peut lever l'une ou l'autre
BusinessError = (DjangoValidationError, DRFValidationError)

passed = 0
failed = 0
errors = []


def check(name, condition, msg=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"    ✓ {name}")
    else:
        failed += 1
        errors.append(f"{name}: {msg}")
        print(f"    ✗ {name} → {msg}")


def clean_db():
    OrderItem.objects.all().delete()
    Payment.objects.all().delete()
    Order.objects.all().delete()
    CartItem.objects.all().delete()
    Cart.objects.all().delete()
    Address.objects.all().delete()
    Product.objects.all().delete()
    Category.objects.all().delete()
    User.objects.all().delete()


print("\n" + "=" * 60)
print("  ORDERFLOW — Tests ÉTAPE 4 (signaux, services, checkout)")
print("=" * 60 + "\n")

exit_code = 1
try:
    clean_db()

    # ---- Setup ----
    print("[0] Setup (users, produits)...")
    u1 = User.objects.create_user(
        username="cust1", email="c1@e.com", password="x", role="customer"
    )
    u2 = User.objects.create_user(
        username="cust2", email="c2@e.com", password="x", role="customer"
    )
    cat = Category.objects.create(name="Test")
    p1 = Product.objects.create(
        name="P1", sku="P1", price=Decimal("10.00"), stock=50, category=cat
    )
    p2 = Product.objects.create(
        name="P2", sku="P2", price=Decimal("25.00"), stock=20, category=cat
    )
    addr1 = Address.objects.create(
        user=u1, label="Home1", street="1 rue X", city="Paris", postal_code="75001"
    )
    addr2 = Address.objects.create(
        user=u2, label="Home2", street="2 rue Y", city="Lyon", postal_code="69001"
    )
    check("Setup OK", all([u1.pk, u2.pk, p1.pk, p2.pk, addr1.pk, addr2.pk]))

    # ---- [1] R2 : signal recalcul total ----
    print("\n[1] R2 : recalcul total via signaux...")
    order = Order.objects.create(customer=u1, shipping_address=addr1)
    check("Order créée total=0", order.total_amount == Decimal("0.00"))

    oi1 = OrderItem.objects.create(
        order=order, product=p1, quantity=2, unit_price=p1.price
    )
    order.refresh_from_db()
    check(
        "1 item → total=20.00 (post_save)",
        order.total_amount == Decimal("20.00"),
        f"obtenu {order.total_amount}",
    )

    oi2 = OrderItem.objects.create(
        order=order, product=p2, quantity=1, unit_price=p2.price
    )
    order.refresh_from_db()
    check(
        "2 items → total=45.00",
        order.total_amount == Decimal("45.00"),
        f"obtenu {order.total_amount}",
    )

    oi1.quantity = 5
    oi1.save()
    order.refresh_from_db()
    check(
        "Update quantité → total=75.00",
        order.total_amount == Decimal("75.00"),
        f"obtenu {order.total_amount}",
    )

    oi2.delete()
    order.refresh_from_db()
    check(
        "Delete item → total=50.00 (post_delete)",
        order.total_amount == Decimal("50.00"),
        f"obtenu {order.total_amount}",
    )

    OrderItem.objects.all().delete()
    Order.objects.all().delete()

    # ---- [2] R6 : checkout nominal ----
    print("\n[2] R6 : checkout nominal...")
    cart1 = Cart.objects.create(user=u1)
    CartItem.objects.create(cart=cart1, product=p1, quantity=2)  # 20€
    CartItem.objects.create(cart=cart1, product=p2, quantity=1)  # 25€

    stock_p1_before = p1.stock
    stock_p2_before = p2.stock

    order = checkout(
        cart=cart1, shipping_address_id=addr1.pk, payment_method="card"
    )
    check("Order créée", order.pk is not None)
    check("Reference générée", order.reference.startswith("ORD-"))
    check("Statut = pending", order.status == "pending")
    check(
        "Total = 45.00",
        order.total_amount == Decimal("45.00"),
        f"obtenu {order.total_amount}",
    )
    check("Panier vidé", cart1.items.count() == 0)

    p1.refresh_from_db()
    p2.refresh_from_db()
    check("Stock P1 décrémenté", p1.stock == stock_p1_before - 2)
    check("Stock P2 décrémenté", p2.stock == stock_p2_before - 1)

    item_p1 = order.items.get(product=p1)
    check("Snapshot prix P1 = 10.00", item_p1.unit_price == Decimal("10.00"))

    payment = Payment.objects.get(order=order)
    check("Payment créé", payment.pk is not None)
    check("Payment status=pending", payment.status == "pending")
    check(
        "Payment amount=45.00",
        payment.amount == Decimal("45.00"),
        f"obtenu {payment.amount}",
    )

    # ---- [3] R6 : checkout stock insuffisant → rollback ----
    print("\n[3] R6 : checkout stock insuffisant → rollback...")
    cart2 = Cart.objects.create(user=u2)
    CartItem.objects.create(cart=cart2, product=p1, quantity=999)

    orders_before = Order.objects.count()
    stock_p1_before = Product.objects.get(pk=p1.pk).stock

    try:
        checkout(cart=cart2, shipping_address_id=addr2.pk, payment_method="card")
        check("Checkout stock insuffisant rejeté", False, "aucune erreur")
    except BusinessError:
        check("ValidationError levée", True)

    check("Aucune Order créée (rollback)", Order.objects.count() == orders_before)
    check("Stock P1 inchangé", Product.objects.get(pk=p1.pk).stock == stock_p1_before)
    check("Panier u2 intact", cart2.items.count() == 1)

    # ---- [4] R6 : checkout panier vide ----
    print("\n[4] R6 : checkout panier vide...")
    cart1.refresh_from_db()
    check("Panier u1 vide après checkout", cart1.items.count() == 0)
    try:
        checkout(cart=cart1, shipping_address_id=addr1.pk, payment_method="card")
        check("Checkout panier vide rejeté", False)
    except BusinessError:
        check("Checkout panier vide rejeté", True)

    # ---- [5] Services : pay → ship → deliver ----
    print("\n[5] Services : pay → ship → deliver...")
    order = pay_order(order=order, payment_method="card")
    check("pay_order : statut=paid", order.status == "paid")
    payment = Payment.objects.get(order=order)
    check("Payment status=success", payment.status == "success")
    check("Payment paid_at renseigné", payment.paid_at is not None)

    order = ship_order(order=order)
    check("ship_order : statut=shipped", order.status == "shipped")

    order = deliver_order(order=order)
    check("deliver_order : statut=delivered", order.status == "delivered")

    # ---- [6] Service : cancel ----
    print("\n[6] Service : cancel...")
    order2 = Order.objects.create(customer=u1, shipping_address=addr1)
    OrderItem.objects.create(
        order=order2, product=p1, quantity=1, unit_price=p1.price
    )
    order2.refresh_from_db()
    order2 = cancel_order(order=order2)
    check("cancel_order : statut=cancelled", order2.status == "cancelled")

    try:
        cancel_order(order=order)  # order est delivered → interdit
        check("cancel depuis delivered interdit", False)
    except BusinessError:
        check("cancel depuis delivered interdit", True)

    # ---- [7] pay_order sur order déjà paid ----
    print("\n[7] pay_order sur order déjà paid...")
    paid_order = Order.objects.create(customer=u1, shipping_address=addr1)
    OrderItem.objects.create(
        order=paid_order, product=p1, quantity=1, unit_price=p1.price
    )
    paid_order.refresh_from_db()
    pay_order(order=paid_order)
    try:
        pay_order(order=paid_order)
        check("Double pay rejeté", False)
    except BusinessError:
        check("Double pay rejeté", True)

finally:
    print("\n[8] Nettoyage final...")
    try:
        clean_db()
        print("    ✓ Base nettoyée")
    except Exception as e:
        print(f"    ⚠ Erreur nettoyage : {e}")

    print("\n" + "=" * 60)
    total = passed + failed
    if failed == 0:
        print(f"✅ {passed}/{total} tests PASSÉS")
        exit_code = 0
    else:
        print(f"❌ {failed}/{total} tests ÉCHOUÉS")
        for e in errors:
            print(f"   - {e}")
    print("=" * 60 + "\n")

import sys
sys.exit(exit_code)