"""
OrderFlow — Serializers du domaine Comptes.

- UserSerializer : lecture / mise à jour du profil courant.
- UserCreateSerializer : inscription (avec password write-only).
- AddressSerializer : CRUD adresse (ownership enforced en vue).
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import Address

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """Lecture / mise à jour du profil. Le rôle n'est pas modifiable."""

    role_display = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "phone",
            "role",
            "role_display",
            "created_at",
        )
        read_only_fields = ("id", "role", "created_at", "role_display")


class UserCreateSerializer(serializers.ModelSerializer):
    """
    Inscription. Le client crée un compte 'customer' par défaut.
    Le rôle est forcé côté serveur pour empêcher l'escalade.
    """

    password = serializers.CharField(
        write_only=True,
        required=True,
        validators=[validate_password],
        style={"input_type": "password"},
    )
    password_confirm = serializers.CharField(
        write_only=True,
        required=True,
        style={"input_type": "password"},
    )

    class Meta:
        model = User
        fields = (
            "username",
            "email",
            "first_name",
            "last_name",
            "phone",
            "password",
            "password_confirm",
        )

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError(
                {"password": "Les mots de passe ne correspondent pas."}
            )
        return attrs

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        password = validated_data.pop("password")
        # Force le rôle : un utilisateur qui s'inscrit est toujours customer
        user = User.objects.create_user(
            password=password, role=User.Role.CUSTOMER, **validated_data
        )
        return user


class AddressSerializer(serializers.ModelSerializer):
    """CRUD adresse. `user` est injecté par la vue (HiddenField)."""

    user = serializers.HiddenField(default=serializers.CurrentUserDefault())

    class Meta:
        model = Address
        fields = (
            "id",
            "user",
            "label",
            "street",
            "city",
            "postal_code",
            "country",
            "is_default",
            "created_at",
        )
        read_only_fields = ("id", "created_at")

    def validate_postal_code(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError("Le code postal est obligatoire.")
        return value.strip()