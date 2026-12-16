import logging
import re

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import Profile, get_profile

User = get_user_model()
logger = logging.getLogger(__name__)
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")
MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,99}$")


def user_payload(user) -> dict:
    profile = get_profile(user)
    return {
        "id": user.pk,
        "username": user.username,
        "is_staff": user.is_staff,
        "settings": {
            "provider": profile.provider,
            "model_name": profile.model_name,
            "has_api_key": profile.has_api_key,
            "default_models": {
                Profile.GEMINI: Profile.default_model(Profile.GEMINI),
            },
        },
        "demo_mode": settings.DEMO_MODE,
    }


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=30)
    email = serializers.EmailField(max_length=254, required=False, allow_blank=True, default="")
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)

    def validate_username(self, value):
        value = value.strip()
        if not USERNAME_RE.match(value):
            raise serializers.ValidationError("Use 3 to 30 letters, numbers, dots, dashes or underscores.")
        existing = User.objects.filter(username__iexact=value).only("pk", "date_joined").first()
        if existing:
            # Lets the server owner confirm that the account really exists (and when it was created).
            logger.info("Register refused: username already used by user id=%s, created %s", existing.pk, existing.date_joined)
            raise serializers.ValidationError("This username is already taken.")
        return value

    def validate_email(self, value):
        value = value.strip().lower()
        if value and User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate(self, attrs):
        try:
            validate_password(attrs["password"], user=User(username=attrs["username"]))
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)})
        return attrs


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(trim_whitespace=False, max_length=128)


class SettingsSerializer(serializers.Serializer):
    provider = serializers.ChoiceField(choices=Profile.PROVIDERS, required=False)
    model_name = serializers.CharField(required=False, allow_blank=True, max_length=100)
    api_key = serializers.CharField(required=False, allow_blank=True, write_only=True, max_length=300, trim_whitespace=True)
    remove_api_key = serializers.BooleanField(required=False, default=False)

    def validate_model_name(self, value):
        value = value.strip()
        if value and not MODEL_RE.match(value):
            raise serializers.ValidationError("A model name looks like gemini-2.5-flash.")
        return value

    def validate_api_key(self, value):
        if value and (len(value) < 20 or re.search(r"\s", value)):
            raise serializers.ValidationError("This doesn't look like a valid API key.")
        return value


class DeleteAccountSerializer(serializers.Serializer):
    password = serializers.CharField(trim_whitespace=False, max_length=128)
