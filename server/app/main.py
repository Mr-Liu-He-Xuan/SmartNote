# -*- coding: utf-8 -*-
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import HTTPException
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse
from app.routers import upload_new, generate_new, export, generate_batch_new
from app.services.task_manager import start_cleanup_task
from app.middleware import unified_error_handler, http_exception_handler
import asyncio

app = FastAPI(
    title="智能学习笔记生成系统 - 后端API",
    description="基于大模型的学习笔记工具后端服务",
    version="1.0.0",
    default_response_class=JSONResponse,
)

# 配置CORS（允许前端访问）
# 开发环境允许localhost:3000，生产环境应配置具体域名
ALLOWED_ORIGINS = [
    "http://localhost:3000",  # Vite开发服务器
    "http://127.0.0.1:3000",  # 本地IP访问
    # 生产环境添加实际域名，例如: "https://your-domain.com"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由（使用新版处理方式）
app.include_router(upload_new.router)
app.include_router(generate_new.router)
app.include_router(export.router)
app.include_router(generate_batch_new.router)

@app.on_event("startup")
async def startup_event():
    """启动时初始化后台任务"""
    # 启动任务清理后台任务
    asyncio.create_task(start_cleanup_task())

# 统一错误处理
app.add_exception_handler(Exception, unified_error_handler)
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)

@app.get("/")
async def root():
    return {"message": "智能学习笔记生成系统 - 后端API"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8002, reload=True)