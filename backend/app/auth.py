"""Acceso: entrar con Google o con la clave compartida.

Con Google, /auth/google canjea el ID token por una sesion propia (ver
`sesion.py`) que el frontend manda en `Authorization: Bearer`. La clave
compartida, en `X-App-Token`, sigue valiendo mientras APP_TOKEN este definida.

Sin ninguna de las dos configurada la API queda abierta, comodo en local.
"""

import logging
import os
import secrets

from fastapi import Request, status
from fastapi.responses import JSONResponse

from app import config, rate_limit, sesion

# Abiertas para cualquiera: /health lo consulta la plataforma, /auth/google es
# la puerta de entrada (con su propio limite de fallos) y OPTIONS es el
# preflight de CORS, que el navegador manda sin cabeceras propias.
OPEN_PATHS = {"/health", "/auth/google"}

# Un ID token ronda 1-2 KB. El tope va por Content-Length y antes de leer nada:
# la ruta es publica y FastAPI parsea el JSON entero antes de entrar a ella.
LOGIN_PATH = "/auth/google"
LOGIN_MAX_BYTES = 16 * 1024

logger = logging.getLogger(__name__)


def auth_configurada() -> bool:
    return bool(config.APP_TOKEN or config.SESSION_SECRET)


def verify_token_is_configured() -> None:
    """Aborta el arranque si la API quedaria abierta o mal armada en produccion.

    Sin credenciales el middleware deja pasar todo, que es lo comodo en local
    pero seria un desastre silencioso en Cloud Run. `K_SERVICE` la define Cloud
    Run solo, asi que un deploy que olvide la variable falla al levantar en vez
    de publicar la cava entera.
    """
    en_cloud_run = bool(os.getenv("K_SERVICE"))
    google = [config.GOOGLE_CLIENT_ID, config.SESSION_SECRET, config.ALLOWED_EMAILS]

    # A medio configurar es peor que nada: el login fallaria o, con un secreto
    # corto, las sesiones se podrian falsificar a fuerza bruta.
    if any(google) and not all(google):
        raise RuntimeError(
            "Login con Google a medias: hacen falta GOOGLE_CLIENT_ID, "
            "SESSION_SECRET y ALLOWED_EMAILS juntos."
        )
    if config.SESSION_SECRET and len(config.SESSION_SECRET) < 32:
        raise RuntimeError("SESSION_SECRET tiene que tener al menos 32 caracteres.")

    if auth_configurada():
        return

    if en_cloud_run:
        raise RuntimeError(
            "Sin APP_TOKEN ni login con Google en Cloud Run: la API quedaria abierta."
        )

    logger.warning("Sin credenciales: la API esta ABIERTA. Solo para desarrollo local.")


def _clave_valida(token: str | None) -> bool:
    # Comparacion de tiempo constante: un == comun filtra el largo del prefijo
    # coincidente y permite adivinar el token caracter por caracter.
    return bool(token and config.APP_TOKEN) and secrets.compare_digest(token, config.APP_TOKEN)


def _sesion(request: Request) -> str | None:
    esquema, _, token = request.headers.get("Authorization", "").partition(" ")
    return sesion.verificar(token) if esquema.lower() == "bearer" else None


def bloqueado(ip: str) -> int | None:
    """Segundos de espera si la IP ya agoto sus fallos; None si puede intentar.

    Se consulta antes de comparar: si ya se paso de fallos, ni siquiera se mira
    la credencial, asi el bloqueo no se puede sortear acertando de casualidad.
    """
    permitido, retry_after = rate_limit.check(
        f"auth:{ip}",
        limit=config.AUTH_FAIL_LIMIT,
        window_seconds=config.AUTH_FAIL_WINDOW_SECONDS,
        peek=True,
    )
    return None if permitido else retry_after


def registrar_fallo(ip: str) -> None:
    # Solo los fallos gastan cupo: quien tiene la clave nunca se bloquea.
    rate_limit.check(
        f"auth:{ip}",
        limit=config.AUTH_FAIL_LIMIT,
        window_seconds=config.AUTH_FAIL_WINDOW_SECONDS,
    )


def demasiados_intentos(retry_after: int) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        content={"detail": "Demasiados intentos. Probá más tarde."},
        headers={"Retry-After": str(retry_after)},
    )


def client_ip(request: Request) -> str:
    """IP del cliente, contando desde el final de X-Forwarded-For.

    La cabecera la arma quien llama y los proxies van AGREGANDO al final, asi
    que las primeras entradas son las que el cliente escribio y las ultimas las
    que puso la infraestructura. Tomar la primera dejaba el limite por IP en
    manos del atacante: mandando una IP inventada distinta en cada pedido, cada
    uno estrenaba cupo. Verificado contra produccion antes de arreglarlo.

    Se cuenta `TRUSTED_PROXY_HOPS` desde el final: en Cloud Run, 1.
    """
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        cadena = [parte.strip() for parte in forwarded.split(",") if parte.strip()]
        if cadena:
            # Si vienen menos entradas que saltos esperados, la mas a la
            # izquierda es lo mas confiable que hay.
            indice = max(0, len(cadena) - config.TRUSTED_PROXY_HOPS)
            return cadena[indice]

    return request.client.host if request.client else "desconocido"


async def token_middleware(request: Request, call_next):
    """Corta el pedido antes de que FastAPI valide el cuerpo.

    Como dependencia de router, un POST mal formado devolvia 422 en vez de 401:
    el esquema se valida antes que las dependencias, y eso filtra la forma del
    cuerpo a quien no esta autenticado.
    """
    if request.url.path == LOGIN_PATH and request.method == "POST":
        largo = request.headers.get("Content-Length", "")
        if not largo.isdigit() or int(largo) > LOGIN_MAX_BYTES:
            return JSONResponse(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                content={"detail": "Pedido demasiado grande."},
            )

    if (
        not auth_configurada()
        or request.url.path in OPEN_PATHS
        or request.method == "OPTIONS"
    ):
        return await call_next(request)

    ip = client_ip(request)

    retry_after = bloqueado(ip)
    if retry_after is not None:
        logger.warning("Demasiados intentos de token fallidos desde %s", ip)
        return demasiados_intentos(retry_after)

    if not (_sesion(request) or _clave_valida(request.headers.get("X-App-Token"))):
        logger.warning(
            "Token invalido desde %s (X-Forwarded-For crudo: %r)",
            ip, request.headers.get("X-Forwarded-For", ""),
        )
        registrar_fallo(ip)
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "Token invalido o ausente."},
        )

    return await call_next(request)
