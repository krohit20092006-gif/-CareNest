"""Role / family access helpers. Every query is scoped to the user's own family."""
import os
from django.conf import settings
from django.core.exceptions import ValidationError
from .models import Family, FamilyMember


def get_context(user):
    """Return the family, member, role and permissions for a logged-in user."""
    profile = user.profile
    member = getattr(user, "membership", None)
    family = member.family if member else Family.objects.filter(head=user).first()
    can_manage = bool(family and family.head_id == user.id)
    return {"profile": profile, "family": family, "member": member, "role": profile.role,
            "can_manage": can_manage, "is_patient": profile.role == "patient"}


def visible_patients(ctx):
    """Members whose medicines/history this user may see."""
    fam = ctx["family"]
    if ctx["role"] == "patient" and ctx["member"]:
        return FamilyMember.objects.filter(pk=ctx["member"].pk)
    return FamilyMember.objects.filter(family=fam)


def family_admins(family):
    """Family Head + caregivers with a login (used for SOS / escalation)."""
    users = [family.head]
    for m in family.members.filter(role="caregiver", user__isnull=False):
        users.append(m.user)
    return users


def validate_image(f):
    ext = os.path.splitext(f.name)[1].lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp"):
        raise ValidationError("Photo must be JPG, PNG or WEBP.")
    if f.size > settings.MAX_UPLOAD_BYTES:
        raise ValidationError("Photo must be smaller than 3 MB.")
    from PIL import Image
    try:
        Image.open(f).verify()
    except Exception:
        raise ValidationError("That file is not a valid image.")
    f.seek(0)
    return f


def render_app(request, template, nav, **extra):
    from django.shortcuts import render
    ctx = get_context(request.user)
    ctx.update({"nav": nav, "admin_ui": ctx["role"] != "patient"})
    ctx.update(extra)
    return render(request, template, ctx)
