import smtplib
from email.message import EmailMessage
from urllib.parse import urlencode

from app.core.config import settings


class EmailDeliveryError(RuntimeError):
    pass


def build_password_reset_url(raw_token: str) -> str:
    return f"{settings.PASSWORD_RESET_URL_BASE}#{urlencode({'token': raw_token})}"


def send_password_reset_email(*, to_email: str, raw_token: str) -> None:
    if not settings.SMTP_HOST:
        return

    reset_url = build_password_reset_url(raw_token)
    message = EmailMessage()
    message["Subject"] = "Reset your LedgerSplit password"
    message["From"] = settings.EMAIL_FROM_ADDRESS
    message["To"] = to_email
    message.set_content(
        "We received a request to reset your LedgerSplit password.\n\n"
        f"Use this link within 15 minutes:\n{reset_url}\n\n"
        "If you did not request this, you can ignore this email."
    )
    message.add_alternative(
        "<p>We received a request to reset your LedgerSplit password.</p>"
        "<p>Use this link within 15 minutes:</p>"
        f'<p><a href="{reset_url}">Reset your password</a></p>'
        "<p>If you did not request this, you can ignore this email.</p>",
        subtype="html",
    )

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
    except (smtplib.SMTPException, OSError, TimeoutError) as exc:
        raise EmailDeliveryError(
            "Password reset email could not be delivered"
        ) from exc
