"""Native project tasks. Run from the repository root."""

import os
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

root = Path(__file__).resolve().parent
api = root / "services/api"
web = root / "apps/web"
local = root / ".local"
data = local / "data"
pg = local / "pg/Library/bin"
python = root / (".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python")
npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
task = sys.argv[1] if len(sys.argv) > 1 else "start"
os.environ["NEXT_TELEMETRY_DISABLED"] = "1"


def run(*args, cwd=root, **kwargs):
    subprocess.run(args, cwd=cwd, check=True, **kwargs)


def health():
    for port in (8000, 3000):
        with urlopen(f"http://127.0.0.1:{port}/api/v1/health/ready", timeout=15) as r:
            print(port, r.read().decode())


if task == "install-db":
    import hashlib
    import tarfile

    if os.name != "nt":
        sys.exit("Use native PostgreSQL with pgvector on PATH (see docs/DEPLOYMENT.md)")
    if (pg / "pg_ctl.exe").exists():
        sys.exit(0)
    local.mkdir(exist_ok=True)
    archive = local / "mamba.tar.bz2"
    run(
        "curl.exe",
        "-fLsS",
        "--retry",
        "3",
        "https://conda.anaconda.org/conda-forge/win-64/micromamba-2.10.0-0.tar.bz2",
        "-o",
        archive,
    )
    if hashlib.sha256(archive.read_bytes()).hexdigest() != (
        "6283f25f8142606d86e81a43c7103b5d4f1d5c2027e3f9d7326eff23b33930d8"
    ):
        sys.exit("Unexpected micromamba checksum")
    with tarfile.open(archive) as bundle:
        bundle.extract("Library/bin/micromamba.exe", local, filter="data")
    os.environ["MAMBA_ROOT_PREFIX"] = str(local / "mamba")
    run(
        local / "Library/bin/micromamba.exe",
        "create",
        "--no-rc",
        "-y",
        "-p",
        local / "pg",
        "-c",
        "conda-forge",
        "postgresql=16.15",
        "pgvector=0.8.6",
    )
    sys.exit()

if task == "setup":
    if not (root / ".env").exists():
        with (root / ".env").open("x") as f:
            for key in ("POSTGRES_PASSWORD", "DEMO_PASSWORD"):
                print(key, "=", secrets.token_hex(24), sep="", file=f)
    if not python.exists():
        run(sys.executable, "-m", "venv", ".venv")
    run(python, "-m", "pip", "install", "pip==26.3.1")
    run(python, "-m", "pip", "install", "-r", "requirements.txt", cwd=api)
    run(npm, "ci", cwd=web)
    sys.exit()
if task == "health":
    health()
    sys.exit()
if task == "web":
    run(npm, "run", "dev", cwd=web)
    sys.exit()
if sys.prefix != str(root / ".venv"):
    sys.exit(subprocess.call([python, __file__, task, *sys.argv[2:]]))

if task == "test":
    os.environ["RAG_PROVIDER"] = "offline"
    from dotenv import load_dotenv

    load_dotenv(root / ".env")
    if os.getenv("DATABASE_URL"):
        if not os.getenv("TEST_DATABASE_URL") or os.getenv(
            "TEST_DATABASE_URL"
        ) == os.getenv("DATABASE_URL"):
            sys.exit("Provide a separate TEST_DATABASE_URL for integration tests")
        os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
    else:
        os.environ["PGDATABASE"] = "careflow_testing"
    run(python, __file__, "init")

sys.path.insert(0, str(api))
from app.db import engine, url
from sqlalchemy import text

if pg.exists():
    os.environ["PATH"] = str(pg) + os.pathsep + os.environ["PATH"]


def database():
    if os.getenv("DATABASE_URL") or url.host != "127.0.0.1":
        return
    local.mkdir(exist_ok=True)
    if not (data / "PG_VERSION").exists():
        if not (local / "admin").exists():
            with (local / "admin").open("x") as secret:
                (local / "admin").chmod(0o600)
                secret.write(secrets.token_hex(32))
        run(
            "initdb",
            "-D",
            data,
            "-U",
            "postgres",
            "-A",
            "scram-sha-256",
            "--pwfile",
            local / "admin",
            "-E",
            "UTF8",
            "--locale=C",
        )
    if subprocess.call(["pg_ctl", "-D", data, "status"]) != 0:
        run(
            "pg_ctl",
            "-D",
            data,
            "-l",
            local / "postgres.log",
            "-o",
            f"-h 127.0.0.1 -p {int(url.port)}",
            "-w",
            "start",
        )
    import psycopg
    from psycopg import sql

    config = {
        "user": "postgres",
        "host": url.host,
        "port": url.port,
        "password": (local / "admin").read_text().strip(),
        "autocommit": True,
    }
    with psycopg.connect(dbname="postgres", **config) as db:
        if not db.execute(
            "SELECT 1 FROM pg_roles WHERE rolname=%s", (url.username,)
        ).fetchone():
            db.execute(
                sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                    sql.Identifier(url.username), sql.Literal(url.password)
                )
            )
        if not db.execute(
            "SELECT 1 FROM pg_database WHERE datname=%s", (url.database,)
        ).fetchone():
            db.execute(
                sql.SQL("CREATE DATABASE {} OWNER {}").format(
                    sql.Identifier(url.database), sql.Identifier(url.username)
                )
            )
    with psycopg.connect(dbname=url.database, **config) as db:
        db.execute("CREATE EXTENSION IF NOT EXISTS vector")


if task == "stop-db":
    run("pg_ctl", "-D", data, "-w", "stop")
elif task in {"init", "start", "check", "migrate", "seed"}:
    if task in {"init", "start"}:
        database()
    with engine.connect() as db:
        print(
            "PostgreSQL",
            db.scalar(text("SHOW server_version")),
            "vector",
            db.execute(
                text("SELECT extversion FROM pg_extension WHERE extname='vector'")
            ).scalar_one(),
        )
    if task in {"init", "start", "migrate"}:
        run(python, "-m", "alembic", "upgrade", "head", cwd=api)
    if task in {"init", "start", "seed"}:
        run(python, "-m", "app.seed", cwd=api)
elif task == "test":
    run(python, "tests/schema_check.py", "-v")
    run(python, "-m", "ruff", "check", "services/api", "dev.py", "tests")
    import tempfile

    with tempfile.TemporaryDirectory() as temp:
        run(
            python,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--basetemp",
            Path(temp) / "tests",
            cwd=api,
        )
    for cmd in ("lint", "typecheck", "build"):
        run(npm, "run", cmd, cwd=web)
elif task == "evaluate":
    run(python, "-m", "app.evaluate", *sys.argv[2:], cwd=api)
elif task == "index":
    run(python, "-m", "app.indexing", cwd=api)
elif task == "worker":
    run(python, "-m", "app.worker", cwd=api)
elif task != "api":
    sys.exit(
        "Tasks: setup init check migrate seed api web start health test evaluate index worker stop-db"
    )

server = [
    python,
    "-m",
    "uvicorn",
    "app.main:app",
    "--host",
    "127.0.0.1",
    "--no-access-log",
]
if task == "api":
    run(*server, "--reload", cwd=api)
if task == "start":
    processes = []
    try:
        processes.append(subprocess.Popen(server, cwd=api))
        processes.append(subprocess.Popen([python, "-m", "app.worker"], cwd=api))
        processes.append(
            subprocess.Popen(
                [
                    shutil.which("node"),
                    "node_modules/next/dist/bin/next",
                    "dev",
                    "-H",
                    "127.0.0.1",
                ],
                cwd=web,
            )
        )
        while all(p.poll() is None for p in processes):
            time.sleep(1)
        sys.exit("A server exited")
    except KeyboardInterrupt:
        pass
    finally:
        for proc in processes:
            if proc.poll() is None:
                proc.terminate()
