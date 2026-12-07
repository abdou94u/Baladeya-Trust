"""Authentification JWT + 4 rôles : CITIZEN, AUDITOR, ADMIN, AGENT.

Le mot de passe vit dans `auth.User` (Django), le rôle et la commune vivent
dans `Citizen`. Le jeton porte le rôle, donc une vue peut décider sans
requête supplémentaire.
"""
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

ROLES = ("CITIZEN", "AUDITOR", "ADMIN", "AGENT")


def citizen_of(user):
    """Le profil civique lié au compte, ou None."""
    if not user or not getattr(user, "is_authenticated", False):
        return None
    return getattr(user, "citizen", None)


def role_of(user):
    """Rôle effectif : celui du profil, sinon ADMIN pour un superutilisateur."""
    citizen = citizen_of(user)
    if citizen is not None:
        return citizen.role
    if user and getattr(user, "is_authenticated", False) and user.is_superuser:
        return "ADMIN"
    return None


class HasRole(BasePermission):
    """Autorise si le rôle de l'appelant est dans `view.allowed_roles`."""

    message = "Rôle insuffisant pour cette action."

    def has_permission(self, request, view):
        allowed = getattr(view, "allowed_roles", None)
        if not allowed:
            return True
        return role_of(request.user) in allowed


class RoleTokenSerializer(TokenObtainPairSerializer):
    """Ajoute rôle, citoyen et commune dans le jeton et dans la réponse."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        citizen = getattr(user, "citizen", None)
        token["role"] = citizen.role if citizen else ("ADMIN" if user.is_superuser else "CITIZEN")
        token["citizen_id"] = citizen.id if citizen else None
        token["municipality"] = citizen.municipality.code if citizen else None
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        citizen = getattr(self.user, "citizen", None)
        data["role"] = citizen.role if citizen else ("ADMIN" if self.user.is_superuser else "CITIZEN")
        data["citizen"] = (
            {
                "id": citizen.id,
                "username": citizen.username,
                "municipality": citizen.municipality.code,
            }
            if citizen
            else None
        )
        return data


class RoleTokenView(TokenObtainPairView):
    serializer_class = RoleTokenSerializer


class SafeTokenRefreshView(TokenRefreshView):
    """Rafraîchit un jeton, mais renvoie 401 si l'utilisateur n'existe plus.

    SimpleJWT lève `User.DoesNotExist` quand la base a été réinitialisée
    (`seed_demo --reset`) alors qu'un navigateur garde encore un refresh token.
    Sans ce garde-fou, l'API répond 500 et le client reste bloqué.
    """

    def post(self, request, *args, **kwargs):
        try:
            return super().post(request, *args, **kwargs)
        except User.DoesNotExist:
            return Response(
                {"detail": "Session expirée : reconnectez-vous.", "code": "user_not_found"},
                status=status.HTTP_401_UNAUTHORIZED,
            )
