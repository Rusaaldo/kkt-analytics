import logging
from time import perf_counter

from fastapi import Request

logger = logging.getLogger("kkt_analytics")

async def request_timing_middleware(request: Request, call_next):
    """Измеряет время обработки HTTP-запроса."""
    start_time = perf_counter()

    response = await call_next(request)

    process_time = perf_counter() - start_time
    response.headers["X-Process-Time"] = f"{process_time:.6f}"

    logger.info(
        "%s %s — статус %s — %.6f сек.",
        request.method,
        request.url.path,
        response.status_code,
        process_time,
    )

    return response