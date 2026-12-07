from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from database import Base, engine
from urls import router

Base.metadata.create_all(bind=engine)

app = FastAPI()

app.add_middleware(SessionMiddleware, secret_key="your-secret-key-change-this")

app.mount("/static", StaticFiles(directory="static"), name="static")

app.include_router(router)