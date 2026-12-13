import os
from functools import lru_cache

from sqlalchemy import URL, Engine, create_engine


@lru_cache
def engine() -> Engine:
    url = URL.create(
        "postgresql+psycopg",
        username=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        host=os.environ.get("DB_HOST", "db"),
        port=int(os.environ.get("DB_PORT", "5432")),
        database=os.environ.get("DB_NAME", "enterprisehub"),
    )
    return create_engine(url, pool_pre_ping=True, pool_timeout=3,
                         connect_args={"connect_timeout": 3, "options": "-c statement_timeout=3000"})
