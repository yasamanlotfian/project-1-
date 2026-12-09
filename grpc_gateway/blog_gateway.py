
from pathlib import Path
import sys
import json

PROJECT_ROOT = Path(r"C:\Users\lotus\project")
GRPC_BLOG_DIR = PROJECT_ROOT / "grpc" / "blog"

if str(GRPC_BLOG_DIR) not in sys.path:
    sys.path.insert(0, str(GRPC_BLOG_DIR))

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import grpc
from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.openapi.utils import get_openapi
from pydantic import BaseModel, Field
from google.protobuf.json_format import MessageToDict
from grpc import RpcError
from scalar_fastapi import get_scalar_api_reference

import blog_pb2
import blog_pb2_grpc


app = FastAPI(
    title="Blog gRPC Gateway API",
    description="HTTP Gateway for Blog gRPC Service",
    version="1.0.0",
    docs_url=None,
    redoc_url=None,
    openapi_url="/openapi.json"
)


def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )

    app.openapi_schema = schema
    return app.openapi_schema


app.openapi = custom_openapi


channel = grpc.insecure_channel("localhost:5053")
stub = blog_pb2_grpc.BlogServiceStub(channel)


DEFAULT_LANGUAGE = "fa"
TRANSLATIONS_DIR = PROJECT_ROOT / "translations"


def normalize_language(language):
    language = (language or DEFAULT_LANGUAGE).strip().lower()
    return language.replace("_", "-").split("-")[0]


def get_supported_languages():
    if not TRANSLATIONS_DIR.is_dir():
        return set()

    return {
        folder.name.lower()
        for folder in TRANSLATIONS_DIR.iterdir()
        if folder.is_dir()
        and (folder / "errors.json").is_file()
    }


def translate_error(key, language=DEFAULT_LANGUAGE):
    language = normalize_language(language)
    supported_languages = get_supported_languages()

    if language not in supported_languages:
        language = DEFAULT_LANGUAGE

    languages_to_check = [language]

    if language != DEFAULT_LANGUAGE:
        languages_to_check.append(DEFAULT_LANGUAGE)

    for lang in languages_to_check:
        file_path = TRANSLATIONS_DIR / lang / "errors.json"

        if not file_path.is_file():
            continue

        try:
            with file_path.open("r", encoding="utf-8") as file:
                messages = json.load(file)
        except (OSError, json.JSONDecodeError):
            continue

        if not isinstance(messages, dict):
            continue

        message = messages.get(key)

        if isinstance(message, str) and message:
            return message

    return key


def get_language(language=None):
    language = normalize_language(language)
    supported_languages = get_supported_languages()

    if language not in supported_languages:
        raise HTTPException(
            status_code=400,
            detail=translate_error("invalid_language", DEFAULT_LANGUAGE)
        )

    return language


def get_request_language(request: Request):
    language = normalize_language(
        request.headers.get("Language", DEFAULT_LANGUAGE)
    )

    if language not in get_supported_languages():
        return DEFAULT_LANGUAGE

    return language


class CreateBlogRequest(BaseModel):
    title: str
    slug: str
    description: str = ""
    content: str = ""
    user_id: int
    file_id: int | None = None
    category_id: int
    tag_ids: list[int] = Field(default_factory=list)


class UpdateBlogRequest(BaseModel):
    title: str
    slug: str
    description: str = ""
    content: str = ""
    file_id: int | None = None


def get_grpc_metadata(language: str | None):
    language = get_language(language)

    return (
        ("language", language),
    )


def handle_grpc_error(exc: RpcError, language="fa"):
    code = exc.code()
    details = exc.details()

    if code == grpc.StatusCode.UNAUTHENTICATED:
        raise HTTPException(
            status_code=401,
            detail=details or translate_error("unauthorized", language)
        )

    if code == grpc.StatusCode.PERMISSION_DENIED:
        raise HTTPException(
            status_code=403,
            detail=details or translate_error("forbidden", language)
        )

    if code == grpc.StatusCode.NOT_FOUND:
        raise HTTPException(
            status_code=404,
            detail=details or translate_error("not_found", language)
        )

    if code == grpc.StatusCode.INVALID_ARGUMENT:
        raise HTTPException(
            status_code=400,
            detail=details or translate_error("invalid_request", language)
        )

    if code == grpc.StatusCode.ALREADY_EXISTS:
        raise HTTPException(
            status_code=409,
            detail=details or translate_error("already_exists", language)
        )

    if code == grpc.StatusCode.UNAVAILABLE:
        raise HTTPException(
            status_code=503,
            detail=details or translate_error("service_unavailable", language)
        )

    raise HTTPException(
        status_code=502,
        detail={
            "grpc_code": code.name if code else "UNKNOWN",
            "message": details or translate_error("gateway_error", language)
        }
    )


def convert_blog_response(response):
    result = MessageToDict(
        response,
        preserving_proto_field_name=True
    )

    result.setdefault("view_num", 0)
    result.setdefault("daily_views", 0)
    result.setdefault("yesterday_views", 0)
    result.setdefault("weekly_views", 0)
    result.setdefault("last_week_views", 0)
    result.setdefault("yearly_views", 0)
    result.setdefault("last_year_views", 0)
    result.setdefault("path_photo", "")
    result.setdefault("category", None)
    result.setdefault("tags", [])

    return result


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError
):
    language = get_request_language(request)

    return JSONResponse(
        status_code=422,
        content={
            "detail": translate_error("invalid_request", language)
        }
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException
):
    language = get_request_language(request)

    if exc.status_code == 404 and exc.detail == "Not Found":
        detail = translate_error("not_found", language)

    elif exc.status_code == 401:
        detail = translate_error("unauthorized", language)

    elif exc.status_code == 403:
        detail = translate_error("forbidden", language)

    else:
        detail = exc.detail

    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": detail},
        headers=exc.headers
    )


@app.get("/scalar", include_in_schema=False)
def scalar_docs():
    return get_scalar_api_reference(
        openapi_url=app.openapi_url,
        title=app.title
    )


@app.get("/blogs/")
def get_blogs(
    language: str | None = Header(default=None, alias="Language")
):
    language = get_language(language)
    metadata = get_grpc_metadata(language)

    try:
        response = stub.GetBlogs(
            blog_pb2.Empty(),
            metadata=metadata,
            timeout=10
        )

        return {
            "blogs": [
                convert_blog_response(blog)
                for blog in response.blogs
            ]
        }

    except RpcError as exc:
        handle_grpc_error(exc, language)


@app.get("/blogs/{blog_id}")
def get_blog(
    blog_id: int,
    language: str | None = Header(default=None, alias="Language")
):
    language = get_language(language)
    metadata = get_grpc_metadata(language)

    try:
        response = stub.GetBlog(
            blog_pb2.BlogRequest(blog_id=blog_id),
            metadata=metadata,
            timeout=10
        )

        return convert_blog_response(response)

    except RpcError as exc:
        handle_grpc_error(exc, language)


@app.post("/blogs/", status_code=201)
def create_blog(
    data: CreateBlogRequest,
    language: str | None = Header(default=None, alias="Language")
):
    language = get_language(language)
    metadata = get_grpc_metadata(language)

    try:
        grpc_request = blog_pb2.CreateBlogRequest(
            title=data.title,
            slug=data.slug,
            description=data.description,
            content=data.content,
            user_id=data.user_id,
            file_id=data.file_id or 0,
            category_id=data.category_id,
            tag_ids=data.tag_ids
        )

        response = stub.CreateBlog(
            grpc_request,
            metadata=metadata,
            timeout=10
        )

        return convert_blog_response(response)

    except RpcError as exc:
        handle_grpc_error(exc, language)


@app.patch("/blogs/{blog_id}")
def update_blog(
    blog_id: int,
    data: UpdateBlogRequest,
    language: str | None = Header(default=None, alias="Language")
):
    language = get_language(language)
    metadata = get_grpc_metadata(language)

    try:
        grpc_request = blog_pb2.UpdateBlogRequest(
            blog_id=blog_id,
            title=data.title,
            slug=data.slug,
            description=data.description,
            content=data.content,
            file_id=data.file_id or 0
        )

        response = stub.UpdateBlog(
            grpc_request,
            metadata=metadata,
            timeout=10
        )

        return convert_blog_response(response)

    except RpcError as exc:
        handle_grpc_error(exc, language)


@app.delete("/blogs/{blog_id}")
def delete_blog(
    blog_id: int,
    language: str | None = Header(default=None, alias="Language")
):
    language = get_language(language)
    metadata = get_grpc_metadata(language)

    try:
        response = stub.DeleteBlog(
            blog_pb2.DeleteBlogRequest(blog_id=blog_id),
            metadata=metadata,
            timeout=10
        )

        return convert_blog_response(response)

    except RpcError as exc:
        handle_grpc_error(exc, language)
