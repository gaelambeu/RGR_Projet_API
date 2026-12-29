"""
OrderFlow — Configuration pytest racine.

Ce fichier est détecté automatiquement par pytest.
Il permet à `pytest` de trouver le module `config.settings`.
"""
import os
import sys
from pathlib import Path

# Ajouter la racine du projet au sys.path
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")