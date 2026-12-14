# conexion con postgres
# los datos salen del archivo .env para no poner la contraseña en el codigo
import os
from dotenv import load_dotenv
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

load_dotenv()

# el pool guarda varias conexiones abiertas y las va reutilizando
pool = ConnectionPool(
    kwargs={
        "host": os.getenv("DB_HOST", "localhost"),
        "port": os.getenv("DB_PORT", "5432"),
        "dbname": os.getenv("DB_NAME"),
        "user": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD"),
        "row_factory": dict_row,  # cada fila llega como diccionario y fastapi la pasa a json
    },
    open=True,
)
