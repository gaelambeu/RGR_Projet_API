"""
OrderFlow — Tests ÉTAPE 3 : serializers + permissions.

Exécution :
    python manage.py shell < scripts/test_etape3.py
"""
from types import SimpleNamespace

from django.contrib.auth import get_user_model

from accounts.models import Address
from accounts.serializers import AddressSerializer, UserCreateSerializer, UserSerializer
from api.permissions import (
    IsAdminOrReadOnly,
    IsCustomer,
    IsOrderEditable,
    IsOwnerOrStaff,
    IsStaffOrReadOnly,
)
from cart.models import Cart, CartItem
from cart.serializers import CartItemSerializer
from catalog.models import Category, Product
from catalog.serializers import CategorySerializer, ProductSerializer
from orders.models import Order, OrderItem
from orders.serializers import OrderSerializer

User = get_user_model()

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


def make_request(user, method="GET"):
    """
    Fabrique un faux objet request minimal pour les permissions.

    `SimpleNamespace` suffit car nos permissions n'utilisent que :
    - request.user
    - request.method
    """
    return SimpleNamespace(user=user, method=method)


print("\n" + "=" * 60)
print("  ORDERFLOW — Tests ÉTAPE 3 (serializers + permissions)")
print("=" * 60 + "\n")

# ---- [0] Imports ----
print("[0] Tous les imports sont OK\n")

# ---- [1] User serializers ----
print("[1] User serializers...")
u_data = {
    "username": "new_customer",
    "email": "new@example.com",
    "password": "SuperPass123!",
    "password_confirm": "SuperPass123!",
    "phone": "+33612345678",
}
s = UserCreateSerializer(data=u_data)
check("UserCreateSerializer valide", s.is_valid(), str(s.errors))

bad_data = dict(u_data, password_confirm="different")
s2 = UserCreateSerializer(data=bad_data)
check("Mots de passe différents rejetés", not s2.is_valid())

u = User.objects.create_user(
    username="existing_customer", email="ex@example.com",
    password="Pass1234!", role="customer",
)
read_ser = UserSerializer(u)
check("UserSerializer lit le username", read_ser.data["username"] == "existing_customer")
check("UserSerializer a role_display", "role_display" in read_ser.data)
check("UserSerializer n'expose pas password", "password" not in read_ser.data)

# ---- [2] Address serializer ----
print("\n[2] Address serializer...")
a_data = {"label": "Maison", "street": "1 rue X", "city": "Lyon", "postal_code": "69001"}
req = make_request(u)
s3 = AddressSerializer(data=a_data, context={"request": req})
check("AddressSerializer valide", s3.is_valid(), str(s3.errors))
if s3.is_valid():
    addr = s3.save()
    check("Address créée avec user=request.user", addr.user == u)
    check("1ʳᵉ adresse is_default=True", addr.is_default is True)

# ---- [3] Catalog serializers ----
print("\n[3] Catalog serializers...")
cat = Category.objects.create(name="Laptops")
check("CategorySerializer expose slug", "slug" in CategorySerializer(cat).data)

p_data = {
    "name": "MacBook Pro", "sku": "mbp-14-2025", "price": "2499.00",
    "stock": 5, "category": cat.id, "is_active": True,
}
s4 = ProductSerializer(data=p_data)
check("ProductSerializer valide", s4.is_valid(), str(s4.errors))
if s4.is_valid():
    prod = s4.save()
    check("SKU normalisé en MAJUSCULES", prod.sku == "MBP-14-2025")

bad_price = dict(p_data, sku="bad-price", price="0.00")
s5 = ProductSerializer(data=bad_price)
check("Prix ≤ 0 rejeté", not s5.is_valid())

# ---- [4] Cart serializers ----
print("\n[4] Cart serializers...")
cart = Cart.objects.create(user=u)
ci_data = {"product": prod.id, "quantity": 2}
s6 = CartItemSerializer(data=ci_data, context={"request": req})
check("CartItemSerializer valide", s6.is_valid(), str(s6.errors))

too_much = {"product": prod.id, "quantity": 999}
s7 = CartItemSerializer(data=too_much, context={"request": req})
check("Quantité > stock rejetée", not s7.is_valid())

# ---- [5] Orders serializers ----
print("\n[5] Orders serializers...")
order = Order.objects.create(customer=u, shipping_address=addr)
read_order = OrderSerializer(order)
check("OrderSerializer a 'items'", "items" in read_order.data)
check("OrderSerializer a 'total_amount' read_only",
      "total_amount" in OrderSerializer.Meta.read_only_fields)
check("OrderSerializer a 'reference'", read_order.data["reference"].startswith("ORD-"))

# ---- [6] Permissions ----
print("\n[6] Permissions...")

# Créer des users avec rôles variés
staff = User.objects.create_user(
    username="staff1", email="s@e.com", password="x", role="staff"
)
admin = User.objects.create_user(
    username="admin1", email="a@e.com", password="x", role="admin"
)
other_customer = User.objects.create_user(
    username="other", email="o@e.com", password="x", role="customer"
)

# -- IsCustomer --
p = IsCustomer()
check("IsCustomer OK pour customer",
      p.has_permission(make_request(u), None) is True)
check("IsCustomer refuse staff",
      p.has_permission(make_request(staff), None) is False)
check("IsCustomer refuse admin",
      p.has_permission(make_request(admin), None) is False)

# -- IsStaffOrReadOnly --
p = IsStaffOrReadOnly()
check("IsStaffOrReadOnly OK en GET anonyme",
      p.has_permission(make_request(None, "GET"), None) is True)
check("IsStaffOrReadOnly refuse POST customer",
      p.has_permission(make_request(u, "POST"), None) is False)
check("IsStaffOrReadOnly OK POST staff",
      p.has_permission(make_request(staff, "POST"), None) is True)
check("IsStaffOrReadOnly OK POST admin",
      p.has_permission(make_request(admin, "POST"), None) is True)

# -- IsAdminOrReadOnly --
p = IsAdminOrReadOnly()
check("IsAdminOrReadOnly OK en GET anonyme",
      p.has_permission(make_request(None, "GET"), None) is True)
check("IsAdminOrReadOnly refuse POST staff",
      p.has_permission(make_request(staff, "POST"), None) is False)
check("IsAdminOrReadOnly OK POST admin",
      p.has_permission(make_request(admin, "POST"), None) is True)

# -- IsOwnerOrStaff --
p = IsOwnerOrStaff()
check("IsOwnerOrStaff OK pour owner",
      p.has_object_permission(make_request(u), None, addr) is True)
check("IsOwnerOrStaff refuse autre customer",
      p.has_object_permission(make_request(other_customer), None, addr) is False)
check("IsOwnerOrStaff OK pour staff",
      p.has_object_permission(make_request(staff), None, addr) is True)
check("IsOwnerOrStaff OK pour admin",
      p.has_object_permission(make_request(admin), None, addr) is True)

# -- IsOrderEditable --
p = IsOrderEditable()
check("IsOrderEditable OK sur order pending",
      p.has_object_permission(make_request(u, "PATCH"), None, order) is True)
order.status = "paid"
check("IsOrderEditable refuse order paid",
      p.has_object_permission(make_request(u, "PATCH"), None, order) is False)
order.status = "shipped"
check("IsOrderEditable refuse order shipped",
      p.has_object_permission(make_request(u, "PATCH"), None, order) is False)
# SAFE_METHODS : doit toujours passer
order.status = "paid"
check("IsOrderEditable OK en GET sur order paid",
      p.has_object_permission(make_request(u, "GET"), None, order) is True)

# ---- [7] Nettoyage ----
print("\n[7] Nettoyage...")
OrderItem.objects.all().delete()
Order.objects.all().delete()
CartItem.objects.all().delete()
Cart.objects.all().delete()
Address.objects.all().delete()
Product.objects.all().delete()
Category.objects.all().delete()
User.objects.all().delete()
print("    ✓ Base nettoyée")

# ---- Résumé ----
print("\n" + "=" * 60)
total = passed + failed
if failed == 0:
    print(f"✅ {passed}/{total} tests PASSÉS")
else:
    print(f"❌ {failed}/{total} tests ÉCHOUÉS")
    for e in errors:
        print(f"   - {e}")
print("=" * 60 + "\n")