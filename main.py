# api de autorent
# para arrancarla: python -m uvicorn main:app --reload
# y para probarla: http://127.0.0.1:8000/docs
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from psycopg import errors

from routers import auth, branches, cars, categories, github, models, reservations, users

# este texto sale arriba del todo en /docs
DESCRIPTION = """
API de la web de alquiler de coches **AutoRent**, conectada a nuestra base de datos de PostgreSQL.

## Como probarla
1. Registrate en **POST /api/auth/register** o haz login en **POST /api/auth/login**.
2. Copia el `token` de la respuesta.
3. Dale al boton **Authorize** (arriba a la derecha) y pega el token.
4. Ya puedes probar las rutas que necesitan estar logueado.

## Permisos
- Sin login: ver el catalogo, las sucursales y los coches libres.
- **Cliente**: sus reservas y su perfil.
- **Admin**: todo (crear, editar y borrar sucursales, modelos, coches, usuarios y reservas).

## Login con GitHub
Abre `/api/auth/github` directamente en el navegador (desde aqui no funciona porque es una redireccion).
"""

# las secciones de /docs, en este orden
TAGS = [
    {"name": "Login", "description": "Registro, login con email y contraseña y usuario actual"},
    {"name": "Login con GitHub", "description": "Login con OAuth de GitHub"},
    {"name": "Usuarios", "description": "CRUD de usuarios"},
    {"name": "Sucursales", "description": "CRUD de sucursales"},
    {"name": "Categorias", "description": "Categorias de coche"},
    {"name": "Modelos", "description": "CRUD de modelos (el catalogo)"},
    {"name": "Coches", "description": "CRUD de coches y coches libres entre dos fechas"},
    {"name": "Reservas", "description": "CRUD de reservas y cambios de estado"},
]

app = FastAPI(title="AutoRent API", description=DESCRIPTION, version="1.0.0", openapi_tags=TAGS)

# cors: solo dejamos llamar a la api desde las webs que ponemos en el .env
# (si pusieramos "*" cualquier pagina podria usar nuestra api desde el navegador)
origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5500").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in origins],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

# las rutas de cada parte estan en la carpeta routers
app.include_router(auth.router)
app.include_router(github.router)
app.include_router(users.router)
app.include_router(branches.router)
app.include_router(categories.router)
app.include_router(models.router)
app.include_router(cars.router)
app.include_router(reservations.router)


@app.get("/", include_in_schema=False)
def home():
    return {"message": "API de AutoRent funcionando"}


# ---------- errores de la base de datos ----------
# cuando postgres rechaza algo por una restriccion, lo pasamos a un error http con un mensaje claro
# asi no hay que poner try/except en cada ruta

@app.exception_handler(errors.ExclusionViolation)
def overlap_error(request: Request, exc):
    # el EXCLUDE de reservations: el coche ya esta reservado en esas fechas
    return JSONResponse(status_code=409, content={"detail": "El coche ya esta reservado en esas fechas"})


@app.exception_handler(errors.UniqueViolation)
def unique_error(request: Request, exc):
    # UNIQUE: email, dni, matricula... repetidos
    return JSONResponse(status_code=409, content={"detail": "Ya existe un registro con esos datos"})


@app.exception_handler(errors.ForeignKeyViolation)
def foreign_key_error(request: Request, exc):
    # FOREIGN KEY: un id que no existe, o borrar algo que otras tablas estan usando
    return JSONResponse(status_code=409, content={"detail": "El id no existe o el registro esta en uso en otra tabla"})


@app.exception_handler(errors.CheckViolation)
def check_error(request: Request, exc):
    # CHECK: precios negativos, horarios al reves...
    return JSONResponse(status_code=400, content={"detail": "Los datos no cumplen las reglas de la base de datos"})


@app.exception_handler(errors.InvalidTextRepresentation)
def value_error(request: Request, exc):
    # valor que no existe en un ENUM, por ejemplo fuel=gasolina en vez de gasoline
    return JSONResponse(status_code=400, content={"detail": "Algun valor no es valido"})
