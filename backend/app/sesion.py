"""Sesion propia, firmada, que se entrega despues de entrar con Google.

El ID token de Google dura una hora: pedirlo en cada pedido obligaria a
reloguearse todo el tiempo. Se canjea una vez por esto, que dura semanas.

Formato: `v1.<payload>.<firma>`, base64url sin relleno. El payload es
`{"email", "exp"}` y la firma un HMAC-SHA256 con SESSION_SECRET. Rotar el
secreto cierra todas las sesiones; sacar un email de ALLOWED_EMAILS cierra la
suya, porque se vuelve a mirar en cada pedido.
"""

import base64
import hashlib
import hmac
import json
import time

from app import config

PREFIJO = "v1"


def _b64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode()


def _unb64(texto: str) -> bytes:
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def _firmar(payload: str) -> str:
    clave = config.SESSION_SECRET.encode()
    return _b64(hmac.new(clave, f"{PREFIJO}.{payload}".encode(), hashlib.sha256).digest())


def email_permitido(email: str) -> bool:
    return email.strip().lower() in config.ALLOWED_EMAILS


def emitir(email: str, ahora: float | None = None) -> tuple[str, int]:
    """Devuelve el token y su vencimiento en segundos epoch."""
    exp = int((ahora or time.time()) + config.SESSION_TTL_DAYS * 86400)
    payload = _b64(json.dumps({"email": email.lower(), "exp": exp}).encode())
    return f"{PREFIJO}.{payload}.{_firmar(payload)}", exp


def verificar(token: str | None, ahora: float | None = None) -> str | None:
    """El email de la sesion si es valida, vigente y sigue permitida."""
    if not token or not config.SESSION_SECRET:
        return None

    partes = token.split(".")
    if len(partes) != 3 or partes[0] != PREFIJO:
        return None
    _, payload, firma = partes

    # Tiempo constante: un == comun filtra cuanto del prefijo coincide.
    if not hmac.compare_digest(firma, _firmar(payload)):
        return None

    try:
        datos = json.loads(_unb64(payload))
        email, exp = str(datos["email"]), int(datos["exp"])
    except (ValueError, KeyError, TypeError):
        return None

    if exp <= (ahora or time.time()) or not email_permitido(email):
        return None
    return email
