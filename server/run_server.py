import uvicorn
from app.main import app

if __name__ == "__main__":
    # 增加超时设置以适应复杂的笔记生成任务和大文件处理
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8003,
        timeout_keep_alive=120,  # 保持连接的超时时间
        timeout_graceful_shutdown=120,  # 优雅关闭的超时时间
        # 限制并发连接数以避免内存溢出
        limit_concurrency=10,
        # 限制最大消息大小（字节）
        limit_max_requests=1000
    )