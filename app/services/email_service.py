import smtplib
from email.message import EmailMessage
from html import escape
from urllib.parse import urlencode

import httpx

from app.core.config import settings


class EmailDeliveryError(RuntimeError):
    pass


def build_password_reset_url(raw_token: str) -> str:
    return f"{settings.PASSWORD_RESET_URL_BASE}#{urlencode({'token': raw_token})}"


def send_password_reset_email(*, to_email: str, raw_token: str) -> None:
    if settings.EMAIL_PROVIDER == "smtp" and not settings.SMTP_HOST:
        return

    reset_url = build_password_reset_url(raw_token)
    subject = "Reset your LedgerSplit password"
    text_body = (
        "We received a request to reset your LedgerSplit password.\n\n"
        f"Use this link within 15 minutes:\n{reset_url}\n\n"
        "If you did not request this, you can ignore this email."
    )
    html_body = (
        "<p>We received a request to reset your LedgerSplit password.</p>"
        "<p>Use this link within 15 minutes:</p>"
        f'<p><a href="{escape(reset_url)}">Reset your password</a></p>'
        "<p>If you did not request this, you can ignore this email.</p>"
    )
    if settings.EMAIL_PROVIDER == "brevo":
        _send_brevo(to_email, subject, text_body, html_body)
        return

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.EMAIL_FROM_ADDRESS
    message["To"] = to_email
    message.set_content(text_body)
    message.add_alternative(html_body, subtype="html")

    try:
        if settings.SMTP_USE_SSL:
            smtp = smtplib.SMTP_SSL(
                settings.SMTP_HOST,
                settings.SMTP_PORT,
                timeout=5,
            )
        else:
            smtp = smtplib.SMTP(
                settings.SMTP_HOST,
                settings.SMTP_PORT,
                timeout=5,
            )

        with smtp:
            if settings.SMTP_USE_TLS:
                smtp.starttls()
            if settings.SMTP_USERNAME:
                smtp.login(
                    settings.SMTP_USERNAME,
                    settings.SMTP_PASSWORD,
                )
            smtp.send_message(message)
    except (smtplib.SMTPException, OSError):
        raise EmailDeliveryError("Password reset email could not be delivered") from None


def _send_brevo(to_email: str, subject: str, text_body: str, html_body: str) -> None:
    if not settings.BREVO_API_KEY or not settings.EMAIL_FROM_ADDRESS:
        raise EmailDeliveryError("Password reset email provider is not configured")

    payload = {
        "sender": {"email": settings.EMAIL_FROM_ADDRESS, "name": "LedgerSplit"},
        "to": [{
            "email": to_email,
            "contactPixelTrackingConsent": False,
            "removeTrackingPixel": True,
        }],
        "subject": subject,
        "textContent": text_body,
        "htmlContent": html_body,
    }
    try:
        with httpx.Client(timeout=5, follow_redirects=False, trust_env=False) as client:
            response = client.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={"api-key": settings.BREVO_API_KEY, "Accept": "application/json"},
                json=payload,
            )
            response.raise_for_status()
    except (httpx.HTTPError, ValueError):
        # Provider responses and transport exceptions may contain recipient or request data.
        raise EmailDeliveryError("Password reset email could not be delivered") from None
