from fastapi import APIRouter, Depends

from app.api.dependencies.auth import get_current_admin_session
from app.api.routes.v1.auth import router as auth_router
from app.api.routes.v1.catalogo import router as catalogo_router
from app.api.routes.v1.categorias import router as categorias_router
from app.api.routes.v1.desenhos import router as desenhos_router
from app.api.routes.v1.importacoes import router as importacoes_router
from app.api.routes.v1.matrizes import router as matrizes_router
from app.api.routes.v1.vitrines import (
    admin_router as vitrines_creation_router,
)
from app.api.routes.v1.vitrines import (
    public_router as vitrines_public_router,
)
from app.api.routes.v1.vitrines_admin import router as vitrines_admin_router

api_router = APIRouter(prefix="/api/v1")
admin_router = APIRouter(
    dependencies=[Depends(get_current_admin_session)],
)

api_router.include_router(auth_router)
api_router.include_router(vitrines_public_router)

admin_router.include_router(catalogo_router)
admin_router.include_router(categorias_router)
admin_router.include_router(desenhos_router)
admin_router.include_router(importacoes_router)
admin_router.include_router(matrizes_router)
admin_router.include_router(vitrines_creation_router)
admin_router.include_router(vitrines_admin_router)
api_router.include_router(admin_router)
