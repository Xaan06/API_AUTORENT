# login con github (oauth)
#
# como funciona:
# 1. el usuario abre /api/auth/github y le mandamos a github
# 2. en github acepta darnos permiso para ver su email
# 3. github le devuelve a /api/auth/github/callback con un "code"
# 4. cambiamos ese code por un token de github y le pedimos a github su email
# 5. si ese email es de un usuario nuestro, le damos nuestro token jwt como en el login normal
#
# no guardamos nada de github en la base de datos: unimos la cuenta por el email
import os
import secrets
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

from auth import create_token
from database import pool

router = APIRouter(prefix="/api/auth/github", tags=["Login con GitHub"])

CLIENT_ID = os.getenv("GITHUB_CLIENT_ID")
CLIENT_SECRET = os.getenv("GITHUB_CLIENT_SECRET")
CALLBACK_URL = os.getenv("GITHUB_CALLBACK_URL", "http://127.0.0.1:8000/api/auth/github/callback")

AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
TOKEN_URL = "https://github.com/login/oauth/access_token"
EMAILS_URL = "https://api.github.com/user/emails"


def check_config():
    if not CLIENT_ID or not CLIENT_SECRET:
        raise HTTPException(status_code=503, detail="El login con GitHub no esta configurado en el .env")


@router.get("", summary="Iniciar sesion con GitHub")
def github_login():
    """
    Redirige a la pagina de GitHub para que el usuario acepte.

    **No se puede probar desde Swagger** porque es una redireccion:
    abre esta ruta directamente en el navegador.
    """
    check_config()

    # el state es un codigo aleatorio que guardamos en una cookie
    # cuando github nos devuelva al usuario comprobamos que es el mismo (proteccion CSRF)
    state = secrets.token_urlsafe(32)

    params = {
        "client_id": CLIENT_ID,
        "redirect_uri": CALLBACK_URL,
        "scope": "user:email",  # solo pedimos permiso para ver el email
        "state": state,
    }

    response = RedirectResponse(f"{AUTHORIZE_URL}?{urlencode(params)}")
    response.set_cookie("github_state", state, max_age=600, httponly=True, samesite="lax")
    return response


@router.get("/callback", summary="Respuesta de GitHub")
def github_callback(request: Request, code: str | None = None, state: str | None = None):
    """
    GitHub redirige aqui despues de que el usuario acepte.
    Si el email de GitHub es de un usuario registrado, devuelve un token JWT.
    """
    check_config()

    # comprobar que el state es el mismo que guardamos en la cookie
    saved_state = request.cookies.get("github_state")
    if not code or not state or not saved_state or not secrets.compare_digest(state, saved_state):
        raise HTTPException(status_code=400, detail="La peticion de GitHub no es valida, vuelve a empezar el login")

    try:
        with httpx.Client(timeout=10) as client:
            # cambiar el code por un token de github
            token_response = client.post(
                TOKEN_URL,
                data={
                    "client_id": CLIENT_ID,
                    "client_secret": CLIENT_SECRET,
                    "code": code,
                    "redirect_uri": CALLBACK_URL,
                },
                headers={"Accept": "application/json"},
            )
            token_response.raise_for_status()
            github_token = token_response.json().get("access_token")

            if not github_token:
                raise HTTPException(status_code=400, detail="GitHub no ha aceptado el codigo, vuelve a empezar el login")

            # pedir a github los emails del usuario
            emails_response = client.get(
                EMAILS_URL,
                headers={"Authorization": f"Bearer {github_token}", "Accept": "application/vnd.github+json"},
            )
            emails_response.raise_for_status()
            emails = emails_response.json()

    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="No se ha podido hablar con GitHub")

    # solo nos fiamos del email principal y verificado
    email = None
    for item in emails:
        if item.get("primary") and item.get("verified"):
            email = item["email"]

    if email is None:
        raise HTTPException(status_code=400, detail="Tu cuenta de GitHub no tiene un email principal verificado")

    with pool.connection() as conn:
        user = conn.execute(
            "SELECT id, email, role, first_name, last_name, is_active FROM users WHERE LOWER(email) = LOWER(%s)",
            (email,),
        ).fetchone()

    if user is None:
        raise HTTPException(
            status_code=404,
            detail=f"No hay ninguna cuenta con el email {email}. Registrate primero con ese email.",
        )
    if not user["is_active"]:
        raise HTTPException(status_code=403, detail="Cuenta desactivada")

    # mismo token que el login normal
    response = JSONResponse({"token": create_token(user), "user": user})
    response.delete_cookie("github_state")
    return response
