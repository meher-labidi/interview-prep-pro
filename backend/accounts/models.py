from django.conf import settings
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver

from . import crypto


class Profile(models.Model):
    GEMINI = "gemini"
    PROVIDERS = [(GEMINI, "Google Gemini")]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    provider = models.CharField(max_length=20, choices=PROVIDERS, default=GEMINI)
    model_name = models.CharField(max_length=100, blank=True)
    api_key_enc = models.TextField(blank=True)

    def __str__(self):
        return f"Profile({self.user_id})"

    # Keys are only ever stored encrypted and never sent back to the browser.
    @property
    def has_api_key(self) -> bool:
        return bool(self.get_api_key())

    def get_api_key(self) -> str:
        return crypto.decrypt(self.api_key_enc)

    def set_api_key(self, value: str) -> None:
        value = (value or "").strip()
        self.api_key_enc = crypto.encrypt(value) if value else ""

    @staticmethod
    def default_model(provider: str) -> str:
        return settings.DEFAULT_GEMINI_MODEL

    @property
    def effective_model(self) -> str:
        return self.model_name or self.default_model(self.provider)


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.get_or_create(user=instance)


def get_profile(user) -> Profile:
    profile, _ = Profile.objects.get_or_create(user=user)
    return profile
