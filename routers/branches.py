# CRUD de sucursales: verlas es publico, crear/editar/borrar solo admin
from fastapi import APIRouter, Depends, HTTPException

from auth import require_admin
from database import pool
from schemas import BranchData

router = APIRouter(prefix="/api/branches", tags=["Sucursales"])


@router.get("", summary="Listar sucursales")
def get_branches():
    with pool.connection() as conn:
        return conn.execute("SELECT * FROM branches ORDER BY city, name").fetchall()


@router.get("/{branch_id}", summary="Ver una sucursal")
def get_branch(branch_id: int):
    with pool.connection() as conn:
        branch = conn.execute("SELECT * FROM branches WHERE id = %s", (branch_id,)).fetchone()

    if branch is None:
        raise HTTPException(status_code=404, detail="Sucursal no encontrada")
    return branch


@router.post("", status_code=201, summary="Crear una sucursal (admin)")
def create_branch(data: BranchData, admin: dict = Depends(require_admin)):
    with pool.connection() as conn:
        return conn.execute(
            """
            INSERT INTO branches (name, address, city, postal_code, phone,
                                  opening_time, closing_time, latitude, longitude)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING *
            """,
            (data.name, data.address, data.city, data.postal_code, data.phone,
             data.opening_time, data.closing_time, data.latitude, data.longitude),
        ).fetchone()


@router.put("/{branch_id}", summary="Editar una sucursal (admin)")
def update_branch(branch_id: int, data: BranchData, admin: dict = Depends(require_admin)):
    with pool.connection() as conn:
        branch = conn.execute(
            """
            UPDATE branches
            SET name = %s, address = %s, city = %s, postal_code = %s, phone = %s,
                opening_time = %s, closing_time = %s, latitude = %s, longitude = %s
            WHERE id = %s
            RETURNING *
            """,
            (data.name, data.address, data.city, data.postal_code, data.phone,
             data.opening_time, data.closing_time, data.latitude, data.longitude, branch_id),
        ).fetchone()

    if branch is None:
        raise HTTPException(status_code=404, detail="Sucursal no encontrada")
    return branch


@router.delete("/{branch_id}", summary="Borrar una sucursal (admin)")
def delete_branch(branch_id: int, admin: dict = Depends(require_admin)):
    with pool.connection() as conn:
        branch = conn.execute("DELETE FROM branches WHERE id = %s RETURNING *", (branch_id,)).fetchone()

    if branch is None:
        raise HTTPException(status_code=404, detail="Sucursal no encontrada")
    return {"message": "Sucursal borrada", "branch": branch}
