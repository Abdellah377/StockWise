from __future__ import annotations
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes.auth_routes import router as auth_router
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
from app.core.security import require_admin, validate_security_configuration
from app.database import init_db

validate_security_configuration()
init_db()

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_cors_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Accept", "Authorization", "Content-Type"],
)

protected = [Depends(require_admin)]
app.include_router(auth_router, prefix="/api/auth", tags=["authentication"])
app.include_router(ingredient_router, prefix="/api/ingredients", tags=["ingredients"], dependencies=protected)
app.include_router(stock_router, prefix="/api/stocks", tags=["stocks"], dependencies=protected)
app.include_router(plat_router, prefix="/api/plats", tags=["plats"], dependencies=protected)
app.include_router(service_router, prefix="/api/services", tags=["services"], dependencies=protected)
app.include_router(recette_router, prefix="/api/recettes", tags=["recettes"], dependencies=protected)
app.include_router(vente_router, prefix="/api/ventes", tags=["ventes"], dependencies=protected)
app.include_router(consommation_router, prefix="/api/consommations", tags=["consommations"], dependencies=protected)
app.include_router(lot_router, prefix="/api/lots", tags=["lots"], dependencies=protected)
app.include_router(prediction_router, prefix="/api/predictions", tags=["predictions"], dependencies=protected)
app.include_router(optimisation_router, prefix="/api/optimisations", tags=["optimisations"], dependencies=protected)
app.include_router(analytics_router, prefix="/api/analytics", tags=["analytics"], dependencies=protected)
app.include_router(assistant_router, prefix="/api/assistant", tags=["assistant"], dependencies=protected)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response

@app.get("/health")
def health_check():
    return {"status": "ok"}
