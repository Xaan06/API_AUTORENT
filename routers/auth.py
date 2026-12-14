# registro, login y "quien soy"
from fastapi import APIRouter, Depends, HTTPException

from auth import check_password, create_token, get_current_user, hash_password
from database import pool
from schemas import LoginData, RegisterData

router = APIRouter(prefix="/api/auth", tags=["Login"])


# registro de clientes (cualquiera se puede registrar, siempre como customer)
@router.post("/register", status_code=201)
def register(data: RegisterData):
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


# login: si el email y la contraseña estan bien devolvemos un token
@router.post("/login")
def login(data: LoginData):
    with pool.connection() as conn:
        user = conn.execute(
            "SELECT id, email, password_hash, role, first_name, last_name, is_active FROM users WHERE email = %s",
            (data.email,),
        ).fetchone()

    # mismo mensaje si falla el email o la contraseña, asi no se sabe cual esta mal
    if user is None or not check_password(data.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Email o contraseña incorrectos")

    if not user["is_active"]:
        raise HTTPException(status_code=403, detail="Cuenta desactivada")

    del user["password_hash"]  # no devolvemos el hash nunca
    return {"token": create_token(user), "user": user}


# datos del usuario que esta logueado
@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return user
