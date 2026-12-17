# CRUD de coches + la consulta de coches libres entre dos fechas
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException

from auth import require_admin
from database import pool
from schemas import CarData

router = APIRouter(prefix="/api/cars", tags=["Coches"])

# esta parte se repite en varias consultas, asi solo la escribimos una vez
CAR_SELECT = """
    SELECT car.*, m.brand, m.name AS model_name, m.daily_price, b.name AS branch_name
    FROM cars car
    JOIN car_models m ON m.id = car.car_model_id
    JOIN branches b   ON b.id = car.branch_id
"""


# todos los coches, se puede filtrar por sucursal: /api/cars?branch_id=1
@router.get("", summary="Listar coches")
def get_cars(branch_id: int | None = None):
    with pool.connection() as conn:
        if branch_id:
            return conn.execute(CAR_SELECT + " WHERE car.branch_id = %s ORDER BY car.id", (branch_id,)).fetchall()
        return conn.execute(CAR_SELECT + " ORDER BY car.id").fetchall()


# coches libres en una sucursal entre dos fechas
# ejemplo: /api/cars/free?branch_id=1&pickup_at=2026-12-02T10:00:00&return_at=2026-12-05T10:00:00
# OJO: tiene que ir antes que /{car_id}, si no fastapi pensaria que "free" es un id
@router.get("/free", summary="Coches libres entre dos fechas")
def get_free_cars(branch_id: int, pickup_at: datetime, return_at: datetime):
    """
    Coches de una sucursal que no estan en el taller y no tienen ninguna reserva
    (que no este cancelada) que se cruce con esas fechas.

    Ejemplo de fecha: `2026-12-02T10:00:00`
    """
    if return_at <= pickup_at:
        raise HTTPException(status_code=400, detail="La devolucion tiene que ser despues de la recogida")

    with pool.connection() as conn:
        return conn.execute(
            CAR_SELECT + """
            WHERE car.branch_id = %s
              AND car.is_available = TRUE
              AND car.id NOT IN (
                  -- coches con una reserva (no cancelada) que se cruza con esas fechas
                  SELECT r.car_id FROM reservations r
                  WHERE r.status <> 'cancelled'
                    AND r.pickup_at < %s
                    AND r.return_at > %s
              )
            ORDER BY m.daily_price
            """,
            (branch_id, return_at, pickup_at),
        ).fetchall()


@router.get("/{car_id}", summary="Ver un coche")
def get_car(car_id: int):
    with pool.connection() as conn:
        car = conn.execute(CAR_SELECT + " WHERE car.id = %s", (car_id,)).fetchone()

    if car is None:
        raise HTTPException(status_code=404, detail="Coche no encontrado")
    return car


@router.post("", status_code=201, summary="Crear un coche (admin)")
def create_car(data: CarData, admin: dict = Depends(require_admin)):
    with pool.connection() as conn:
        return conn.execute(
            """
            INSERT INTO cars (car_model_id, branch_id, license_plate, color, year, mileage_km, is_available)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING *
            """,
            (data.car_model_id, data.branch_id, data.license_plate, data.color,
             data.year, data.mileage_km, data.is_available),
        ).fetchone()


@router.put("/{car_id}", summary="Editar un coche (admin)")
def update_car(car_id: int, data: CarData, admin: dict = Depends(require_admin)):
    with pool.connection() as conn:
        car = conn.execute(
            """
            UPDATE cars
            SET car_model_id = %s, branch_id = %s, license_plate = %s, color = %s,
                year = %s, mileage_km = %s, is_available = %s
            WHERE id = %s
            RETURNING *
            """,
            (data.car_model_id, data.branch_id, data.license_plate, data.color,
             data.year, data.mileage_km, data.is_available, car_id),
        ).fetchone()

    if car is None:
        raise HTTPException(status_code=404, detail="Coche no encontrado")
    return car


@router.delete("/{car_id}", summary="Borrar un coche (admin)")
def delete_car(car_id: int, admin: dict = Depends(require_admin)):
    with pool.connection() as conn:
        car = conn.execute("DELETE FROM cars WHERE id = %s RETURNING *", (car_id,)).fetchone()

    if car is None:
        raise HTTPException(status_code=404, detail="Coche no encontrado")
    return {"message": "Coche borrado", "car": car}
