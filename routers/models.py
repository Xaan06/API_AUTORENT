# CRUD de modelos de coche: el catalogo de la web
from fastapi import APIRouter, Depends, HTTPException

from auth import require_admin
from database import pool
from schemas import ModelData

router = APIRouter(prefix="/api/models", tags=["Modelos"])


# catalogo con filtros opcionales, por ejemplo /api/models?category=SUV&fuel=diesel
@router.get("", summary="Catalogo de modelos con filtros")
def get_models(category: str | None = None, fuel: str | None = None, transmission: str | None = None):
    """
    Todos los filtros son opcionales.
    - **category**: Pequeño, Compacto, SUV, Familiar, Eléctrico
    - **fuel**: gasoline, diesel, electric
    - **transmission**: manual, automatic
    """
    sql = """
        SELECT m.*, c.name AS category
        FROM car_models m
        JOIN car_categories c ON c.id = m.car_category_id
        WHERE 1 = 1
    """
    params = []

    # vamos añadiendo condiciones solo para los filtros que nos mandan
    if category:
        sql += " AND c.name = %s"
        params.append(category)
    if fuel:
        sql += " AND m.fuel = %s"
        params.append(fuel)
    if transmission:
        sql += " AND m.transmission = %s"
        params.append(transmission)

    sql += " ORDER BY m.daily_price"

    with pool.connection() as conn:
        return conn.execute(sql, params).fetchall()


@router.get("/{model_id}", summary="Ver un modelo")
def get_model(model_id: int):
    with pool.connection() as conn:
        model = conn.execute(
            """
            SELECT m.*, c.name AS category
            FROM car_models m
            JOIN car_categories c ON c.id = m.car_category_id
            WHERE m.id = %s
            """,
            (model_id,),
        ).fetchone()

    if model is None:
        raise HTTPException(status_code=404, detail="Modelo no encontrado")
    return model


@router.post("", status_code=201, summary="Crear un modelo (admin)")
def create_model(data: ModelData, admin: dict = Depends(require_admin)):
    with pool.connection() as conn:
        return conn.execute(
            """
            INSERT INTO car_models (car_category_id, brand, name, fuel, transmission, seats,
                                    trunk_capacity_liters, daily_price, deposit_amount, image_url)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING *
            """,
            (data.car_category_id, data.brand, data.name, data.fuel, data.transmission, data.seats,
             data.trunk_capacity_liters, data.daily_price, data.deposit_amount, data.image_url),
        ).fetchone()


@router.put("/{model_id}", summary="Editar un modelo (admin)")
def update_model(model_id: int, data: ModelData, admin: dict = Depends(require_admin)):
    with pool.connection() as conn:
        model = conn.execute(
            """
            UPDATE car_models
            SET car_category_id = %s, brand = %s, name = %s, fuel = %s, transmission = %s, seats = %s,
                trunk_capacity_liters = %s, daily_price = %s, deposit_amount = %s, image_url = %s
            WHERE id = %s
            RETURNING *
            """,
            (data.car_category_id, data.brand, data.name, data.fuel, data.transmission, data.seats,
             data.trunk_capacity_liters, data.daily_price, data.deposit_amount, data.image_url, model_id),
        ).fetchone()

    if model is None:
        raise HTTPException(status_code=404, detail="Modelo no encontrado")
    return model


@router.delete("/{model_id}", summary="Borrar un modelo (admin)")
def delete_model(model_id: int, admin: dict = Depends(require_admin)):
    with pool.connection() as conn:
        model = conn.execute("DELETE FROM car_models WHERE id = %s RETURNING *", (model_id,)).fetchone()

    if model is None:
        raise HTTPException(status_code=404, detail="Modelo no encontrado")
    return {"message": "Modelo borrado", "model": model}
