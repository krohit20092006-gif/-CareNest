"""Best-effort Web Push delivery using standard VAPID/Web Push."""
import json
from django.conf import settings

def send_web_push_to_user(user, payload):
    if not (settings.WEBPUSH_VAPID_PUBLIC_KEY and settings.WEBPUSH_VAPID_PRIVATE_KEY):
        return 0
    from pywebpush import webpush, WebPushException
    from .models import PushSubscription
    sent = 0
    for sub in PushSubscription.objects.filter(user=user):
        info = {"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}}
        try:
            webpush(subscription_info=info, data=json.dumps(payload),
                    vapid_private_key=settings.WEBPUSH_VAPID_PRIVATE_KEY,
                    vapid_claims={"sub": settings.WEBPUSH_VAPID_SUBJECT})
            sent += 1
        except WebPushException as exc:
            # Expired/unregistered endpoints should be removed. Other errors remain for retry.
            if getattr(exc, "response", None) is not None and exc.response.status_code in (404, 410):
                sub.delete()
        except Exception:
            continue
    return sent
