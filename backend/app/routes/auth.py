"""Entrar con Google: canjea el ID token por una sesion propia."""

import logging

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app import config, sesion
from app.auth import bloqueado, client_ip, demasiados_intentos, registrar_fallo

router = APIRouter()
logger = logging.getLogger(__name__)


class LoginGoogle(BaseModel):
    # Un ID token ronda 1-2 KB; el tope corta cuerpos absurdos antes de verificar.
    credential: str = Field(min_length=1, max_length=8192)


class GoogleNoResponde(Exception):
    """No se pudieron bajar los certificados: no es culpa de quien entra."""


def _verificar_id_token(credential: str) -> dict:
    """Valida firma, emisor, audiencia y vencimiento. ValueError si no sirve."""
    # Aca y no arriba: solo se usa al entrar, no en cada arranque en frio.
    from google.auth.transport import requests as google_requests
    from google.auth.exceptions import TransportError
    from google.oauth2 import id_token

    try:
        return id_token.verify_oauth2_token(
            credential, google_requests.Request(), config.GOOGLE_CLIENT_ID
        )
    except TransportError as exc:
        raise GoogleNoResponde from exc


# Sincrona a proposito: verificar baja los certificados de Google por red, y
# FastAPI la corre en un hilo aparte en vez de frenar el loop.
@router.post("/auth/google")
def login_google(body: LoginGoogle, request: Request):
    if not config.GOOGLE_CLIENT_ID:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Login con Google no configurado.")

    ip = client_ip(request)
    retry_after = bloqueado(ip)
    if retry_after is not None:
        return demasiados_intentos(retry_after)

    try:
        datos = _verificar_id_token(body.credential)
    except GoogleNoResponde:
        logger.exception("No se pudo verificar contra Google")
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Google no respondió. Probá de nuevo."
        ) from None
    except ValueError as exc:
        logger.warning("ID token de Google invalido desde %s: %s", ip, exc)
        registrar_fallo(ip)
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "No se pudo verificar la cuenta de Google."},
        )

    email = str(datos.get("email", ""))
    if not datos.get("email_verified") or not sesion.email_permitido(email):
        logger.warning("Cuenta de Google sin acceso desde %s: %s", ip, email)
        registrar_fallo(ip)
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"detail": "Esta cuenta de Google no tiene acceso a la cava."},
        )

    token, exp = sesion.emitir(email)
    return {"token": token, "email": email.lower(), "expira": exp}
