import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .database import ensure_database


def create_app() -> FastAPI:
    load_dotenv()

    project_root = Path(__file__).resolve().parent.parent

    app = FastAPI(title="College Enquiry System")
    app.add_middleware(SessionMiddleware, secret_key=os.getenv("SECRET_KEY", "dev-secret-key"))
    app.mount("/static", StaticFiles(directory=str(project_root / "static")), name="static")

    app.state.project_root = project_root
    app.state.config = {
        "SECRET_KEY": os.getenv("SECRET_KEY", "dev-secret-key"),
        "MYSQL_HOST": os.getenv("MYSQL_HOST", "localhost"),
        "MYSQL_PORT": int(os.getenv("MYSQL_PORT", "3306")),
        "MYSQL_USER": os.getenv("MYSQL_USER", "root"),
        "MYSQL_PASSWORD": os.getenv("MYSQL_PASSWORD", ""),
        "MYSQL_DATABASE": os.getenv("MYSQL_DATABASE", "college_enquiry"),
    }

    ensure_database(app.state.config)

    from .routes import router

    app.include_router(router)
    return app
