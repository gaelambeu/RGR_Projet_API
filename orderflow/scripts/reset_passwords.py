"""
OrderFlow — Réinitialise les mots de passe des utilisateurs de démo.

À exécuter APRÈS `python manage.py loaddata fixtures/*.json`.

Exécution :
    python manage.py shell < scripts/reset_passwords.py
"""
from django.contrib.auth import get_user_model

User = get_user_model()

PASSWORDS = {
    "admin": "Admin123!",
    "staff_marc": "Staff123!",
    "alice": "Alice123!",
    "bob": "Bob123!",
}

print("\n=== Reset des mots de passe ===\n")
for username, password in PASSWORDS.items():
    try:
        user = User.objects.get(username=username)
        user.set_password(password)
        user.save()
        print(f"    ✓ {username} → {password}")
    except User.DoesNotExist:
        print(f"    ✗ {username} introuvable")

print("\n=== Terminé ===\n")
print("Comptes disponibles :")
print("  admin       / Admin123!    (admin)")
print("  staff_marc  / Staff123!    (staff)")
print("  alice       / Alice123!    (customer)")
print("  bob         / Bob123!      (customer)")