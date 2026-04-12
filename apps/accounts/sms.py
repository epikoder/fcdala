"""
Termii SMS backend.
Set TERMII_API_KEY in .env to enable live sending.
While the key is absent, OTPs are printed to the console.
"""
import logging

logger = logging.getLogger(__name__)


def send_otp_sms(phone: str, token: str) -> None:
    from django.conf import settings

    api_key = getattr(settings, "TERMII_API_KEY", "")

    if api_key:
        _send_via_termii(api_key, phone, token)
    else:
        # Console fallback — visible in the runserver output
        print(f"\n{'='*40}")
        print(f"  [OTP] Phone: {phone}")
        print(f"  [OTP] Token: {token}")
        print(f"{'='*40}\n")
        logger.info("OTP for %s: %s", phone, token)


def _send_via_termii(api_key: str, phone: str, token: str) -> None:
    """
    TODO: Activate when TERMII_API_KEY is configured.
    Reference: https://developers.termii.com/messaging
    """
    import json
    import urllib.request

    payload = json.dumps({
        "to": phone,
        "from": "FCDALA",
        "sms": f"Your FCDALA verification code is {token}. Valid for 10 minutes. Do not share.",
        "type": "plain",
        "channel": "dnd",
        "api_key": api_key,
    }).encode()

    req = urllib.request.Request(
        "https://api.ng.termii.com/api/sms/send",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            logger.info("Termii response: %s", resp.read().decode())
    except Exception as exc:
        logger.error("Termii send failed for %s: %s", phone, exc)
