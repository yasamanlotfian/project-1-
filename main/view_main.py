
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from scalar_fastapi import get_scalar_api_reference

from routes.view import router


app = FastAPI(
    title="view API",
    version="1.0.0",
    docs_url=None,
    redoc_url=None
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(router)


@app.get("/scalar", include_in_schema=False)
def scalar():
    return get_scalar_api_reference(
        openapi_url="/openapi.json",
        title="view API"
    )


@app.get("/", include_in_schema=False)
def root():
    return {
        "message": "view API",
        "scalar": "/scalar"
    }
