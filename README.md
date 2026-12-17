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
│   ├── github.py         # login con github (oauth)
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

3. Copiar `.env.example` como `.env` y poner una clave en `JWT_SECRET` (los datos de GitHub se explican más abajo). La clave se genera con:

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
| GET | `/api/auth/github` | cualquiera (abrir en el navegador) |
| GET | `/api/auth/github/callback` | lo llama GitHub |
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

## Login con GitHub (OAuth)

### Cómo funciona

1. El usuario abre `/api/auth/github` y la api le manda a GitHub.
2. En GitHub acepta darnos permiso para ver su email.
3. GitHub le devuelve a `/api/auth/github/callback` con un código.
4. La api cambia ese código por un token de GitHub y le pide a GitHub el email del usuario.
5. Si ese email es de un usuario nuestro, la api le da nuestro token JWT, igual que el login normal.

No guardamos nada de GitHub en la base de datos: unimos la cuenta de GitHub con la nuestra por el email. Por eso el usuario tiene que estar registrado antes con el mismo email que tiene en GitHub. Solo aceptamos el email principal y verificado de GitHub.

Para protegernos de ataques CSRF, antes de mandar al usuario a GitHub generamos un código aleatorio (`state`) y lo guardamos en una cookie. Cuando GitHub nos lo devuelve comprobamos que es el mismo.

### Cómo configurarlo

1. En GitHub: **Settings → Developer settings → OAuth Apps → New OAuth App**.
2. Rellenar:
   - Homepage URL: `http://127.0.0.1:8000`
   - Authorization callback URL: `http://127.0.0.1:8000/api/auth/github/callback`
3. Copiar el **Client ID**, generar un **Client secret** y ponerlos en el `.env` (`GITHUB_CLIENT_ID` y `GITHUB_CLIENT_SECRET`).
4. Reiniciar la api y abrir **http://127.0.0.1:8000/api/auth/github** en el navegador.

Ojo: hay que abrirlo con `127.0.0.1` y no con `localhost`, porque tiene que ser la misma dirección que la callback URL. Si no, la cookie del `state` no se encuentra y da error 400.

Si no se rellenan los datos de GitHub en el `.env`, la api funciona igual y solo esa ruta responde 503.

## Cosas que controla la api

- el precio de la reserva lo calcula la api: precio por día × días (cada 24h empezadas cuentan como un día)
- que el coche no esté en el taller y que esté en la sucursal de recogida
- que un cliente solo vea y toque sus cosas
- que el cliente solo pueda cancelar, y solo antes de recoger el coche

Y si postgres rechaza algo por una restricción (coche ya reservado esas fechas, email repetido, id que no existe...) la api lo convierte en un error con un mensaje claro. Eso está al final de `main.py`.

## Seguridad

Lo que hemos implementado:

| Medida | Para qué sirve | Dónde está |
|---|---|---|
| Contraseñas con **bcrypt** | si se roba la base de datos no se ven las contraseñas, solo el hash | `auth.py` |
| **JWT** con caducidad de 24h | saber quién hace cada petición sin guardar sesiones; si alguien cambia el token, la firma no cuadra y se rechaza | `auth.py` |
| **Roles** (customer / admin) | cada ruta comprueba quién puede usarla (`get_current_user`, `require_admin`) | `auth.py` y routers |
| Cada cliente solo ve **lo suyo** | un cliente no puede ver ni tocar reservas o perfiles de otros | `users.py`, `reservations.py` |
| **OAuth con GitHub** con `state` | login sin contraseña nueva y protegido contra CSRF | `routers/github.py` |
| **Límite de intentos** de login | después de 5 fallos seguidos el email se bloquea 5 minutos (error 429), contra ataques de fuerza bruta | `routers/auth.py` |
| Consultas con **`%s`** | los valores van separados del SQL, así no hay inyección SQL | todos los routers |
| Validación con **Pydantic** | si los datos no tienen el formato correcto se rechazan (422) antes de tocar la base de datos | `schemas.py` |
| Datos que pone el **servidor** | el usuario de una reserva sale del token y el precio lo calcula la api, no se fían del navegador | `reservations.py` |
| **CORS** limitado | solo las webs de `CORS_ORIGINS` pueden llamar a la api desde el navegador | `main.py` y `.env` |
| Mensajes de login iguales | "email o contraseña incorrectos" en los dos casos, así no se puede saber qué emails existen | `routers/auth.py` |
| El hash **nunca se devuelve** | en las respuestas de usuarios no sale el `password_hash` | `routers/users.py` |
| Secretos en el **`.env`** | contraseñas y claves fuera del código; el `.env` está en el `.gitignore` | `.env.example` |

Cosas que mejoraríamos con más tiempo: usar HTTPS, guardar los intentos de login en la base de datos (ahora están en memoria y se pierden al reiniciar) y poner tokens de refresco para no tener que hacer login cada 24h.
