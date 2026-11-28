from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app import auth, config, rate_limit, sesion
from app.config import CORS_ALLOW_ORIGINS
from app.main import app

client = TestClient(app)

SECRETO = "s" * 40
EMAIL = "yo@example.com"


@pytest.fixture(autouse=True)
def google_configurado(monkeypatch):
    monkeypatch.setattr(config, "APP_TOKEN", "")
    monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", "cliente.apps.googleusercontent.com")
    monkeypatch.setattr(config, "SESSION_SECRET", SECRETO)
    monkeypatch.setattr(config, "ALLOWED_EMAILS", {EMAIL})
    rate_limit.reset()


def _login(datos=None, error=None):
    with patch("app.routes.auth._verificar_id_token") as verificar:
        if error:
            verificar.side_effect = error
        else:
            verificar.return_value = datos
        return client.post("/auth/google", json={"credential": "id-token"})


class TestSesion:
    def test_ida_y_vuelta(self):
        token, _ = sesion.emitir(EMAIL)
        assert sesion.verificar(token) == EMAIL

    def test_vencida(self):
        token, exp = sesion.emitir(EMAIL, ahora=1000)
        assert sesion.verificar(token, ahora=exp + 1) is None

    def test_firma_alterada(self):
        token, _ = sesion.emitir(EMAIL)
        prefijo, payload, firma = token.split(".")
        otro, _ = sesion.emitir("otro@example.com")
        # Payload de otra persona con la firma original: no debe pasar.
        assert sesion.verificar(f"{prefijo}.{otro.split('.')[1]}.{firma}") is None

    def test_otro_secreto_la_invalida(self, monkeypatch):
        token, _ = sesion.emitir(EMAIL)
        monkeypatch.setattr(config, "SESSION_SECRET", "x" * 40)
        assert sesion.verificar(token) is None

    def test_sacar_el_email_de_la_lista_la_cierra(self, monkeypatch):
        token, _ = sesion.emitir(EMAIL)
        monkeypatch.setattr(config, "ALLOWED_EMAILS", set())
        assert sesion.verificar(token) is None

    @pytest.mark.parametrize("basura", ["", "v1.a", "v2.a.b", "v1.!!.??", "v1..", None])
    def test_basura(self, basura):
        assert sesion.verificar(basura) is None


class TestLogin:
    def test_cuenta_permitida_recibe_sesion(self):
        response = _login({"email": "Yo@Example.com", "email_verified": True})

        assert response.status_code == 200
        body = response.json()
        assert body["email"] == EMAIL
        assert sesion.verificar(body["token"]) == EMAIL

    def test_cuenta_ajena_es_403(self):
        response = _login({"email": "intruso@example.com", "email_verified": True})
        assert response.status_code == 403

    def test_email_sin_verificar_es_403(self):
        response = _login({"email": EMAIL, "email_verified": False})
        assert response.status_code == 403

    def test_id_token_invalido_es_401(self):
        response = _login(error=ValueError("Token expired"))
        assert response.status_code == 401

    def test_google_caido_es_503_y_no_gasta_cupo(self, monkeypatch):
        from app.routes.auth import GoogleNoResponde

        monkeypatch.setattr(config, "AUTH_FAIL_LIMIT", 1)
        assert _login(error=GoogleNoResponde()).status_code == 503
        assert _login({"email": EMAIL, "email_verified": True}).status_code == 200

    def test_token_real_mal_formado_es_401(self):
        # Sin mock: la libreria rechaza el formato antes de ir a la red.
        response = client.post("/auth/google", json={"credential": "basura"})
        assert response.status_code == 401

    def test_los_fallos_bloquean_la_ip(self, monkeypatch):
        monkeypatch.setattr(config, "AUTH_FAIL_LIMIT", 2)
        _login(error=ValueError("x"))
        _login(error=ValueError("x"))

        # Bloqueada: ni siquiera una cuenta buena entra hasta que pase la ventana.
        response = _login({"email": EMAIL, "email_verified": True})
        assert response.status_code == 429

    def test_cuerpo_gigante_se_corta_antes_de_parsear(self):
        with patch("app.routes.auth._verificar_id_token") as verificar:
            response = client.post(
                "/auth/google",
                content=b'{"credential":"x","relleno":"' + b"a" * 20_000 + b'"}',
                headers={"Content-Type": "application/json"},
            )
        assert response.status_code == 413
        verificar.assert_not_called()

    def test_sin_content_length_se_rechaza(self):
        # Chunked: sin largo declarado no hay como acotar sin leer.
        response = client.post(
            "/auth/google",
            content=iter([b'{"credential":"x"}']),
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 413

    def test_sin_client_id_no_existe(self, monkeypatch):
        monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", "")
        assert _login({"email": EMAIL, "email_verified": True}).status_code == 404


class TestMiddleware:
    def test_sesion_valida_entra(self):
        token, _ = sesion.emitir(EMAIL)
        with patch("app.routes.wines.list_wines", return_value=[]):
            response = client.get("/api/wines", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200

    def test_sin_credencial_es_401(self):
        assert client.get("/api/wines").status_code == 401

    def test_sesion_en_x_app_token_no_sirve(self):
        # Cada credencial va en su cabecera: la sesion no es una clave compartida.
        token, _ = sesion.emitir(EMAIL)
        assert client.get("/api/wines", headers={"X-App-Token": token}).status_code == 401

    def test_la_clave_compartida_sigue_valiendo(self, monkeypatch):
        monkeypatch.setattr(config, "APP_TOKEN", "clave")
        with patch("app.routes.wines.list_wines", return_value=[]):
            response = client.get("/api/wines", headers={"X-App-Token": "clave"})
        assert response.status_code == 200

    def test_preflight_acepta_authorization(self):
        response = client.options(
            "/api/wines",
            headers={
                "Origin": CORS_ALLOW_ORIGINS[0],
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization",
            },
        )
        assert "authorization" in response.headers["access-control-allow-headers"].lower()


class TestArranque:
    def test_google_a_medias_aborta(self, monkeypatch):
        monkeypatch.setattr(config, "ALLOWED_EMAILS", set())
        with pytest.raises(RuntimeError, match="a medias"):
            auth.verify_token_is_configured()

    def test_secreto_corto_aborta(self, monkeypatch):
        monkeypatch.setattr(config, "SESSION_SECRET", "corto")
        with pytest.raises(RuntimeError, match="32"):
            auth.verify_token_is_configured()

    def test_cloud_run_solo_con_google_arranca(self, monkeypatch):
        monkeypatch.setenv("K_SERVICE", "svc")
        auth.verify_token_is_configured()
