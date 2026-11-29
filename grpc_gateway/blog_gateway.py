
from pathlib import Path
import sys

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


SUPPORTED_LANGUAGES = ("fa", "en", "ar")


ERROR_MESSAGES = {
    "fa": {
        "invalid_language": "زبان انتخاب‌شده پشتیبانی نمی‌شود. از fa، en یا ar استفاده کنید.",
        "invalid_request": "اطلاعات درخواست نامعتبر است.",
        "not_found": "منبع مورد نظر پیدا نشد.",
        "unauthorized": "احراز هویت ناموفق بود.",
        "forbidden": "شما اجازه دسترسی به این منبع را ندارید.",
        "already_exists": "این اطلاعات قبلاً ثبت شده است.",
        "service_unavailable": "سرویس مورد نظر در دسترس نیست.",
        "gateway_error": "خطا در ارتباط با سرویس.",
        "internal_error": "خطای داخلی سرور."
    },

    "en": {
        "invalid_language": "Unsupported language. Use fa, en or ar.",
        "invalid_request": "Invalid request data.",
        "not_found": "Resource not found.",
        "unauthorized": "Authentication failed.",
        "forbidden": "You do not have permission to access this resource.",
        "already_exists": "This information already exists.",
        "service_unavailable": "The requested service is unavailable.",
        "gateway_error": "Error communicating with the service.",
        "internal_error": "Internal server error."
    },

    "ar": {
        "invalid_language": "اللغة المحددة غير مدعومة. استخدم fa أو en أو ar.",
        "invalid_request": "بيانات الطلب غير صالحة.",
        "not_found": "المورد غير موجود.",
        "unauthorized": "فشل التحقق من الهوية.",
        "forbidden": "ليس لديك إذن للوصول إلى هذا المورد.",
        "already_exists": "هذه المعلومات مسجلة بالفعل.",
        "service_unavailable": "الخدمة المطلوبة غير متاحة.",
        "gateway_error": "حدث خطأ أثناء الاتصال بالخدمة.",
        "internal_error": "خطأ داخلي في الخادم."
    }
}


def get_language(language=None):

    language = (language or "fa").strip().lower()

    if language not in SUPPORTED_LANGUAGES:
        raise HTTPException(
            status_code=400,
            detail=ERROR_MESSAGES["fa"]["invalid_language"]
        )

    return language


def get_request_language(request: Request):

    language = request.headers.get("Language", "fa")
    language = language.strip().lower()

    if language not in SUPPORTED_LANGUAGES:
        return "fa"

    return language


def get_message(language, error_code):

    messages = ERROR_MESSAGES.get(
        language,
        ERROR_MESSAGES["fa"]
    )

    return messages.get(
        error_code,
        messages["internal_error"]
    )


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
            detail=details or get_message(language, "unauthorized")
        )

    if code == grpc.StatusCode.PERMISSION_DENIED:
        raise HTTPException(
            status_code=403,
            detail=details or get_message(language, "forbidden")
        )

    if code == grpc.StatusCode.NOT_FOUND:
        raise HTTPException(
            status_code=404,
            detail=details or get_message(language, "not_found")
        )

    if code == grpc.StatusCode.INVALID_ARGUMENT:
        raise HTTPException(
            status_code=400,
            detail=details or get_message(language, "invalid_request")
        )

    if code == grpc.StatusCode.ALREADY_EXISTS:
        raise HTTPException(
            status_code=409,
            detail=details or get_message(language, "already_exists")
        )

    if code == grpc.StatusCode.UNAVAILABLE:
        raise HTTPException(
            status_code=503,
            detail=details or get_message(language, "service_unavailable")
        )

    raise HTTPException(
        status_code=502,
        detail={
            "grpc_code": code.name if code else "UNKNOWN",
            "message": details or get_message(
                language,
                "gateway_error"
            )
        }
    )


def convert_blog_response(response):

    result = MessageToDict(
        response,
        preserving_proto_field_name=True
    )

    result.setdefault("view_num", 0)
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
            "detail": get_message(
                language,
                "invalid_request"
            )
        }
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException
):

    language = get_request_language(request)

    if exc.status_code == 404 and exc.detail == "Not Found":
        detail = get_message(language, "not_found")

    elif exc.status_code == 401:
        detail = get_message(language, "unauthorized")

    elif exc.status_code == 403:
        detail = get_message(language, "forbidden")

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
