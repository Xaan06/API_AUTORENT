# categorias de coche (solo hace falta verlas)
from fastapi import APIRouter

from database import pool

router = APIRouter(prefix="/api/categories", tags=["Categorias"])


@router.get("", summary="Listar categorias")
def get_categories():
    with pool.connection() as conn:
        return conn.execute("SELECT * FROM car_categories ORDER BY name").fetchall()
