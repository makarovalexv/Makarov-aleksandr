from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import uvicorn
import os

from db import init_pool, close_pool

# Импорты роутеров
from api.api_inventory import router as inventory_router
from api.api_clients import router as clients_router
from api.api_contracts import router as contracts_router
from api.api_reports import router as reports_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # При старте — инициализация пула соединений
    init_pool()
    yield
    # При остановке — закрытие пула
    close_pool()


# Создаём приложение
app = FastAPI(
    title="Прокат спортивного инвентаря",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — разрешаем запросы от веб-клиента
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Подключаем роутеры (строго ПОСЛЕ создания app)
app.include_router(inventory_router)
app.include_router(clients_router)
app.include_router(contracts_router)
app.include_router(reports_router)


@app.get("/api/health")
def health_check():
    return {"status": "ok"}


# Раздача статики для веб-приложения
frontend_path = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.exists(frontend_path):
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)