# OrderFlow — API REST de boutique en ligne

API REST backend complète pour une boutique e-commerce, développée avec Django 5 + Django REST Framework.

## 📋 Fonctionnalités

- **Catalogue** hiérarchique (catégories auto-référencées)
- **Gestion des clients** (rôles : admin, staff, customer)
- **Panier persistant** par client
- **Commandes** avec machine à états (`pending → paid → shipped → delivered`)
- **Paiements** (card / paypal / transfer)
- **Isolation client** : chaque customer ne voit que ses propres données
- **Authentification JWT** (access + refresh)
- **Documentation Swagger** interactive à `/api/docs/`
- **Stats** : CA total, top produits, stock en rupture

## 🚀 Installation

### Prérequis

- Python 3.11 ou 3.12
- pip
- (Optionnel) PostgreSQL pour la production

### Étapes

```bash
# 1. Cloner le projet
git clone <repo> orderflow
cd orderflow

# 2. Créer l'environnement virtuel
python3.12 -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# 3. Installer les dépendances
python -m pip install -r requirements.txt

# 4. Configurer l'environnement
cp .env.example .env
# Éditer .env si nécessaire

# 5. Appliquer les migrations
python manage.py migrate

# 6. Charger les données de démonstration
python manage.py loaddata fixtures/*.json

# 7. Réinitialiser les mots de passe
python manage.py shell < scripts/reset_passwords.py

# 8. Lancer le serveur
python manage.py runserver