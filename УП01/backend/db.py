import psycopg
from psycopg import rows
from psycopg_pool import ConnectionPool
from contextlib import contextmanager

# Правильные параметры подключения (из pgAdmin)
DB_DSN = (
    "host=10.115.0.125 "
    "port=5433 "
    "dbname=UP01_user14 "
    "user=user_isp231_14 "
    "password=4feeeb64dbac"
)

connection_pool = None


def init_pool():
    """Инициализация пула соединений."""
    global connection_pool
    connection_pool = ConnectionPool(DB_DSN, min_size=1, max_size=10)


def close_pool():
    """Закрытие пула соединений."""
    global connection_pool
    if connection_pool:
        connection_pool.close()


@contextmanager
def get_cursor(commit: bool = False):
    """Контекстный менеджер для получения курсора со словарями."""
    if connection_pool is None:
        raise RuntimeError("Пул соединений не инициализирован")

    with connection_pool.connection() as conn:
        with conn.cursor(row_factory=rows.dict_row) as cur:
            try:
                yield cur
                if commit:
                    conn.commit()
            except Exception:
                conn.rollback()
                raise