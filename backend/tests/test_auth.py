from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app import auth, config, sesion
from app.config import CORS_ALLOW_ORIGINS
from app.main import app

client = TestClient(app)

SECRETO = "s" * 40
EMAIL = "yo@example.com"


@pytest.fixture(autouse=True)
def cuenta_permitida(monkeypatch):
    monkeypatch.setattr(config, "ALLOWED_EMAILS", {EMAIL})


def bueno() -> dict:
    """Una sesion valida; se emite con el secreto que este puesto en ese momento."""
    return {"Authorization": f"Bearer {sesion.emitir(EMAIL)[0]}"}


def test_health_stays_open():
    # La plataforma consulta /health sin credenciales.
    with patch.object(config, "SESSION_SECRET", SECRETO):
        assert client.get("/health").status_code == 200


def test_request_without_token_is_rejected():
    with patch.object(config, "SESSION_SECRET", SECRETO):
        assert client.get("/api/wines").status_code == 401


def test_wrong_token_is_rejected():
    with patch.object(config, "SESSION_SECRET", SECRETO):
        response = client.get("/api/wines", headers={"Authorization": "Bearer otra-cosa"})

    assert response.status_code == 401


def test_valid_token_reaches_the_route():
    with (
        patch.object(config, "SESSION_SECRET", SECRETO),
        patch("app.routes.wines.list_wines", return_value=[]) as listed,
    ):
        response = client.get("/api/wines", headers=bueno())

    assert response.status_code == 200
    listed.assert_called_once()


def test_bad_body_without_token_is_401_not_422():
    # Como dependencia de router el esquema se validaba primero y respondia 422,
    # revelando la forma del cuerpo a quien no esta autenticado.
    with patch.object(config, "SESSION_SECRET", SECRETO):
        response = client.post("/api/wines", json={"bodega": "X"})

    assert response.status_code == 401


def test_rejection_keeps_cors_headers():
    # Sin las cabeceras de CORS el navegador esconde el 401 y no se ve el motivo.
    with patch.object(config, "SESSION_SECRET", SECRETO):
        response = client.get(
            "/api/wines", headers={"Origin": CORS_ALLOW_ORIGINS[0]}
        )

    assert response.status_code == 401
    assert response.headers["access-control-allow-origin"] == CORS_ALLOW_ORIGINS[0]


def test_preflight_needs_no_token():
    # El navegador manda el preflight sin cabeceras propias.
    with patch.object(config, "SESSION_SECRET", SECRETO):
        response = client.options(
            "/api/wines",
            headers={
                "Origin": CORS_ALLOW_ORIGINS[0],
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization",
            },
        )

    assert response.status_code == 200
    assert "authorization" in response.headers["access-control-allow-headers"].lower()


def test_open_api_when_no_token_configured():
    # Sin login configurado (desarrollo local) no se exige nada.
    with (
        patch.object(config, "SESSION_SECRET", ""),
        patch("app.routes.wines.list_wines", return_value=[]),
    ):
        assert client.get("/api/wines").status_code == 200


class TestTokenConfigurado:
    """Sin login el middleware deja pasar todo: en Cloud Run eso no puede pasar
    en silencio."""

    @pytest.fixture
    def sin_login(self, monkeypatch):
        monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", "")
        monkeypatch.setattr(config, "SESSION_SECRET", "")
        monkeypatch.setattr(config, "ALLOWED_EMAILS", set())

    def test_cloud_run_sin_login_aborta_el_arranque(self, monkeypatch, sin_login):
        monkeypatch.setenv("K_SERVICE", "digital-wine-cellar-backend")

        with pytest.raises(RuntimeError, match="abierta"):
            auth.verify_token_is_configured()

    def test_cloud_run_con_login_arranca(self, monkeypatch):
        monkeypatch.setenv("K_SERVICE", "digital-wine-cellar-backend")
        monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", "cliente")
        monkeypatch.setattr(config, "SESSION_SECRET", SECRETO)

        auth.verify_token_is_configured()

    def test_local_sin_login_arranca_abierto(self, monkeypatch, sin_login):
        # Es el modo comodo de desarrollo y tiene que seguir funcionando.
        monkeypatch.delenv("K_SERVICE", raising=False)

        auth.verify_token_is_configured()
