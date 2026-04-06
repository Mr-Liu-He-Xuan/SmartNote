# -*- coding: utf-8 -*-
from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import HTTPException
from starlette.middleware.cors import CORSMiddleware
import logging

logger = logging.getLogger(__name__)

async def unified_error_handler(request: Request, exc: Exception):
    """统一错误处理中间件"""
    import traceback
    # 记录错误日志
    logger.error(f"Unhandled exception for {request.url}: {repr(exc)}", exc_info=True)

    # 尝试获取详细的错误信息
    try:
        error_msg = str(exc)
        # 使用ErrorClassifier处理Unicode
        from app.utils.error_handler import ErrorClassifier
        safe_error_msg = ErrorClassifier.enhance_error_message(error_msg, "服务器错误")
    except:
        safe_error_msg = "服务器内部错误，请稍后重试"

    # 返回统一的错误格式
    return JSONResponse(
        status_code=500,
        content={
            "code": 1,
            "message": safe_error_msg,
            "data": None
        },
        media_type="application/json; charset=utf-8"
    )

def http_exception_handler(request: Request, exc: HTTPException):
    """HTTP异常处理器"""
    # 对于400-499错误，返回用户友好的错误信息
    if 400 <= exc.status_code < 500:
        message = exc.detail if exc.detail else "请求参数错误"
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "code": 1,
                "message": message,
                "data": None
            }
        )
    else:
        # 500+ 错误返回通用错误信息
        logger.error(f"Server error for {request.url}: {str(exc)}")
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "code": 1,
                "message": "服务器内部错误，请稍后重试",
                "data": None
            }
        )