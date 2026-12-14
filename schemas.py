# modelos de pydantic: como tienen que llegar los datos en el body de los POST y PUT
# si falta un campo o el tipo esta mal, fastapi responde 422 solo
from datetime import date, datetime, time
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


# ---------- usuarios ----------

class RegisterData(BaseModel):
    email: str
    password: str = Field(min_length=8)
    first_name: str
    last_name: str
    document_type: Literal["dni", "nie", "passport"]
    document_number: str
    driving_license_number: str
    driving_license_expiry: date
    birth_date: date
    phone: str
    address: str


class LoginData(BaseModel):
    email: str
    password: str


class UserCreate(RegisterData):
    # el admin puede crear usuarios y elegir el rol
    role: Literal["customer", "admin"] = "customer"


class UserUpdate(BaseModel):
    # el usuario solo puede cambiar estos datos de su perfil
    first_name: str
    last_name: str
    phone: str
    address: str


# ---------- sucursales ----------

class BranchData(BaseModel):
    name: str
    address: str
    city: str
    postal_code: str
    phone: str
    opening_time: time
    closing_time: time
    latitude: Decimal | None = None
    longitude: Decimal | None = None


# ---------- modelos de coche ----------

class ModelData(BaseModel):
    car_category_id: int
    brand: str
    name: str
    fuel: Literal["gasoline", "diesel", "electric"]
    transmission: Literal["manual", "automatic"]
    seats: int = Field(gt=0)
    trunk_capacity_liters: int = Field(gt=0)
    daily_price: Decimal = Field(ge=0)
    deposit_amount: Decimal = Field(ge=0)
    image_url: str | None = None


# ---------- coches ----------

class CarData(BaseModel):
    car_model_id: int
    branch_id: int
    license_plate: str
    color: str
    year: int
    mileage_km: int = 0
    is_available: bool = True


# ---------- reservas ----------

class ReservationData(BaseModel):
    # el usuario y el precio no se mandan: el usuario sale del token y el precio lo calcula la api
    car_id: int
    pickup_branch_id: int
    return_branch_id: int
    pickup_at: datetime
    return_at: datetime


class StatusData(BaseModel):
    status: Literal["pending", "confirmed", "in_progress", "completed", "cancelled"]
