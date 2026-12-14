import hashlib
import hmac
from django.conf import settings
from django.contrib.auth.models import User
from django.db import models


class UserProfile(models.Model):
    ROLES = [("admin", "Family Head / Admin"), ("patient", "Patient"), ("caregiver", "Family Member / Caregiver")]
    GENDERS = [("male", "Male"), ("female", "Female"), ("other", "Other")]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    full_name = models.CharField(max_length=120)
    mobile = models.CharField(max_length=10, unique=True)
    dob = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=10, choices=GENDERS, blank=True)
    photo = models.ImageField(upload_to="profiles/", blank=True)
    role = models.CharField(max_length=12, choices=ROLES, default="patient")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.full_name} ({self.get_role_display()})"

    @property
    def masked_mobile(self):
        return f"+91 {self.mobile[:2]}XXXXXX{self.mobile[-2:]}"

    @property
    def role_label(self):
        return {"admin": "Admin", "patient": "Patient", "caregiver": "Caregiver"}[self.role]


def hash_otp(mobile, code):
    key = settings.SECRET_KEY.encode()
    return hmac.new(key, f"{mobile}:{code}".encode(), hashlib.sha256).hexdigest()


class OTPVerification(models.Model):
    """Only a keyed hash of the OTP is stored - never the plaintext code."""
    mobile = models.CharField(max_length=10, db_index=True)
    code_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["mobile", "-created_at"])]
        ordering = ["-created_at"]
