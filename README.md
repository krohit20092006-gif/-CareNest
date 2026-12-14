# CareNest — Family care, organized.

Django healthcare web app: family medicine reminders, escalation, adherence reports, refill alerts, SOS, roles, mobile-OTP login (Demo Mode).
Frontend = plain HTML templates + separate CSS and JavaScript file for every page (`templates/`, `static/css/`, `static/js/`), built from the reference screenshot. Logo and hero photo are cropped from that screenshot (`static/logo`, `static/images`).

## Run it (Windows + VS Code) — no coding needed
1. Install **Python 3.12** from python.org. Tick **"Add Python to PATH"**.
2. Extract the ZIP. In VS Code: *File → Open Folder* → the `CareNest` folder.
3. Open the terminal: *Terminal → New Terminal*, then type:  `setup.bat`  and press Enter.
4. Wait 2–3 minutes. Your browser opens **http://127.0.0.1:8000/** — this is your live website.
5. Next time: type `start.bat`. Stop with Ctrl+C.

## Demo logins (OTP is always 123456)
| Role | Mobile |
|---|---|
| Family Head / Admin | 9000000001 |
| Patient (Rohit Kumar) | 9876543210 |
| Caregiver | 9000000003 |
Any new 10-digit number also works → profile setup → new family.

## Pages
Landing · Login · OTP · Profile setup · Patient dashboard · Admin dashboard · Family · Medicines (add/edit/deactivate/delete) · History (filters) · Adherence (Chart.js) · Reports · Refills · Notifications · Alerts (SOS) · SOS · Profile · Settings.

## How reminders work (runs without the browser)
`python manage.py run_scheduler` (started by setup.bat in a second window) creates today's doses and sends: reminder at the scheduled time → 2nd after 2 min → urgent 3rd after 2 more → Family Head is notified and the dose is marked Missed. Answering Taken / Not Taken stops escalation. Refill alerts are created 3 days before a medicine ends (no duplicates). Quick test: set `REMINDER_GAP_SECONDS=10` in `.env`, add a medicine due in 1 minute, watch Notifications.
**Optional Celery + Redis:** install Redis (Windows: Memurai or WSL `sudo apt install redis-server`), then run `start_celery.bat`. Tasks live in `medicines/tasks.py`.

## Show it with a link
See `scripts/public_link.txt` (Cloudflare Tunnel gives a public https link).

## Tests
`python manage.py test tests` (16 tests: OTP, expiry, roles, family isolation, medicine CRUD, escalation, refill, adherence, SOS).

## Production notes
Set `DJANGO_DEBUG=False`, a real `DJANGO_SECRET_KEY`, `DATABASE_URL=postgres://…`, and an SMS provider (`SMS_PROVIDER=twilio` + keys). Demo Mode is forced OFF when DEBUG is False. OTPs are stored only as keyed hashes and never logged.
Limitations: SMS/push are not sent in Demo Mode (notifications are in-app); Twilio code is provided but untested without keys.

## CareNest push notifications and OTP delivery

### What this update adds
- Medicine reminder modal while a signed-in CareNest page is open, with green **YES – TAKEN** and red **NO – NOT TAKEN** actions.
- Browser Web Push support through the standard Push API and VAPID. The browser/OS displays the notification when the site is in the background or closed, subject to device permissions and browser support. Push notifications include YES/NO actions for reminder events where supported.
- Push subscriptions are stored per signed-in user/device. Medicine reminder recipients now include the patient (when linked), Family Head, and logged-in caregivers.
- Login OTP channel selector for SMS or WhatsApp. Real delivery is disabled in demo mode; demo OTP remains `123456`.

### A. Install updated dependencies

```powershell
.\.venv\Scripts\activate
python -m pip install -r requirements.txt
python manage.py migrate
```

### B. Generate Web Push keys

```powershell
python scripts/generate_vapid.py
```

Copy the printed `WEBPUSH_VAPID_PUBLIC_KEY` and private-key path into `.env`:

```env
WEBPUSH_VAPID_PUBLIC_KEY=PASTE_PUBLIC_KEY
WEBPUSH_VAPID_PRIVATE_KEY=.keys/vapid_private.pem
WEBPUSH_VAPID_SUBJECT=mailto:you@example.com
```

Do not share `.keys/vapid_private.pem`, and add `.keys/` and `.env` to `.gitignore`. Web Push requires HTTPS on a deployed site; localhost is allowed for local testing.

### C. Enable push on each caretaker/family phone

1. Deploy/open CareNest using HTTPS (or `localhost` during development).
2. Sign in separately as each caretaker/family account.
3. Press **Enable phone alerts** and allow notifications in the browser prompt.
4. On Android Chrome, use browser menu → **Install app** / **Add to Home screen** if available. Keep browser/site notifications enabled in Android settings.
5. Repeat on every phone/browser that should receive reminders. Each account must be linked to the correct family member.

### D. Configure SMS OTP (Twilio)

Set `DEMO_MODE=False` and configure:

```env
DJANGO_DEBUG=True
DEMO_MODE=False
OTP_CHANNEL=sms
SMS_PROVIDER=twilio
TWILIO_ACCOUNT_SID=your_account_sid
TWILIO_AUTH_TOKEN=your_auth_token
TWILIO_FROM=your_twilio_sender_number
```

For Indian numbers, ensure your provider account, sender and applicable local messaging registration/compliance are configured. The existing SMS integration sends to `+91` numbers.

### E. Configure WhatsApp OTP (Meta Cloud API)

Create/configure a WhatsApp Business Cloud API sender in Meta for Developers, obtain a permanent/long-lived access token and Phone Number ID, and create/approve a WhatsApp template named `carenest_otp` with one body placeholder such as: `Your CareNest verification code is {{1}}. It expires in 2 minutes.` Then set:

```env
DEMO_MODE=False
OTP_CHANNEL=whatsapp
META_WHATSAPP_TOKEN=your_meta_access_token
META_WHATSAPP_PHONE_NUMBER_ID=your_phone_number_id
META_WHATSAPP_OTP_TEMPLATE=carenest_otp
META_WHATSAPP_TEMPLATE_LANG=en
```

The recipient must have opted in to receive WhatsApp messages. Meta template approval and applicable charges/eligibility apply. For SMS instead, choose SMS on the login page or set `OTP_CHANNEL=sms`.

### F. Run and test

```powershell
python manage.py check
python manage.py migrate
python manage.py runserver
```

Keep the CareNest reminder scheduler running too (use `start.bat`). Sign in as a patient/caregiver on a phone, enable push, and create a medicine reminder due a minute or two in the future. The in-page reminder modal appears while CareNest is open; the OS/browser push appears while it is in the background/closed. Test YES and NO and verify the dose history.

### Important platform limitation

A web app/PWA cannot forcibly display a full-screen overlay over unrelated Android apps or bypass Do Not Disturb/notification settings. This project provides an in-page full-screen reminder while CareNest is open and system Web Push notifications when backgrounded. A true Android full-screen alarm over other apps requires a separate native Android app, Android full-screen-intent permissions/policy eligibility, and user-granted notification/alarm permissions. Do not promise guaranteed delivery: battery optimization, browser support, network connectivity, permission settings and provider availability can affect notifications.

### Security / production notes

- Keep `.env` and `.keys/` private; never commit API tokens or private keys.
- Do not use `DEMO_MODE=True` in production. Configure a strong `DJANGO_SECRET_KEY`, `DEBUG=False`, HTTPS, allowed hosts and trusted origins.
- The WhatsApp OTP template must be approved by Meta. The app does not bypass template, opt-in or provider rules.
- SMS/WhatsApp provider delivery requires active provider accounts and may incur charges.
