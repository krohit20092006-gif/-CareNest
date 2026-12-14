import json
import re
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import login, logout
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from families.models import Family, FamilyMember
from families.utils import render_app, validate_image
from notifications.models import audit, notify
from .decorators import profile_required
from .models import OTPVerification, UserProfile, hash_otp
from .sms import SMSNotConfigured, send_sms, send_whatsapp

MOBILE_RE = re.compile(r"^\d{10}$")


def landing(request):
    return render(request, "landing.html")


def login_page(request):
    if request.user.is_authenticated:
        return redirect("/dashboard/")
    return render(request, "authentication/login.html")


def otp_page(request):
    mobile = request.session.get("pending_mobile")
    if not mobile:
        return redirect("/login/")
    return render(request, "authentication/otp.html", {"mobile": mobile})


def _body(request):
    try:
        return json.loads(request.body or "{}")
    except ValueError:
        return {}


def _throttle(key, limit, seconds):
    n = cache.get(key, 0)
    if n >= limit:
        return True
    cache.set(key, n + 1, seconds)
    return False


@require_POST
def send_otp(request):
    mobile = str(_body(request).get("mobile", "")).strip()
    if not MOBILE_RE.match(mobile):
        return JsonResponse({"ok": False, "error": "Enter a valid 10-digit mobile number."}, status=400)
    if _throttle(f"otp-ip:{request.META.get('REMOTE_ADDR')}", 15, 600):
        return JsonResponse({"ok": False, "error": "Too many attempts. Please wait a few minutes."}, status=429)
    last = OTPVerification.objects.filter(mobile=mobile).first()
    if last:
        wait = settings.OTP_RESEND_SECONDS - (timezone.now() - last.created_at).total_seconds()
        if wait > 0:
            return JsonResponse({"ok": False, "error": f"Please wait {int(wait) + 1} seconds before requesting a new OTP.",
                                 "retry_after": int(wait) + 1}, status=429)
    channel = str(_body(request).get("channel", settings.OTP_CHANNEL)).lower()
    if channel not in ("sms", "whatsapp"):
        return JsonResponse({"ok": False, "error": "Choose SMS or WhatsApp."}, status=400)
    code = settings.DEMO_OTP if settings.DEMO_MODE else f"{secrets.randbelow(10 ** 6):06d}"
    if not settings.DEMO_MODE:
        try:
            otp_message = f"Your CareNest OTP is {code}. It expires in 2 minutes."
            if channel == "whatsapp":
                send_whatsapp(mobile, code)
            else:
                send_sms(mobile, otp_message)
        except SMSNotConfigured as e:
            return JsonResponse({"ok": False, "error": str(e)}, status=503)
        except Exception:
            return JsonResponse({"ok": False, "error": "Could not send the OTP. Check provider settings and try again."}, status=502)
    OTPVerification.objects.create(mobile=mobile, code_hash=hash_otp(mobile, code),
                                   expires_at=timezone.now() + timedelta(seconds=settings.OTP_EXPIRY_SECONDS))
    request.session["pending_mobile"] = mobile
    return JsonResponse({"ok": True, "expires_in": settings.OTP_EXPIRY_SECONDS, "demo": settings.DEMO_MODE})


@require_POST
def verify_otp(request):
    mobile = request.session.get("pending_mobile")
    code = str(_body(request).get("otp", "")).strip()
    if not mobile:
        return JsonResponse({"ok": False, "error": "Session expired. Enter your mobile number again."}, status=400)
    if not re.match(r"^\d{6}$", code):
        return JsonResponse({"ok": False, "error": "Enter all 6 digits."}, status=400)
    rec = OTPVerification.objects.filter(mobile=mobile, used=False).first()
    if not rec:
        return JsonResponse({"ok": False, "error": "No active OTP. Please resend."}, status=400)
    if rec.expires_at < timezone.now():
        return JsonResponse({"ok": False, "error": "This OTP has expired. Please resend.", "expired": True}, status=400)
    if rec.attempts >= settings.OTP_MAX_ATTEMPTS:
        return JsonResponse({"ok": False, "error": "Too many wrong attempts. Please resend OTP."}, status=429)
    if not secrets.compare_digest(rec.code_hash, hash_otp(mobile, code)):
        rec.attempts += 1
        rec.save(update_fields=["attempts"])
        return JsonResponse({"ok": False, "error": "Wrong OTP. Please try again."}, status=400)
    rec.used = True
    rec.save(update_fields=["used"])
    user, created = User.objects.get_or_create(username=mobile)
    if created:
        user.set_unusable_password()
        user.save()
    login(request, user)
    request.session.pop("pending_mobile", None)
    audit(request, "login", f"mobile {mobile[:2]}XXXXXX{mobile[-2:]}")
    return JsonResponse({"ok": True, "next": "/dashboard/" if hasattr(user, "profile") else "/profile-setup/"})


def _clean_profile(request, creating):
    p = request.POST
    name = p.get("full_name", "").strip()
    if len(name) < 2:
        raise ValidationError("Please enter your full name.")
    dob = parse_date(p.get("dob", "") or "")
    if not dob or dob >= timezone.localdate():
        raise ValidationError("Please enter a valid date of birth.")
    gender = p.get("gender", "")
    if gender not in ("male", "female", "other"):
        raise ValidationError("Please select your gender.")
    role = p.get("role", "")
    if creating and role not in ("admin", "patient", "caregiver"):
        raise ValidationError("Please choose your role.")
    photo = request.FILES.get("photo")
    if photo:
        validate_image(photo)
    return name, dob, gender, role, photo


def profile_setup(request):
    if not request.user.is_authenticated:
        return redirect("/login/")
    if hasattr(request.user, "profile"):
        return redirect("/dashboard/")
    if request.method == "GET":
        return render(request, "authentication/profile_setup.html", {"mobile": request.user.username})
    try:
        name, dob, gender, role, photo = _clean_profile(request, True)
    except ValidationError as e:
        return JsonResponse({"ok": False, "error": e.messages[0]}, status=400)
    user = request.user
    profile = UserProfile.objects.create(user=user, full_name=name, mobile=user.username, dob=dob,
                                         gender=gender, role=role, photo=photo or "")
    invited = None
    if role != "admin":
        invited = FamilyMember.objects.filter(mobile=user.username, user__isnull=True).first()
    if invited:
        invited.user, invited.name, invited.dob, invited.gender = user, name, dob, gender
        invited.role, invited.invitation_status = role, "accepted"
        if photo:
            invited.photo = profile.photo
        invited.save()
        invited.family.invitations.filter(member=invited).update(status="accepted")
        notify(invited.family.head, "invitation", "Invitation accepted", f"{name} joined your family on CareNest.")
    else:
        fam = Family.objects.create(name=f"{name.split()[0]}'s Family", head=user)
        FamilyMember.objects.create(family=fam, user=user, name=name, relationship="Self", mobile=user.username,
                                    dob=dob, gender=gender, role=role, photo=profile.photo, invitation_status="self")
    audit(request, "profile_created", role)
    return JsonResponse({"ok": True, "next": "/dashboard/"})


@require_POST
@profile_required
def update_profile(request):
    try:
        name, dob, gender, _role, photo = _clean_profile(request, False)
    except ValidationError as e:
        return JsonResponse({"ok": False, "error": e.messages[0]}, status=400)
    pr = request.user.profile
    pr.full_name, pr.dob, pr.gender = name, dob, gender
    if photo:
        pr.photo = photo
    pr.save()
    m = getattr(request.user, "membership", None)
    if m:
        m.name, m.dob, m.gender = name, dob, gender
        if photo:
            m.photo = pr.photo
        m.save()
    audit(request, "profile_updated")
    return JsonResponse({"ok": True})


@require_POST
def logout_view(request):
    audit(request, "logout")
    logout(request)
    return redirect("/")


@profile_required
def profile_page(request):
    return render_app(request, "profile/profile.html", "profile")


@profile_required
def settings_page(request):
    from notifications.models import AuditLog
    logs = AuditLog.objects.filter(user=request.user)[:8]
    return render_app(request, "profile/settings.html", "settings", logs=logs)
