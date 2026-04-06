import os
import tempfile
from typing import BinaryIO
from fastapi import HTTPException

# 文件大小限制 (15MB)
MAX_FILE_SIZE = 15 * 1024 * 1024  # 15MB in bytes

def save_upload_file(upload_file: BinaryIO, suffix: str = None, max_size: int = MAX_FILE_SIZE) -> str:
    """
    保存上传的文件到临时目录

    Args:
        upload_file: 上传的文件对象
        suffix: 文件后缀名
        max_size: 最大文件大小限制（字节）

    Returns:
        临时文件路径

    Raises:
        HTTPException: 文件过大时抛出异常
    """
    # 检查文件大小
    upload_file.seek(0, 2)  # 移动到文件末尾
    file_size = upload_file.tell()  # 获取文件大小
    upload_file.seek(0)  # 重置文件指针到开头

    if file_size > max_size:
        raise HTTPException(
            status_code=413,
            detail=f"文件大小超过限制 ({max_size // (1024*1024)}MB)"
        )

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
        temp_file.write(upload_file.read())
        return temp_file.name

def cleanup_temp_file(file_path: str):
    """清理临时文件"""
    if os.path.exists(file_path):
        try:
            os.unlink(file_path)
        except OSError:
            pass  # 忽略清理失败的错误

def validate_file_extension(filename: str, allowed_extensions: list) -> bool:
    """
    验证文件扩展名是否允许

    Args:
        filename: 文件名
        allowed_extensions: 允许的扩展名列表（包含点号，如 ['.pdf', '.docx']）

    Returns:
        是否允许
    """
    _, ext = os.path.splitext(filename.lower())
    return ext in [ext.lower() for ext in allowed_extensions]