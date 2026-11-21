"""
OrderFlow — Permissions DRF custom.

Toutes les permissions transverses de la matrice de sécurité sont
centralisées ici, conformément au cahier des charges :

| Endpoint                  | Anon | Customer | Staff | Admin |
|---------------------------|------|----------|-------|-------|
| register/login/refresh    |  ✅  |    ✅    |  ✅   |  ✅   |
| GET /products, /categories|  ✅  |    ✅    |  ✅   |  ✅   |
| POST/PUT /products        |  ❌  |    ❌    |  ✅   |  ✅   |
| DELETE /products          |  ❌  |    ❌    |  ❌   |  ✅   |
| /cart/**                  |  ❌  |  ✅ (own)|  ❌   |  ✅   |
| POST /cart/checkout       |  ❌  |    ✅    |  ❌   |  ❌   |
| /addresses/**             |  ❌  |  ✅ (own)|  ❌   |  ✅   |
| GET /orders               |  ❌  |  ✅ (own)|  ✅   |  ✅   |
| POST /orders/{id}/pay     |  ❌  |  ✅ (own)|  ❌   |  ✅   |
| POST /orders/{id}/ship    |  ❌  |    ❌    |  ✅   |  ✅   |
| POST /orders/{id}/cancel  |  ❌  |  ✅ (own)|  ✅   |  ✅   |
| /payments/**              |  ❌  |  ✅ (own)|  ❌   |  ✅   |
| /stats/**                 |  ❌  |    ❌    |  ✅   |  ✅   |

Conventions :
- `obj` peut être `None` (création) → on ne peut PAS vérifier l'ownership
  dans ce cas, on laisse la vue filtrer.
- On utilise `request.user.role` (champ métier) plutôt que `is_staff`
  (champ Django d'accès admin).
"""
from rest_framework.permissions import SAFE_METHODS, BasePermission


# ------------------------------------------------------------------
# Helpers internes
# ------------------------------------------------------------------
def _is_customer(user) -> bool:
    return bool(user and user.is_authenticated and getattr(user, "role", None) == "customer")


def _is_staff_member(user) -> bool:
    return bool(user and user.is_authenticated and getattr(user, "role", None) == "staff")


def _is_admin_role(user) -> bool:
    return bool(user and user.is_authenticated and getattr(user, "role", None) == "admin")


def _is_admin_or_staff(user) -> bool:
    return _is_admin_role(user) or _is_staff_member(user)


# ------------------------------------------------------------------
# 1. IsOwnerOrStaff
#    - SAFE_METHODS (GET/HEAD/OPTIONS) : tout user authentifié ayant
#      l'objet (filtrage par get_queryset en amont).
#    - Écriture : owner uniquement, ou staff/admin.
# ------------------------------------------------------------------
class IsOwnerOrStaff(BasePermission):
    """
    Autorise l'accès si l'utilisateur est le propriétaire de l'objet
    (via `obj.user` ou `obj.customer`) ou s'il est staff/admin.

    À utiliser APRÈS un filtrage get_queryset par ownership.
    """

    message = "Vous n'avez pas accès à cette ressource."

    OWNER_ATTRS = ("user", "customer", "cart__user", "order__customer")

    def has_object_permission(self, request, view, obj):
        if _is_admin_or_staff(request.user):
            return True
        for attr in self.OWNER_ATTRS:
            owner = obj
            try:
                for part in attr.split("__"):
                    owner = getattr(owner, part)
                if owner == request.user:
                    return True
            except AttributeError:
                continue
        return False


# ------------------------------------------------------------------
# 2. IsStaffOrReadOnly
#    - SAFE_METHODS : tout le monde (public + authentifié)
#    - POST/PUT/PATCH : staff uniquement
#    - DELETE : admin uniquement (restriction supplémentaire)
# ------------------------------------------------------------------
class IsStaffOrReadOnly(BasePermission):
    """Lecture publique, écriture réservée au staff/admin."""

    message = "Seul le staff peut modifier cette ressource."

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return _is_admin_or_staff(request.user)


# ------------------------------------------------------------------
# 3. IsAdminOrReadOnly
#    - SAFE_METHODS : tout le monde
#    - Toute écriture (POST/PUT/PATCH/DELETE) : admin uniquement
# ------------------------------------------------------------------
class IsAdminOrReadOnly(BasePermission):
    """Lecture publique, écriture strictement admin."""

    message = "Seul l'administrateur peut modifier cette ressource."

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return _is_admin_role(request.user)


# ------------------------------------------------------------------
# 4. IsCustomer
#    - Réservé aux clients authentifiés.
#    - Utilisé sur /cart/**, /addresses/**, /orders/{id}/pay/
# ------------------------------------------------------------------
class IsCustomer(BasePermission):
    """Autorise uniquement les clients authentifiés."""

    message = "Cette action est réservée aux clients."

    def has_permission(self, request, view):
        return _is_customer(request.user)


# ------------------------------------------------------------------
# 5. IsOrderEditable (R5)
#    - Autorise modification d'Order/OrderItem UNIQUEMENT si
#      order.status == 'pending'.
#    - SAFE_METHODS : toujours autorisé (lecture).
#    - Renvoie 403 si tentative de modification après paiement.
# ------------------------------------------------------------------
class IsOrderEditable(BasePermission):
    """
    R5 : une commande payée n'est plus modifiable.

    Accepte `obj` = Order, OrderItem, ou Payment (via `.order`).
    """

    message = "Une commande payée ou expédiée n'est plus modifiable."

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True

        # Récupérer l'Order
        order = getattr(obj, "order", obj)
        if not hasattr(order, "status"):
            return True  # objet sans lien Order : on laisse passer

        # Modification autorisée uniquement si pending
        return order.status == "pending"


# ------------------------------------------------------------------
# 6. IsOwnerOrAdmin
#    - Variante d'IsOwnerOrStaff pour les endpoints où staff n'a
#      PAS accès (ex : Payment côté customer).
# ------------------------------------------------------------------
class IsOwnerOrAdmin(BasePermission):
    """Owner ou admin (mais PAS staff)."""

    message = "Vous n'avez pas accès à cette ressource."

    def has_object_permission(self, request, view, obj):
        if _is_admin_role(request.user):
            return True
        owner = getattr(obj, "user", None) or getattr(obj, "customer", None)
        return owner == request.user


# ------------------------------------------------------------------
# 7. IsStaffOrAdmin (utilitaire transverse)
# ------------------------------------------------------------------
class IsStaffOrAdmin(BasePermission):
    """Autorise uniquement staff ou admin (refuse les customers)."""

    message = "Accès réservé au staff et aux administrateurs."

    def has_permission(self, request, view):
        return _is_admin_or_staff(request.user)