from app.core.account_security import normalize_email


def test_normalize_email_strips_and_lowercases():
    assert normalize_email("  Test.User@Example.COM  ") == "test.user@example.com"
