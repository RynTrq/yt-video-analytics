from api.config import Settings


def test_allowed_origins_ignores_blank_values_and_adds_host_variants():
    settings = Settings.model_validate(
        {
            "DATABASE_URL": "postgresql+psycopg://user:pass@db:5432/app",
            "HOST": "localhost",
            "HOST_SCHEME": "http",
            "HOST_PORT": "3000",
            "CORS_ORIGINS": "https://app.example.com, , https://admin.example.com",
        }
    )

    assert settings.allowed_origins == [
        "http://localhost",
        "http://localhost:3000",
        "https://admin.example.com",
        "https://app.example.com",
    ]


def test_require_database_url_raises_clear_error_when_missing():
    settings = Settings.model_validate({})

    try:
        settings.require_database_url()
    except RuntimeError as exc:
        assert "DATABASE_URL is required" in str(exc)
    else:
        raise AssertionError("Expected missing DATABASE_URL to raise RuntimeError")
