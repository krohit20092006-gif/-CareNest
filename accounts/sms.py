"""Real SMS integration (only used when DEMO_MODE is off). OTP codes are never logged."""
import base64
import os
import urllib.parse
import urllib.request


class SMSNotConfigured(Exception):
    pass


def send_sms(mobile, text):
    provider = os.environ.get("SMS_PROVIDER", "").lower()
    if provider == "twilio":
        sid, token, sender = (os.environ.get(k, "") for k in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM"))
        if not (sid and token and sender):
            raise SMSNotConfigured("Twilio keys missing in .env")
        data = urllib.parse.urlencode({"To": f"+91{mobile}", "From": sender, "Body": text}).encode()
        req = urllib.request.Request(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json", data=data)
        req.add_header("Authorization", "Basic " + base64.b64encode(f"{sid}:{token}".encode()).decode())
        urllib.request.urlopen(req, timeout=10).read()
        return
    raise SMSNotConfigured("No SMS provider configured. Set SMS_PROVIDER in .env or use DEMO_MODE.")


def send_whatsapp(mobile, text):
    """Send an approved WhatsApp template via Meta Cloud API. Free-form text is not allowed outside the customer-service window."""
    import json
    token = os.environ.get("META_WHATSAPP_TOKEN", "")
    phone_id = os.environ.get("META_WHATSAPP_PHONE_NUMBER_ID", "")
    template = os.environ.get("META_WHATSAPP_OTP_TEMPLATE", "carenest_otp")
    if not (token and phone_id):
        raise SMSNotConfigured("Meta WhatsApp credentials missing in .env")
    # Template must be approved in WhatsApp Manager and have one {{1}} body parameter.
    payload = {"messaging_product":"whatsapp", "to":"91" + mobile, "type":"template",
               "template":{"name":template,"language":{"code":os.environ.get("META_WHATSAPP_TEMPLATE_LANG","en")},
                           "components":[{"type":"body","parameters":[{"type":"text","text":text}]}]}}
    req = urllib.request.Request(f"https://graph.facebook.com/v21.0/{phone_id}/messages",
        data=json.dumps(payload).encode(), headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
    urllib.request.urlopen(req, timeout=15).read()
