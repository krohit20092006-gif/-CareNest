from django.contrib.auth.models import User
from django.db import models


class Family(models.Model):
    name = models.CharField(max_length=120)
    head = models.ForeignKey(User, on_delete=models.PROTECT, related_name="families_headed")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "families"

    def __str__(self):
        return self.name


class FamilyMember(models.Model):
    ROLES = [("admin", "Family Head / Admin"), ("patient", "Patient"), ("caregiver", "Family Member / Caregiver")]
    GENDERS = [("male", "Male"), ("female", "Female"), ("other", "Other")]
    INVITE = [("self", "Owner"), ("pending", "Pending"), ("accepted", "Accepted")]
    family = models.ForeignKey(Family, on_delete=models.CASCADE, related_name="members")
    user = models.OneToOneField(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="membership")
    name = models.CharField(max_length=120)
    relationship = models.CharField(max_length=60, default="Self")
    mobile = models.CharField(max_length=10, blank=True)
    dob = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=10, choices=GENDERS, blank=True)
    role = models.CharField(max_length=12, choices=ROLES, default="patient")
    photo = models.ImageField(upload_to="members/", blank=True)
    invitation_status = models.CharField(max_length=10, choices=INVITE, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["family", "mobile"], condition=~models.Q(mobile=""),
                                               name="uniq_member_mobile_per_family")]
        indexes = [models.Index(fields=["family", "role"])]
        ordering = ["id"]

    def __str__(self):
        return self.name

    @property
    def masked_mobile(self):
        return f"+91 {self.mobile[:2]}XXXXXX{self.mobile[-2:]}" if self.mobile else "—"

    @property
    def photo_url(self):
        return self.photo.url if self.photo else ""


class FamilyInvitation(models.Model):
    family = models.ForeignKey(Family, on_delete=models.CASCADE, related_name="invitations")
    member = models.OneToOneField(FamilyMember, on_delete=models.CASCADE, related_name="invitation")
    mobile = models.CharField(max_length=10)
    status = models.CharField(max_length=10, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
