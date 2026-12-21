
from pathlib import Path
import sys

PROJECT_ROOT = Path(r"C:\Users\lotus\project")

GRPC_VIEW_DIR = PROJECT_ROOT / "grpc" / "view"

sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(GRPC_VIEW_DIR))

import grpc
import view_pb2
import view_pb2_grpc

from fastapi import FastAPI, HTTPException
from grpc import RpcError
from google.protobuf.json_format import MessageToDict
from scalar_fastapi import get_scalar_api_reference


app = FastAPI(
    title="View Gateway API",
    description="HTTP Gateway for View gRPC Service",
    version="1.0.0",
    docs_url=None,
    redoc_url=None
)

channel = grpc.insecure_channel("localhost:5059")
stub = view_pb2_grpc.ViewServiceStub(channel)


def convert_view_response(response):
    return MessageToDict(
        response,
        preserving_proto_field_name=True
    )


def handle_grpc_error(exc):

    code = exc.code()

    if code == grpc.StatusCode.INVALID_ARGUMENT:
        raise HTTPException(
            status_code=400,
            detail=exc.details()
        )

    if code == grpc.StatusCode.NOT_FOUND:
        raise HTTPException(
            status_code=404,
            detail=exc.details()
        )

    if code == grpc.StatusCode.UNAVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="View gRPC Server is unavailable"
        )

    raise HTTPException(
        status_code=502,
        detail=exc.details()
    )


def get_view_statistics(
    method,
    blog_id,
    start_date,
    end_date,
    language,
    weekday
):

    try:

        request = view_pb2.ViewRequest(
            blog_id=blog_id,
            start_date=start_date or "",
            end_date=end_date or "",
            language=(language or "").strip().lower(),
            weekday=weekday or ""
        )

        response = method(
            request,
            timeout=10
        )

        return convert_view_response(response)

    except RpcError as exc:
        handle_grpc_error(exc)


def get_blogs_statistics(
    start_date,
    end_date,
    language,
    weekday
):

    try:

        request = view_pb2.BlogsStatisticsRequest(
            start_date=start_date or "",
            end_date=end_date or "",
            language=(language or "").strip().lower(),
            weekday=weekday or ""
        )

        response = stub.GetBlogsStatistics(
            request,
            timeout=10
        )

        return convert_view_response(response)

    except RpcError as exc:
        handle_grpc_error(exc)


@app.get("/view/daily")
def get_daily_views(
    blog_id: int = 0,
    start_date: str | None = None,
    end_date: str | None = None,
    language: str | None = None,
    weekday: str | None = None
):

    return get_view_statistics(
        stub.GetDailyViews,
        blog_id,
        start_date,
        end_date,
        language,
        weekday
    )


@app.get("/view/weekly")
def get_weekly_views(
    blog_id: int = 0,
    start_date: str | None = None,
    end_date: str | None = None,
    language: str | None = None,
    weekday: str | None = None
):

    return get_view_statistics(
        stub.GetWeeklyViews,
        blog_id,
        start_date,
        end_date,
        language,
        weekday
    )


@app.get("/view/yearly")
def get_yearly_views(
    blog_id: int = 0,
    start_date: str | None = None,
    end_date: str | None = None,
    language: str | None = None,
    weekday: str | None = None
):

    return get_view_statistics(
        stub.GetYearlyViews,
        blog_id,
        start_date,
        end_date,
        language,
        weekday
    )


@app.get("/view/list")
def get_blogs_statistics_route(
    start_date: str | None = None,
    end_date: str | None = None,
    language: str = "fa",
    weekday: str | None = None
):

    return get_blogs_statistics(
        start_date,
        end_date,
        language,
        weekday
    )


@app.get("/scalar", include_in_schema=False)
def scalar_docs():

    return get_scalar_api_reference(
        openapi_url=app.openapi_url,
        title=app.title
    )


if __name__ == "__main__":

    import uvicorn

    uvicorn.run(
        app,
        host="127.0.0.1",
        port=7010
    )
