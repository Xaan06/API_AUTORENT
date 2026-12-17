# CRUD de reservas
import math

from fastapi import APIRouter, Depends, HTTPException

from auth import get_current_user, require_admin
from database import pool
from schemas import ReservationData, StatusData

router = APIRouter(prefix="/api/reservations", tags=["Reservas"])

# la reserva con los datos del coche y las sucursales, para que la web no tenga que hacer mas peticiones
RESERVATION_SELECT = """
    SELECT r.*, u.email AS user_email, car.license_plate, m.brand, m.name AS model_name,
           bp.name AS pickup_branch, br.name AS return_branch
    FROM reservations r
    JOIN users u      ON u.id = r.user_id
    JOIN cars car     ON car.id = r.car_id
    JOIN car_models m ON m.id = car.car_model_id
    JOIN branches bp  ON bp.id = r.pickup_branch_id
    JOIN branches br  ON br.id = r.return_branch_id
"""


# comprueba el coche y calcula el precio (precio por dia * dias)
def calculate_price(conn, data: ReservationData):
    if data.return_at <= data.pickup_at:
        raise HTTPException(status_code=400, detail="La devolucion tiene que ser despues de la recogida")

    car = conn.execute(
        """
        SELECT car.branch_id, car.is_available, m.daily_price
        FROM cars car JOIN car_models m ON m.id = car.car_model_id
        WHERE car.id = %s
        """,
        (data.car_id,),
    ).fetchone()

    if car is None:
        raise HTTPException(status_code=404, detail="Coche no encontrado")
    if not car["is_available"]:
        raise HTTPException(status_code=409, detail="El coche esta en el taller")
    if car["branch_id"] != data.pickup_branch_id:
        raise HTTPException(status_code=409, detail="El coche no esta en esa sucursal")

    # cada 24h empezadas cuentan como un dia (25 horas = 2 dias)
    hours = (data.return_at - data.pickup_at).total_seconds() / 3600
    days = math.ceil(hours / 24)
    return car["daily_price"] * days


# el admin ve todas las reservas y el cliente solo las suyas
@router.get("", summary="Listar reservas (las propias, o todas si es admin)")
def get_reservations(user: dict = Depends(get_current_user)):
    with pool.connection() as conn:
        if user["role"] == "admin":
            return conn.execute(RESERVATION_SELECT + " ORDER BY r.pickup_at DESC").fetchall()
        return conn.execute(
            RESERVATION_SELECT + " WHERE r.user_id = %s ORDER BY r.pickup_at DESC", (user["id"],)
        ).fetchall()


@router.get("/{reservation_id}", summary="Ver una reserva")
def get_reservation(reservation_id: int, user: dict = Depends(get_current_user)):
    with pool.connection() as conn:
        reservation = conn.execute(RESERVATION_SELECT + " WHERE r.id = %s", (reservation_id,)).fetchone()

    if reservation is None:
        raise HTTPException(status_code=404, detail="Reserva no encontrada")
    if user["role"] != "admin" and reservation["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Esta reserva no es tuya")
    return reservation


# crear reserva: el usuario sale del token y el precio lo calculamos aqui
# si el coche ya esta reservado en esas fechas salta el EXCLUDE de la base de datos (409)
@router.post("", status_code=201, summary="Crear una reserva")
def create_reservation(data: ReservationData, user: dict = Depends(get_current_user)):
    """
    La reserva se crea a nombre del usuario del token y el precio lo calcula la API
    (precio por dia del modelo x dias, cada 24h empezadas cuentan como un dia).

    Errores: 409 si el coche esta en el taller, no esta en esa sucursal
    o ya esta reservado en esas fechas.
    """
    with pool.connection() as conn:
        price = calculate_price(conn, data)

        return conn.execute(
            """
            INSERT INTO reservations (user_id, car_id, pickup_branch_id, return_branch_id,
                                      pickup_at, return_at, total_price)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING *
            """,
            (user["id"], data.car_id, data.pickup_branch_id, data.return_branch_id,
             data.pickup_at, data.return_at, price),
        ).fetchone()


# modificar una reserva: solo se puede si todavia esta pendiente
@router.put("/{reservation_id}", summary="Modificar una reserva pendiente")
def update_reservation(reservation_id: int, data: ReservationData, user: dict = Depends(get_current_user)):
    with pool.connection() as conn:
        reservation = conn.execute("SELECT * FROM reservations WHERE id = %s", (reservation_id,)).fetchone()

        if reservation is None:
            raise HTTPException(status_code=404, detail="Reserva no encontrada")
        if user["role"] != "admin" and reservation["user_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="Esta reserva no es tuya")
        if reservation["status"] != "pending":
            raise HTTPException(status_code=409, detail="Solo se pueden cambiar las reservas pendientes")

        price = calculate_price(conn, data)

        return conn.execute(
            """
            UPDATE reservations
            SET car_id = %s, pickup_branch_id = %s, return_branch_id = %s,
                pickup_at = %s, return_at = %s, total_price = %s
            WHERE id = %s
            RETURNING *
            """,
            (data.car_id, data.pickup_branch_id, data.return_branch_id,
             data.pickup_at, data.return_at, price, reservation_id),
        ).fetchone()


# cambiar el estado: el admin puede ponerle cualquiera
# el cliente solo puede cancelar las suyas y solo si todavia no ha recogido el coche
@router.patch("/{reservation_id}/status", summary="Cambiar el estado de una reserva")
def change_status(reservation_id: int, data: StatusData, user: dict = Depends(get_current_user)):
    """
    - El **admin** puede poner cualquier estado.
    - El **cliente** solo puede cancelar sus reservas, y solo si estan `pending` o `confirmed`.
    """
    with pool.connection() as conn:
        reservation = conn.execute("SELECT * FROM reservations WHERE id = %s", (reservation_id,)).fetchone()

        if reservation is None:
            raise HTTPException(status_code=404, detail="Reserva no encontrada")

        if user["role"] != "admin":
            if reservation["user_id"] != user["id"]:
                raise HTTPException(status_code=403, detail="Esta reserva no es tuya")
            if data.status != "cancelled":
                raise HTTPException(status_code=403, detail="Solo puedes cancelar tus reservas")
            if reservation["status"] not in ("pending", "confirmed"):
                raise HTTPException(status_code=409, detail="Esta reserva ya no se puede cancelar")

        return conn.execute(
            "UPDATE reservations SET status = %s WHERE id = %s RETURNING *",
            (data.status, reservation_id),
        ).fetchone()


@router.delete("/{reservation_id}", summary="Borrar una reserva (admin)")
def delete_reservation(reservation_id: int, admin: dict = Depends(require_admin)):
    with pool.connection() as conn:
        reservation = conn.execute(
            "DELETE FROM reservations WHERE id = %s RETURNING *", (reservation_id,)
        ).fetchone()

    if reservation is None:
        raise HTTPException(status_code=404, detail="Reserva no encontrada")
    return {"message": "Reserva borrada", "reservation": reservation}
