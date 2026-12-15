from __future__ import annotations
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes.analytics_routes import router as analytics_router
from app.api.routes.assistant_routes import router as assistant_router
from app.api.routes.consommation_routes import router as consommation_router
from app.api.routes.ingredient_routes import router as ingredient_router
from app.api.routes.lot_routes import router as lot_router
from app.api.routes.optimisation_routes import router as optimisation_router
from app.api.routes.plat_routes import router as plat_router
from app.api.routes.prediction_routes import router as prediction_router
from app.api.routes.recette_routes import router as recette_router
from app.api.routes.service_routes import router as service_router
from app.api.routes.stock_routes import router as stock_router
from app.api.routes.vente_routes import router as vente_router
from app.core.configuration import settings
from app.database import init_db

init_db()

app = FastAPI(title=settings.app_name, version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ingredient_router, prefix="/api/ingredients", tags=["ingredients"])
app.include_router(stock_router, prefix="/api/stocks", tags=["stocks"])
app.include_router(plat_router, prefix="/api/plats", tags=["plats"])
app.include_router(service_router, prefix="/api/services", tags=["services"])
app.include_router(recette_router, prefix="/api/recettes", tags=["recettes"])
app.include_router(vente_router, prefix="/api/ventes", tags=["ventes"])
app.include_router(consommation_router, prefix="/api/consommations", tags=["consommations"])
app.include_router(lot_router, prefix="/api/lots", tags=["lots"])
app.include_router(prediction_router, prefix="/api/predictions", tags=["predictions"])
app.include_router(optimisation_router, prefix="/api/optimisations", tags=["optimisations"])
app.include_router(analytics_router, prefix="/api/analytics", tags=["analytics"])
app.include_router(assistant_router, prefix="/api/assistant", tags=["assistant"])

@app.get("/health")
def health_check():
    return {"status": "ok", "app": settings.app_name}
