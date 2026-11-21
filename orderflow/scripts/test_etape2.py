"""
OrderFlow — Suite de tests d'intégration (ÉTAPE 2).

Valide la logique métier des 9 modèles :
- R1 : line_total calculé (CartItem, OrderItem)
- R2 : recalcul total_amount (sera testé ÉTAPE 4 avec signaux)
- R4 : machine à états Order
- R5 : is_editable après paid
- R7 : isolation customer (préparation)
- R8 : reference auto-générée

Exécution :
    python manage.py shell < scripts/test_etape2.py

Sortie : code retour 0 si tous les tests passent, 1 sinon.
"""
import sys
import traceback
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from accounts.models import Address
from cart.models import Cart, CartItem
from catalog.models import Category, Product
from orders.models import Order, OrderItem

User = get_user_model()

# ==============================================================
# Petit framework de test (assertions enrichies + compteur)
# ==============================================================
class TestRunner:
    """Mini-runner : comptabilise les tests, formate la sortie."""

    def __init__(self) -> None:
        self.passed: int = 0
        self.failed: int = 0
        self.errors: list[str] = []

    def ok(self, name: str) -> None:
        self.passed += 1
        print(f"    \033[92m✓\033[0m {name}")

    def fail(self, name: str, error: Exception) -> None:
        self.failed += 1
        self.errors.append(f"{name}: {error}")
        print(f"    \033[91m✗\033[0m {name} → {error}")

    def check(self, name: str, condition: bool, message: str = "") -> None:
        """Assertion avec sortie propre (pas de plantage brutal)."""
        if condition:
            self.ok(name)
        else:
            self.fail(name, AssertionError(message or "condition fausse"))

    def summary(self) -> int:
        total = self.passed + self.failed
        print("\n" + "=" * 60)
        if self.failed == 0:
            print(f"\033[92m✅ {self.passed}/{total} tests PASSÉS\033[0m")
        else:
            print(f"\033[91m❌ {self.failed}/{total} tests ÉCHOUÉS\033[0m")
            for err in self.errors:
                print(f"   - {err}")
        print("=" * 60 + "\n")
        return 0 if self.failed == 0 else 1


runner = TestRunner()


# ==============================================================
# Helpers de nettoyage (idempotent, isolé)
# ==============================================================
def clean_database() -> None:
    """Supprime toutes les données dans le bon ordre (FK respectées)."""
    OrderItem.objects.all().delete()
    Order.objects.all().delete()
    CartItem.objects.all().delete()
    Cart.objects.all().delete()
    Address.objects.all().delete()
    Product.objects.all().delete()
    Category.objects.all().delete()
    User.objects.all().delete()


# ==============================================================
# Début des tests
# ==============================================================
print("\n" + "=" * 60)
print("  ORDERFLOW — Tests d'intégration ÉTAPE 2 (logique métier)")
print("=" * 60 + "\n")

exit_code = 1
try:
    # ------------------------------------------------------------------
    # [0] Préparation
    # ------------------------------------------------------------------
    print("[0] Nettoyage préalable...")
    clean_database()
    runner.ok("Base vidée")

    # ------------------------------------------------------------------
    # [1] Création User + helpers
    # ------------------------------------------------------------------
    print("\n[1] User (custom, rôles, helpers)...")
    u = User.objects.create_user(
        username="test_customer",
        email="test@example.com",
        password="testpass123",
        role=User.Role.CUSTOMER,
    )
    runner.check("User créé avec succès", u.pk is not None)
    runner.check("Rôle customer", u.role == "customer")
    runner.check("is_customer=True", u.is_customer is True)
    runner.check("is_staff_member=False", u.is_staff_member is False)
    runner.check("is_admin_role=False", u.is_admin_role is False)

    # ------------------------------------------------------------------
    # [2] Category slug auto
    # ------------------------------------------------------------------
    print("\n[2] Category (slug auto, unicité)...")
    cat = Category.objects.create(name="Smartphones")
    runner.check("Slug auto-généré", cat.slug == "smartphones")

    # Test unicité du slug : créer une catégorie avec même nom
    try:
        Category.objects.create(name="Smartphones")
        runner.fail("Nom unique respecté", AssertionError("doublon accepté"))
    except Exception:
        runner.ok("Nom unique respecté (IntegrityError)")

    # ------------------------------------------------------------------
    # [3] Product
    # ------------------------------------------------------------------
    print("\n[3] Product (in_stock, validation prix)...")
    p = Product.objects.create(
        name="iPhone 15",
        sku="IPHONE-15-BLK",
        price=Decimal("999.00"),
        stock=10,
        category=cat,
    )
    runner.check("Produit créé", p.pk is not None)
    runner.check("in_stock=True (stock>0)", p.in_stock is True)

    # Produit hors stock
    p_zero = Product.objects.create(
        name="iPhone 15 (rupture)",
        sku="IPHONE-15-ZERO",
        price=Decimal("999.00"),
        stock=0,
        category=cat,
    )
    runner.check("in_stock=False (stock=0)", p_zero.in_stock is False)

    # ------------------------------------------------------------------
    # [4] Address (is_default auto + unicité par user)
    # ------------------------------------------------------------------
    print("\n[4] Address (is_default auto + unicité)...")
    addr = Address.objects.create(
        user=u,
        label="Domicile",
        street="1 rue de la Paix",
        city="Paris",
        postal_code="75001",
    )
    runner.check("1ʳᵉ adresse is_default=True (self)", addr.is_default is True)

    # Vérification en base (anti-bug QuerySet.update)
    addr.refresh_from_db()
    runner.check("1ʳᵉ adresse is_default=True (BDD)", addr.is_default is True)

    # Deuxième adresse non par défaut → ne doit pas écraser la 1ʳᵉ
    addr2 = Address.objects.create(
        user=u,
        label="Bureau",
        street="2 avenue Foch",
        city="Paris",
        postal_code="75116",
    )
    addr.refresh_from_db()
    addr2.refresh_from_db()
    runner.check("2ᵉ adresse is_default=False", addr2.is_default is False)
    runner.check("1ʳᵉ adresse reste is_default=True", addr.is_default is True)

    # Troisième adresse marquée par défaut → doit retirer le flag de la 1ʳᵉ
    addr3 = Address.objects.create(
        user=u,
        label="Vacances",
        street="3 plage de Nice",
        city="Nice",
        postal_code="06000",
        is_default=True,
    )
    addr.refresh_from_db()
    addr3.refresh_from_db()
    runner.check("3ᵉ adresse devient is_default=True", addr3.is_default is True)
    runner.check("1ʳᵉ adresse passe is_default=False", addr.is_default is False)

    # ------------------------------------------------------------------
    # [5] Cart + CartItem (R1 : line_total)
    # ------------------------------------------------------------------
    print("\n[5] Cart + CartItem (R1 line_total)...")
    cart = Cart.objects.create(user=u)
    runner.check("Cart OneToOne user", cart.pk is not None)

    ci = CartItem.objects.create(cart=cart, product=p, quantity=2)
    runner.check(
        "line_total = 2 × 999 = 1998",
        ci.line_total == 1998.0,
    )

    # Unicité (cart, product)
    try:
        CartItem.objects.create(cart=cart, product=p, quantity=1)
        runner.fail("Unicité (cart, product)", AssertionError("doublon accepté"))
    except Exception:
        runner.ok("Unicité (cart, product) respectée")

    # ------------------------------------------------------------------
    # [6] Order (R8 : reference auto)
    # ------------------------------------------------------------------
    print("\n[6] Order (R8 reference auto)...")
    order1 = Order.objects.create(customer=u, shipping_address=addr3)
    runner.check("Reference générée", order1.reference.startswith("ORD-"))
    runner.check("Reference format ORD-YYYY-NNNNN", len(order1.reference) == 14)
    runner.check("Statut initial pending", order1.status == Order.Status.PENDING)

    order2 = Order.objects.create(customer=u, shipping_address=addr3)
    runner.check(
        "Reference incrémentée",
        order2.reference != order1.reference,
    )
    runner.check(
        "Compteur +1",
        int(order2.reference.split("-")[-1]) == int(order1.reference.split("-")[-1]) + 1,
    )

    # ------------------------------------------------------------------
    # [7] OrderItem (R1 : line_total + snapshot prix)
    # ------------------------------------------------------------------
    print("\n[7] OrderItem (R1 line_total + snapshot prix)...")
    oi = OrderItem.objects.create(
        order=order1, product=p, quantity=3, unit_price=p.price,
    )
    runner.check("line_total = 3 × 999 = 2997", oi.line_total == Decimal("2997.00"))
    runner.check("unit_price snapshot", oi.unit_price == Decimal("999.00"))

    # === Test CRUCIAL : snapshot survit au changement de prix produit ===
    old_price = p.price
    p.price = Decimal("1099.00")
    p.save()
    oi.refresh_from_db()
    runner.check(
        "Snapshot préservé après changement prix produit",
        oi.unit_price == old_price,
    )
    p.price = old_price  # restauration
    p.save()

    # ------------------------------------------------------------------
    # [8] Machine à états (R4) — transitions valides et invalides
    # ------------------------------------------------------------------
    print("\n[8] Machine à états (R4)...")
    runner.check("pending→paid autorisé", order1.can_transition_to("paid") is True)
    runner.check("pending→shipped interdit", order1.can_transition_to("shipped") is False)
    runner.check("pending→delivered interdit", order1.can_transition_to("delivered") is False)
    runner.check("pending→cancelled autorisé", order1.can_transition_to("cancelled") is True)

    # Transition valide : pending → paid
    order1.transition_to("paid")
    order1.refresh_from_db()
    runner.check("pending→paid réussie", order1.status == Order.Status.PAID)

    # Transition valide : paid → shipped
    order1.transition_to("shipped")
    order1.refresh_from_db()
    runner.check("paid→shipped réussie", order1.status == Order.Status.SHIPPED)

    # Transition valide : shipped → delivered
    order1.transition_to("delivered")
    order1.refresh_from_db()
    runner.check("shipped→delivered réussie", order1.status == Order.Status.DELIVERED)

    # Transition invalide : delivered → paid
    try:
        order1.transition_to("paid")
        runner.fail("delivered→paid interdit", AssertionError("aurait dû lever"))
    except ValidationError:
        runner.ok("delivered→paid interdit (ValidationError)")

    # Test cancelled depuis pending
    order3 = Order.objects.create(customer=u, shipping_address=addr3)
    order3.transition_to("cancelled")
    order3.refresh_from_db()
    runner.check("pending→cancelled réussie", order3.status == Order.Status.CANCELLED)

    # Test cancelled interdit depuis delivered
    try:
        order1.transition_to("cancelled")
        runner.fail("delivered→cancelled interdit", AssertionError("aurait dû lever"))
    except ValidationError:
        runner.ok("delivered→cancelled interdit")

    # ------------------------------------------------------------------
    # [9] is_editable (R5)
    # ------------------------------------------------------------------
    print("\n[9] is_editable (R5)...")
    order4 = Order.objects.create(customer=u, shipping_address=addr3)
    runner.check("pending → is_editable=True", order4.is_editable is True)
    order4.transition_to("paid")
    runner.check("paid → is_editable=False", order4.is_editable is False)

    # ------------------------------------------------------------------
    # [10] Préparation R7 : isolation customer (création 2ᵉ user)
    # ------------------------------------------------------------------
    print("\n[10] Préparation isolation customer (R7)...")
    u2 = User.objects.create_user(
        username="test_customer2",
        email="test2@example.com",
        password="testpass123",
        role=User.Role.CUSTOMER,
    )
    runner.check("2ᵉ user créé", u2.pk is not None)

    # Chaque customer a ses propres commandes
    runner.check(
        "User1 a ses commandes",
        Order.objects.filter(customer=u).count() > 0,
    )
    runner.check(
        "User2 n'a aucune commande",
        Order.objects.filter(customer=u2).count() == 0,
    )

finally:
    # ------------------------------------------------------------------
    # Nettoyage TOUJOURS exécuté (même si une assertion plante)
    # ------------------------------------------------------------------
    print("\n[11] Nettoyage final (try/finally)...")
    try:
        clean_database()
        print("    ✓ Base nettoyée proprement")
    except Exception as e:
        print(f"    ⚠ Erreur de nettoyage : {e}")

    exit_code = runner.summary()

# Sortie propre avec code de retour (utile pour CI/CD)
sys.exit(exit_code)