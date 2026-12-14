# todo lo del login: contraseñas, tokens y permisos
import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from database import pool

JWT_SECRET = os.getenv("JWT_SECRET")
JWT_HOURS = 24  # el token dura un dia

if not JWT_SECRET:
    raise RuntimeError("Falta JWT_SECRET en el archivo .env")

bearer = HTTPBearer()


# guardamos el hash de la contraseña, nunca la contraseña tal cual
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def check_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        # pasa con los usuarios de prueba, que tienen un hash inventado
        return False


# el token lleva el id y el rol del usuario y caduca en 24h
def create_token(user: dict) -> str:
    data = {
        "sub": str(user["id"]),
        "role": user["role"],
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_HOURS),
    }
    return jwt.encode(data, JWT_SECRET, algorithm="HS256")


# se usa con Depends en las rutas que necesitan estar logueado
def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    try:
        data = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Token no valido o caducado")

    with pool.connection() as conn:
        user = conn.execute(
            "SELECT id, email, role, first_name, last_name, is_active FROM users WHERE id = %s",
            (int(data["sub"]),),
        ).fetchone()

    if user is None or not user["is_active"]:
        raise HTTPException(status_code=401, detail="Usuario no valido")

    return user


# igual que la anterior pero ademas tiene que ser admin
def require_admin(user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Solo para administradores")
    return user
