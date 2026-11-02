"""
api/middleware.py

FastAPI middleware for request tracing, execution duration, and structured logging.
"""
import logging
import time
import uuid
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

logger = logging.getLogger("api.middleware")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        req_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        request.state.request_id = req_id
        start_time = time.perf_counter()

        try:
            response = await call_next(request)
            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)

            response.headers["X-Request-ID"] = req_id
            response.headers["X-Process-Time-Ms"] = str(duration_ms)

            # Structured logging without leaking sensitive query parameters or authorization headers
            logger.info(
                f"method={request.method} path={request.url.path} status={response.status_code} "
                f"duration_ms={duration_ms} request_id={req_id}"
            )
            return response
        except Exception as e:
            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
            logger.error(
                f"method={request.method} path={request.url.path} status=500 "
                f"duration_ms={duration_ms} request_id={req_id} error={type(e).__name__}: {str(e)}"
            )
            return JSONResponse(
                status_code=500,
                content={
                    "error": {
                        "code": "INTERNAL_SERVER_ERROR",
                        "message": "An unexpected error occurred while processing the request.",
                        "request_id": req_id,
                    }
                },
                headers={"X-Request-ID": req_id, "X-Process-Time-Ms": str(duration_ms)},
            )
