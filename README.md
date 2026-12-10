# AutoRent API

API de la web de alquiler de coches, hecha con **FastAPI** y conectada a nuestra base de datos de **PostgreSQL** (la de `DB_Autorent`).

## Qué hay en la carpeta

```
autorent-api-simple/
├── main.py           # crea la api, mete los routers, el cors y los errores de la bdd
├── database.py       # conexion con postgres
├── auth.py           # contraseñas con bcrypt, tokens jwt y permisos
├── schemas.py        # como tienen que llegar los datos (pydantic)
├── routers/          # las rutas, un archivo por cada parte
│   ├── auth.py           # registro, login y /me
│   ├── users.py
│   ├── branches.py
│   ├── categories.py
│   ├── models.py
│   ├── cars.py
│   └── reservations.py
├── requirements.txt
└── .env.example
```

## Cómo arrancarla

1. Tener la base de datos en marcha (`docker compose up -d` en la carpeta `DB_Autorent`).

2. Crear el entorno virtual e instalar las librerías:

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

3. Copiar `.env.example` como `.env` y poner una clave en `JWT_SECRET`. Se genera con:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

4. Arrancar la api:

```powershell
python -m uvicorn main:app --reload
```

5. Abrir **http://127.0.0.1:8000/docs** para ver y probar todas las rutas.

Usamos `python -m` delante de pip y uvicorn porque si no Windows a veces bloquea los `.exe` del entorno virtual.

## Rutas

| Método | Ruta | Quién |
|---|---|---|
| POST | `/api/auth/register` | cualquiera |
| POST | `/api/auth/login` | cualquiera |
| GET | `/api/auth/me` | logueado |
| GET | `/api/users` | admin |
| GET / PUT | `/api/users/{id}` | el propio usuario o admin |
| POST | `/api/users` | admin |
| DELETE | `/api/users/{id}` | admin |
| GET | `/api/branches` y `/api/branches/{id}` | cualquiera |
| POST / PUT / DELETE | `/api/branches` | admin |
| GET | `/api/categories` | cualquiera |
| GET | `/api/models?category=&fuel=&transmission=` | cualquiera |
| GET | `/api/models/{id}` | cualquiera |
| POST / PUT / DELETE | `/api/models` | admin |
| GET | `/api/cars?branch_id=` y `/api/cars/{id}` | cualquiera |
| GET | `/api/cars/free?branch_id=&pickup_at=&return_at=` | cualquiera |
| POST / PUT / DELETE | `/api/cars` | admin |
| GET | `/api/reservations` | logueado (el cliente ve las suyas, el admin todas) |
| GET | `/api/reservations/{id}` | el dueño o admin |
| POST | `/api/reservations` | logueado |
| PUT | `/api/reservations/{id}` | el dueño o admin, solo si está pendiente |
| PATCH | `/api/reservations/{id}/status` | admin cualquier estado, el cliente solo cancelar |
| DELETE | `/api/reservations/{id}` | admin |

## Cómo funciona el login

1. Te registras o haces login y la api te devuelve un **token**.
2. En `/docs` le das al botón **Authorize** y pegas el token.
3. Las rutas que necesitan estar logueado miran el token para saber quién eres y qué rol tienes.

Los usuarios de los datos de prueba no pueden hacer login porque su contraseña es un hash inventado. Para probar, registra un usuario nuevo en `/api/auth/register`.

Para tener un **admin**, registra un usuario y cámbiale el rol en la base de datos:

```bash
docker exec -it rentacar_postgres psql -U admin -d autorent -c "UPDATE users SET role = 'admin' WHERE email = 'tu@email.com';"
```

## Cosas que controla la api

- el precio de la reserva lo calcula la api: precio por día × días (cada 24h empezadas cuentan como un día)
- que el coche no esté en el taller y que esté en la sucursal de recogida
- que un cliente solo vea y toque sus cosas
- que el cliente solo pueda cancelar, y solo antes de recoger el coche

Y si postgres rechaza algo por una restricción (coche ya reservado esas fechas, email repetido, id que no existe...) la api lo convierte en un error con un mensaje claro. Eso está al final de `main.py`.

## Seguridad

- las contraseñas se guardan con bcrypt, nunca tal cual
- todas las consultas usan `%s` para los valores, así no hay inyección SQL
- el `.env` no se sube a git (está en el `.gitignore`)
