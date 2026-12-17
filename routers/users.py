# CRUD de usuarios
from fastapi import APIRouter, Depends, HTTPException

from auth import get_current_user, hash_password, require_admin
from database import pool
from schemas import UserCreate, UserUpdate

router = APIRouter(prefix="/api/users", tags=["Usuarios"])

# columnas que devolvemos (todas menos el hash de la contraseña)
USER_FIELDS = """id, email, role, first_name, last_name, document_type, document_number,
                 driving_license_number, driving_license_expiry, birth_date, phone, address,
                 is_active, created_at"""


# un cliente solo puede ver o tocar su propio usuario, el admin todos
def check_owner(user_id: int, current_user: dict):
    if current_user["role"] != "admin" and current_user["id"] != user_id:
        raise HTTPException(status_code=403, detail="No puedes acceder a otro usuario")


@router.get("", summary="Listar todos los usuarios (admin)")
def get_users(admin: dict = Depends(require_admin)):
    with pool.connection() as conn:
        return conn.execute(f"SELECT {USER_FIELDS} FROM users ORDER BY id").fetchall()


@router.get("/{user_id}", summary="Ver un usuario (el propio o admin)")
def get_user(user_id: int, current_user: dict = Depends(get_current_user)):
    check_owner(user_id, current_user)

    with pool.connection() as conn:
        user = conn.execute(f"SELECT {USER_FIELDS} FROM users WHERE id = %s", (user_id,)).fetchone()

    if user is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return user


@router.post("", status_code=201, summary="Crear un usuario (admin)")
def create_user(data: UserCreate, admin: dict = Depends(require_admin)):
    with pool.connection() as conn:
        return conn.execute(
            f"""
            INSERT INTO users (email, password_hash, role, first_name, last_name,
                               document_type, document_number, driving_license_number,
                               driving_license_expiry, birth_date, phone, address)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING {USER_FIELDS}
            """,
            (data.email, hash_password(data.password), data.role, data.first_name, data.last_name,
             data.document_type, data.document_number, data.driving_license_number,
             data.driving_license_expiry, data.birth_date, data.phone, data.address),
        ).fetchone()


@router.put("/{user_id}", summary="Editar el perfil (el propio o admin)")
def update_user(user_id: int, data: UserUpdate, current_user: dict = Depends(get_current_user)):
    check_owner(user_id, current_user)

    with pool.connection() as conn:
        user = conn.execute(
            f"""
            UPDATE users SET first_name = %s, last_name = %s, phone = %s, address = %s
            WHERE id = %s
            RETURNING {USER_FIELDS}
            """,
            (data.first_name, data.last_name, data.phone, data.address, user_id),
        ).fetchone()

    if user is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return user


@router.delete("/{user_id}", summary="Borrar un usuario (admin)")
def delete_user(user_id: int, admin: dict = Depends(require_admin)):
    if user_id == admin["id"]:
        raise HTTPException(status_code=400, detail="No te puedes borrar a ti mismo")

    with pool.connection() as conn:
        user = conn.execute("DELETE FROM users WHERE id = %s RETURNING id, email", (user_id,)).fetchone()

    if user is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return {"message": "Usuario borrado", "user": user}
