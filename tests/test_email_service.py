from app.services.email_service import build_password_reset_url
from unittest.mock import Mock, patch
import smtplib
import pytest
from app.services.email_service import EmailDeliveryError, send_password_reset_email
from app.core.config import settings


def test_password_reset_url_places_token_in_fragment(monkeypatch):
    monkeypatch.setattr(
        "app.services.email_service.settings.PASSWORD_RESET_URL_BASE",
        "https://ledger.example/reset-password",
    )

    url = build_password_reset_url("A" * 43)

    assert url == (
        "https://ledger.example/reset-password#token="
        + ("A" * 43)
    )


def test_smtp_failure_is_wrapped_without_exposing_raw_exception(monkeypatch):
    monkeypatch.setattr(settings, "SMTP_HOST", "127.0.0.1")
    monkeypatch.setattr(settings, "SMTP_PORT", 1025)
    monkeypatch.setattr(settings, "SMTP_USE_SSL", False)
    monkeypatch.setattr(settings, "SMTP_USE_TLS", False)
    monkeypatch.setattr(settings, "SMTP_USERNAME", "")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "")
    monkeypatch.setattr(settings, "EMAIL_FROM_ADDRESS", "no-reply@example.com")

    with patch(
        "app.services.email_service.smtplib.SMTP",
        side_effect=smtplib.SMTPException("Sensitive SMTP details"),
    ):
        with pytest.raises(EmailDeliveryError) as caught:
            send_password_reset_email(
                to_email="synthetic@example.com",
                raw_token="A" * 43,
            )

    assert "Sensitive" not in str(caught.value)
