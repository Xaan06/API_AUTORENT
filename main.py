# api de autorent
# para arrancarla: python -m uvicorn main:app --reload
# y para probarla: http://127.0.0.1:8000/docs
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from psycopg import errors

from routers import auth, branches, cars, categories, models, reservations, users

app = FastAPI(title="AutoRent API", description="API de la web de alquiler de coches")

# cors: deja que la web (que va en otro puerto) pueda llamar a la api
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# las rutas de cada parte estan en la carpeta routers
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(branches.router)
app.include_router(categories.router)
app.include_router(models.router)
app.include_router(cars.router)
app.include_router(reservations.router)


@app.get("/")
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
