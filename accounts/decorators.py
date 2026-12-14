from functools import wraps
from django.http import JsonResponse
from django.shortcuts import redirect


def profile_required(view):
    """Must be logged in AND have completed profile setup."""
    @wraps(view)
    def wrapper(request, *a, **kw):
        if not request.user.is_authenticated:
            if request.path.startswith("/api/"):
                return JsonResponse({"ok": False, "error": "Please log in."}, status=401)
            return redirect("/login/")
        if not hasattr(request.user, "profile"):
            if request.path.startswith("/api/"):
                return JsonResponse({"ok": False, "error": "Complete your profile first."}, status=403)
            return redirect("/profile-setup/")
        return view(request, *a, **kw)
    return wrapper


def head_required(view):
    """Only the Family Head can use this endpoint."""
    @wraps(view)
    @profile_required
    def wrapper(request, *a, **kw):
        from families.utils import get_context
        ctx = get_context(request.user)
        if not ctx["can_manage"]:
            if request.path.startswith("/api/"):
                return JsonResponse({"ok": False, "error": "Only the Family Head can do this."}, status=403)
            return redirect("/dashboard/")
        request.cn = ctx
        return view(request, *a, **kw)
    return wrapper
