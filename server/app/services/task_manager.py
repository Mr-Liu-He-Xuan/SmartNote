import asyncio
import time
from typing import Dict, Any, Optional
from threading import Lock

class TaskManager:
    """轻量级任务管理器，用于跟踪异步解析任务的进度和状态"""

    def __init__(self):
        self._tasks: Dict[str, Dict[str, Any]] = {}
        self._lock = Lock()
        self._cleanup_interval = 60  # 每60秒清理一次过期任务
        self._task_ttl = 600  # 任务结果保留10分钟（600秒）

    def create_task(self, task_id: str) -> None:
        """创建新任务"""
        with self._lock:
            self._tasks[task_id] = {
                'status': 'pending',  # pending, processing, completed, failed, cancelled
                'progress': 0,        # 0-100
                'current_step': '准备解析...',
                'result': None,
                'error': None,
                'created_at': time.time(),
                'updated_at': time.time()
            }

    def update_progress(self, task_id: str, progress: int, current_step: str) -> bool:
        """更新任务进度"""
        with self._lock:
            if task_id in self._tasks:
                self._tasks[task_id].update({
                    'progress': min(100, max(0, progress)),
                    'current_step': current_step,
                    'updated_at': time.time()
                })
                return True
            return False

    def complete_task(self, task_id: str, result: Any) -> bool:
        """标记任务完成"""
        with self._lock:
            if task_id in self._tasks:
                self._tasks[task_id].update({
                    'status': 'completed',
                    'progress': 100,
                    'current_step': '解析完成！',
                    'result': result,
                    'updated_at': time.time()
                })
                return True
            return False

    def fail_task(self, task_id: str, error: str) -> bool:
        """标记任务失败"""
        with self._lock:
            if task_id in self._tasks:
                self._tasks[task_id].update({
                    'status': 'failed',
                    'progress': 0,
                    'current_step': '解析失败',
                    'error': error,
                    'updated_at': time.time()
                })
                return True
            return False

    def get_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        """获取任务状态"""
        with self._lock:
            return self._tasks.get(task_id)

    def cleanup_expired_tasks(self) -> int:
        """清理过期任务，返回清理数量"""
        current_time = time.time()
        expired_tasks = []

        with self._lock:
            for task_id, task_info in self._tasks.items():
                if current_time - task_info['updated_at'] > self._task_ttl:
                    expired_tasks.append(task_id)

            for task_id in expired_tasks:
                del self._tasks[task_id]

        return len(expired_tasks)

# 全局任务管理器实例
task_manager = TaskManager()

# 启动后台清理任务
async def start_cleanup_task():
    """启动定期清理过期任务的后台任务"""
    while True:
        try:
            cleaned = task_manager.cleanup_expired_tasks()
            if cleaned > 0:
                print(f"Cleaned {cleaned} expired tasks")
        except Exception as e:
            print(f"Error in cleanup task: {e}")
        await asyncio.sleep(task_manager._cleanup_interval)