import logging

from django.contrib.auth import authenticate, get_user_model, login, logout
from django.db import IntegrityError, transaction
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from config.exceptions import UpstreamError
from prep.services.errors import LLMError
from prep.services.llm import complete, get_llm

from .models import get_profile
from .serializers import (
    DeleteAccountSerializer,
    LoginSerializer,
    RegisterSerializer,
    SettingsSerializer,
    user_payload,
)
from .throttles import LoginUsernameThrottle

logger = logging.getLogger(__name__)
User = get_user_model()


class MeView(APIView):
    """Returns the current user (or null) and sets the CSRF cookie the React app needs."""

    permission_classes = [AllowAny]

    @method_decorator(ensure_csrf_cookie)
    def get(self, request):
        user = request.user if request.user.is_authenticated else None
        return Response({"user": user_payload(user) if user else None})


# Login and register are anonymous, so DRF would skip CSRF checks: enforce them explicitly (prevents login CSRF).
@method_decorator(csrf_protect, name="dispatch")
class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            # Creating the account AND logging in happen in one transaction: if anything fails (for example the
            # session cannot be saved) the account is rolled back, so a failed attempt never leaves an orphan
            # account behind that would later make the same username look "already taken".
            with transaction.atomic():
                user = User.objects.create_user(
                    username=data["username"],
                    email=data.get("email", ""),
                    password=data["password"],
                )
                login(request, user)
        except IntegrityError:
            # Two people registering at the same moment. Work out what really collided instead of guessing.
            logger.warning("Register: database integrity error", exc_info=True)
            if User.objects.filter(username__iexact=data["username"]).exists():
                raise ValidationError({"username": ["This username is already taken."]})
            if data.get("email") and User.objects.filter(email__iexact=data["email"]).exists():
                raise ValidationError({"email": ["An account with this email already exists."]})
            raise ValidationError({"non_field_errors": ["We couldn't create your account. Please try again."]})
        return Response({"user": user_payload(user)}, status=status.HTTP_201_CREATED)


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle, LoginUsernameThrottle]
    throttle_scope = "auth"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(
            request, username=serializer.validated_data["username"], password=serializer.validated_data["password"]
        )
        if user is None:  # same message whether the username or the password is wrong
            raise ValidationError({"non_field_errors": ["Incorrect username or password."]})
        login(request, user)  # also rotates the session key
        return Response({"user": user_payload(user)})


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class SettingsView(APIView):
    def get(self, request):
        return Response({"user": user_payload(request.user)})

    def patch(self, request):
        serializer = SettingsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        profile = get_profile(request.user)
        if "provider" in data:
            profile.provider = data["provider"]
        if "model_name" in data:
            profile.model_name = data["model_name"]
        if data.get("remove_api_key"):
            profile.set_api_key("")
        elif data.get("api_key"):
            profile.set_api_key(data["api_key"])
        profile.save()
        return Response({"user": user_payload(request.user)})


class KeyTestView(APIView):
    """Makes one tiny request to the provider so the user learns immediately whether the key works."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "key_test"

    def post(self, request):
        profile = get_profile(request.user)
        if not profile.has_api_key:
            raise ValidationError({"non_field_errors": ["Save an API key first."]})
        try:
            llm, _ = get_llm(profile)
            complete(llm, "Reply with the single word OK.", profile.get_api_key())
        except LLMError as exc:
            raise UpstreamError(str(exc))
        return Response({"ok": True, "model": profile.effective_model})


@method_decorator(csrf_protect, name="dispatch")
class DeleteAccountView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        serializer = DeleteAccountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user
        if not user.check_password(serializer.validated_data["password"]):
            raise ValidationError({"password": ["Incorrect password."]})
        logout(request)
        user.delete()  # cascades to the profile, interviews, CV text and keys
        return Response(status=status.HTTP_204_NO_CONTENT)
