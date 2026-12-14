import re
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from accounts.decorators import head_required, profile_required
from notifications.models import audit, notify
from .models import FamilyInvitation, FamilyMember
from .utils import get_context, render_app, validate_image


@profile_required
def family_page(request):
    ctx = get_context(request.user)
    if ctx["role"] == "patient" and not ctx["can_manage"]:
        members = ctx["family"].members.filter(role__in=["admin"]) | ctx["family"].members.filter(pk=ctx["member"].pk)
        members = members.distinct()
    else:
        members = ctx["family"].members.all()
    return render_app(request, "family/list.html", "family", members=members)


@require_POST
@head_required
def save_member(request, pk=None):
    fam = request.cn["family"]
    p = request.POST
    member = get_object_or_404(FamilyMember, pk=pk, family=fam) if pk else None
    name = p.get("name", "").strip()
    mobile = p.get("mobile", "").strip()
    role = p.get("role", "patient")
    gender = p.get("gender", "")
    dob = parse_date(p.get("dob", "") or "")
    try:
        if len(name) < 2:
            raise ValidationError("Please enter the member's name.")
        if mobile and not re.match(r"^\d{10}$", mobile):
            raise ValidationError("Mobile number must be 10 digits.")
        if role not in ("patient", "caregiver", "admin"):
            raise ValidationError("Choose a valid role.")
        if gender not in ("", "male", "female", "other"):
            raise ValidationError("Choose a valid gender.")
        if mobile and fam.members.filter(mobile=mobile).exclude(pk=pk or 0).exists():
            raise ValidationError("A member with this mobile number already exists.")
        photo = request.FILES.get("photo")
        if photo:
            validate_image(photo)
    except ValidationError as e:
        return JsonResponse({"ok": False, "error": e.messages[0]}, status=400)
    if member and member.invitation_status == "self" and member.user_id == fam.head_id:
        role = member.role  # owner's own role cannot be changed here
    new = member is None
    if new:
        member = FamilyMember(family=fam, invitation_status="pending" if mobile else "accepted")
    member.name, member.mobile, member.role, member.gender, member.dob = name, mobile, role, gender, dob
    member.relationship = p.get("relationship", "").strip() or "Family"
    if photo:
        member.photo = photo
    member.save()
    if new and mobile:
        FamilyInvitation.objects.create(family=fam, member=member, mobile=mobile)
    audit(request, "member_saved", name)
    return JsonResponse({"ok": True})


@require_POST
@head_required
def delete_member(request, pk):
    member = get_object_or_404(FamilyMember, pk=pk, family=request.cn["family"])
    if member.user_id == request.cn["family"].head_id:
        return JsonResponse({"ok": False, "error": "You cannot remove the Family Head."}, status=400)
    audit(request, "member_removed", member.name)
    member.delete()
    return JsonResponse({"ok": True})
