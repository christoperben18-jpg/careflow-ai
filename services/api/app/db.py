import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parent.parent.parent.parent
load_dotenv(ROOT / ".env")
url = (
    make_url(os.environ["DATABASE_URL"]).set(drivername="postgresql+psycopg")
    if os.getenv("DATABASE_URL")
    else URL.create(
        "postgresql+psycopg",
        username=os.getenv("PGUSER", "careflow"),
        host=os.getenv("PGHOST", "127.0.0.1"),
        port=int(os.getenv("PGPORT", "55432")),
        database=os.getenv("PGDATABASE", "careflow"),
        password=os.environ["POSTGRES_PASSWORD"],
    )
)
if (
    url.host not in {"localhost", "127.0.0.1", "::1", "db"}
    and url.query.get("sslmode") != "verify-full"
):
    raise ValueError("Remote DATABASE_URL requires sslmode=verify-full")
engine = create_engine(
    url, pool_pre_ping=True, hide_parameters=True, connect_args={"connect_timeout": 5}
)
