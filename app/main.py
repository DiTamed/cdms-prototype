from fastapi import FastAPI
from app.config import settings
from app.database import Base, engine
from app import models
from app.api import router
from app.scheduler import start_scheduler

app = FastAPI(title=settings.app_name, version="1.0.0")
app.include_router(router, prefix="/api/v1")

@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    app.state.scheduler = start_scheduler()

@app.on_event("shutdown")
def shutdown():
    scheduler = getattr(app.state, "scheduler", None)
    if scheduler:
        scheduler.shutdown(wait=False)
