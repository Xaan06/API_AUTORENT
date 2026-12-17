# registro, login y "quien soy"
import time

from fastapi import APIRouter, Depends, HTTPException

from auth import check_password, create_token, get_current_user, hash_password
from database import pool
from schemas import LoginData, RegisterData

router = APIRouter(prefix="/api/auth", tags=["Login"])

# proteccion contra fuerza bruta (probar contraseñas una detras de otra):
# despues de 5 intentos fallidos seguidos, ese email queda bloqueado 5 minutos
# se guarda en memoria, asi que si se reinicia la api se pierde (para esta practica es suficiente)
MAX_ATTEMPTS = 5
BLOCK_SECONDS = 300
failed_logins = {}  # email -> (intentos fallidos, hora del ultimo fallo)


def check_blocked(email: str):
    attempts, last_fail = failed_logins.get(email, (0, 0))
    if attempts >= MAX_ATTEMPTS and time.time() - last_fail < BLOCK_SECONDS:
        raise HTTPException(status_code=429, detail="Demasiados intentos fallidos, prueba en 5 minutos")


def add_failed_login(email: str):
    attempts, last_fail = failed_logins.get(email, (0, 0))
    if time.time() - last_fail >= BLOCK_SECONDS:
        attempts = 0  # si ya ha pasado el bloqueo, empezamos a contar de nuevo
    failed_logins[email] = (attempts + 1, time.time())


@router.post("/register", status_code=201, summary="Registrarse como cliente")
def register(data: RegisterData):
    """
    Crea una cuenta de cliente y devuelve un token para que ya quede logueado.
    Siempre se registra como `customer`: los admin solo los puede crear otro admin.
    """
    with pool.connection() as conn:
        user = conn.execute(
            """
            INSERT INTO users (email, password_hash, role, first_name, last_name,
                               document_type, document_number, driving_license_number,
                               driving_license_expiry, birth_date, phone, address)
            VALUES (%s, %s, 'customer', %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id, email, role, first_name, last_name
            """,
            (data.email, hash_password(data.password), data.first_name, data.last_name,
             data.document_type, data.document_number, data.driving_license_number,
             data.driving_license_expiry, data.birth_date, data.phone, data.address),
        ).fetchone()

    return {"token": create_token(user), "user": user}


@router.post("/login", summary="Iniciar sesion con email y contraseña")
def login(data: LoginData):
    """
    Si el email y la contraseña son correctos devuelve un token JWT.
    Para usarlo en Swagger: boton **Authorize** y pegar el token.

    Despues de 5 intentos fallidos el email se bloquea 5 minutos (error 429).
    """
    email = data.email.lower()
    check_blocked(email)

    with pool.connection() as conn:
        user = conn.execute(
            "SELECT id, email, password_hash, role, first_name, last_name, is_active FROM users WHERE LOWER(email) = %s",
            (email,),
        ).fetchone()

    # mismo mensaje si falla el email o la contraseña, asi no se sabe cual esta mal
    if user is None or not check_password(data.password, user["password_hash"]):
        add_failed_login(email)
        raise HTTPException(status_code=401, detail="Email o contraseña incorrectos")

    if not user["is_active"]:
        raise HTTPException(status_code=403, detail="Cuenta desactivada")

    failed_logins.pop(email, None)  # login correcto: borramos los fallos
    del user["password_hash"]  # no devolvemos el hash nunca
    return {"token": create_token(user), "user": user}


@router.get("/me", summary="Ver el usuario logueado")
def me(user: dict = Depends(get_current_user)):
    """Devuelve los datos del usuario al que pertenece el token."""
    return user
