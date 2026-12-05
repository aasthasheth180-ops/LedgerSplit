import asyncio
import json
import smtplib
import traceback
from unittest.mock import Mock, patch

import httpx
import pytest
from fastapi import BackgroundTasks

from app.core.config import settings
from app.services.email_service import EmailDeliveryError, build_password_reset_url, send_password_reset_email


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
    monkeypatch.setattr(settings, "EMAIL_PROVIDER", "smtp")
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


def test_local_mailpit_uses_smtp_without_contacting_brevo(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_PROVIDER", "smtp")
    monkeypatch.setattr(settings, "SMTP_HOST", "mailpit")
    monkeypatch.setattr(settings, "SMTP_PORT", 1025)
    monkeypatch.setattr(settings, "SMTP_USE_SSL", False)
    monkeypatch.setattr(settings, "SMTP_USE_TLS", False)
    monkeypatch.setattr(settings, "SMTP_USERNAME", "")
    monkeypatch.setattr(settings, "EMAIL_FROM_ADDRESS", "no-reply@example.com")
    with patch("app.services.email_service.smtplib.SMTP") as smtp, patch(
        "app.services.email_service.httpx.Client"
    ) as https:
        send_password_reset_email(to_email="synthetic@example.com", raw_token="A" * 43)
    smtp.assert_called_once_with("mailpit", 1025, timeout=5)
    message, = smtp.return_value.send_message.call_args.args
    assert message["To"] == "synthetic@example.com"
    assert message.is_multipart()
    https.assert_not_called()


@pytest.fixture
def brevo_settings(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_PROVIDER", "brevo")
    monkeypatch.setattr(settings, "BREVO_API_KEY", "synthetic-test-key")
    monkeypatch.setattr(settings, "EMAIL_FROM_ADDRESS", "no-reply@example.com")
    monkeypatch.setattr(settings, "PASSWORD_RESET_URL_BASE", "https://ledger.example/reset-password")


def mock_brevo(handler):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return patch("app.services.email_service.httpx.Client", return_value=client)


def test_brevo_delivers_reset_message_with_tracking_opt_out(brevo_settings):
    def handle(request):
        assert request.url == "https://api.brevo.com/v3/smtp/email"
        assert request.method == "POST"
        assert request.headers["api-key"] == "synthetic-test-key"
        payload = json.loads(request.content)
        assert payload["sender"] == {"email": "no-reply@example.com", "name": "LedgerSplit"}
        assert payload["to"] == [{
            "email": "synthetic@example.com",
            "contactPixelTrackingConsent": False,
            "removeTrackingPixel": True,
        }]
        assert payload["subject"] == "Reset your LedgerSplit password"
        reset_url = "https://ledger.example/reset-password#token=" + "A" * 43
        assert reset_url in payload["textContent"]
        assert f'href="{reset_url}"' in payload["htmlContent"]
        assert "15 minutes" in payload["textContent"]
        return httpx.Response(201, json={"messageId": "synthetic-id"})

    with mock_brevo(handle) as client:
        send_password_reset_email(to_email="synthetic@example.com", raw_token="A" * 43)
    client.assert_called_once_with(timeout=5, follow_redirects=False, trust_env=False)


@pytest.mark.parametrize("status", [302, 401, 429, 503, None])
def test_brevo_failure_is_sanitized_and_attempted_once(brevo_settings, status):
    sensitive = "synthetic private provider details"
    recipient = "synthetic@example.com"
    token = "A" * 43
    handler = Mock(side_effect=(
        lambda request: httpx.Response(status, text=sensitive, headers={"Location": "https://other.example"})
    ) if status else httpx.ReadTimeout(sensitive))
    with mock_brevo(handler):
        with pytest.raises(EmailDeliveryError, match="^Password reset email could not be delivered$") as caught:
            send_password_reset_email(to_email=recipient, raw_token=token)
    handler.assert_called_once()
    formatted = "".join(traceback.format_exception(caught.value))
    assert sensitive not in formatted
    assert "synthetic-test-key" not in formatted
    assert recipient not in formatted
    assert token not in formatted


@pytest.mark.parametrize("variable", ["BREVO_API_KEY", "EMAIL_FROM_ADDRESS"])
def test_brevo_requires_config_and_does_not_fallback_to_smtp(brevo_settings, monkeypatch, variable):
    monkeypatch.setattr(settings, variable, "")
    with patch("app.services.email_service.httpx.Client") as client, patch(
        "app.services.email_service.smtplib.SMTP"
    ) as smtp:
        with pytest.raises(EmailDeliveryError, match="provider is not configured"):
            send_password_reset_email(to_email="synthetic@example.com", raw_token="A" * 43)
    client.assert_not_called()
    smtp.assert_not_called()


def test_recovery_response_stays_generic_when_brevo_fails(brevo_settings, caplog, monkeypatch):
    from app.api import auth

    monkeypatch.setattr(auth, "enforce_ip_rate_limit", Mock())
    monkeypatch.setattr(auth, "enforce_account_rate_limit", Mock())
    monkeypatch.setattr(auth, "create_password_reset_token", Mock(side_effect=["A" * 43, None]))
    known_tasks = BackgroundTasks()
    unknown_tasks = BackgroundTasks()

    with mock_brevo(lambda request: httpx.Response(503, text="synthetic private provider details")):
        known = auth.forgot_password(auth.ForgotPasswordRequest(email="synthetic@example.com"), Mock(), known_tasks, Mock())
        unknown = auth.forgot_password(auth.ForgotPasswordRequest(email="unknown@example.com"), Mock(), unknown_tasks, Mock())
        assert known == unknown
        assert len(known_tasks.tasks) == 1
        assert not unknown_tasks.tasks
        asyncio.run(known_tasks())
    assert "Password reset email delivery failed" in caplog.text
    for private_value in ("synthetic@example.com", "A" * 43, "synthetic-test-key", "synthetic private provider details"):
        assert private_value not in caplog.text
