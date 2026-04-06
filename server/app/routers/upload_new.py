from fastapi import APIRouter, File, UploadFile, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from typing import Dict, Any
import os
import logging
import uuid
from app.services.parser_new import DocumentParser
from app.utils.file_handler import save_upload_file, cleanup_temp_file, validate_file_extension
from app.services.task_manager import task_manager
from app.utils.error_handler import ErrorClassifier
from app.schemas_new import APIResponse

# 配置日志
logger = logging.getLogger(__name__)

router = APIRouter()

# 支持的文件扩展名
ALLOWED_EXTENSIONS = ['.pdf', '.docx', '.pptx', '.ppt', '.png', '.jpg', '.jpeg', '.bmp', '.gif', '.tiff', '.webp']

def get_file_size(file_path: str) -> int:
    """获取文件大小"""
    return os.path.getsize(file_path)

async def parse_document_background(task_id: str, temp_file_path: str, filename: str):
    """后台任务：解析文档并更新进度 - 支持Qwen-Long直接处理文件"""
    try:
        # 初始化进度
        task_manager.update_progress(task_id, 5, "正在初始化解析器...")

        # 创建解析器实例
        parser = DocumentParser()
        file_type = parser.detect_file_type(filename)

        # 更新进度
        task_manager.update_progress(task_id, 10, f"开始处理{file_type}文件...")

        # 根据文件类型进行处理
        if file_type == 'pptx':
            # PPT文件需要先转为图片
            task_manager.update_progress(task_id, 20, "正在将PPT转换为图片...")
            try:
                image_paths = parser.convert_ppt_to_images(temp_file_path)
            except Exception as e:
                logger.error(f"PPT转图片失败: {str(e)}")
                detailed_error = f"PPT转图片失败: {str(e)}。建议：检查PowerPoint是否安装并正常工作，或尝试重新上传文件。"
                task_manager.fail_task(task_id, detailed_error)
                return

            # 上传所有图片
            task_manager.update_progress(task_id, 40, "正在上传图片到Qwen-Long...")
            file_ids = []
            for i, image_path in enumerate(image_paths):
                file_id = parser.upload_file_to_qwen(image_path, 'image')
                file_ids.append(file_id)
                progress = 40 + int((i + 1) / len(image_paths) * 50)
                task_manager.update_progress(task_id, progress, f"正在上传第{i+1}/{len(image_paths)}张图片...")

            result = {
                "file_ids": file_ids,
                "filename": filename,
                "file_type": file_type,
                "is_ppt": True,
                "slide_count": len(image_paths),
                "parse_stats": {
                    "file_size": get_file_size(temp_file_path),
                    "slide_count": len(image_paths),
                    "total_files": len(file_ids)
                }
            }

            task_manager.update_progress(task_id, 95, "PPT处理完成，整理结果...")

        else:
            # PDF、Word、图片直接上传
            task_manager.update_progress(task_id, 30, "正在上传文件到Qwen-Long...")
            file_id = parser.upload_file_to_qwen(temp_file_path, file_type)

            result = {
                "file_id": file_id,
                "filename": filename,
                "file_type": file_type,
                "is_ppt": False,
                "parse_stats": {
                    "file_size": get_file_size(temp_file_path)
                }
            }

            task_manager.update_progress(task_id, 95, "文件上传完成，整理结果...")

        # 标记任务完成
        task_manager.complete_task(task_id, result)
        logger.info(f"Successfully processed {filename}")

    except ValueError as e:
        logger.warning(f"Parse validation error for {filename}: {e}")

        detailed_error = ErrorClassifier.enhance_error_message(e, "文档解析")

        task_manager.fail_task(task_id, detailed_error)
    except Exception as e:
        logger.error(f"Unexpected parse error for {filename}: {str(e)}")

        detailed_error = ErrorClassifier.enhance_error_message(e, "文档解析")

        task_manager.fail_task(task_id, detailed_error)
    finally:
        # 清理临时文件
        cleanup_temp_file(temp_file_path)

@router.post("/parse")
async def parse_document_async(file: UploadFile = File(...), background_tasks: BackgroundTasks = BackgroundTasks()):
    """
    异步解析上传的文档文件 - 支持Qwen-Long直接处理文件

    支持格式: PDF, Word(.docx), PPT(.pptx), 图片(.png/.jpg/.jpeg/.bmp/.gif/.tiff/.webp)
    返回任务ID，前端可通过 /tasks/{task_id} 轮询进度
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="未提供文件")

    # 验证文件扩展名
    if not validate_file_extension(file.filename, ALLOWED_EXTENSIONS):
        supported_formats = "PDF、Word(.docx)、PPT(.pptx)、图片(.png/.jpg/.jpeg/.bmp/.gif/.tiff/.webp)"
        raise HTTPException(status_code=400, detail=f"不支持的文件格式。支持的格式: {supported_formats}")

    # 保存上传的文件（包含大小验证）
    suffix = os.path.splitext(file.filename)[1]
    try:
        temp_file_path = save_upload_file(file.file, suffix=suffix)
    except HTTPException:
        # 文件过大异常直接抛出
        raise
    except Exception as e:
        logger.error(f"File save error: {str(e)}")
        enhanced_error = ErrorClassifier.enhance_error_message(str(e), "文件保存")
        raise HTTPException(status_code=500, detail=enhanced_error)

    # 创建任务ID
    task_id = str(uuid.uuid4())
    task_manager.create_task(task_id)

    # 添加后台任务
    background_tasks.add_task(parse_document_background, task_id, temp_file_path, file.filename)

    logger.info(f"Started async parsing task {task_id} for {file.filename}")

    return JSONResponse(
        content=APIResponse(
            code=0,
            message="解析任务已启动",
            data={"task_id": task_id}
        ).model_dump(),
        media_type="application/json; charset=utf-8"
    )

@router.get("/tasks/{task_id}")
async def get_task_status(task_id: str):
    """获取任务状态和进度"""
    task_info = task_manager.get_task(task_id)

    if not task_info:
        raise HTTPException(status_code=404, detail="任务不存在或已过期")

    response_data = {
        "task_id": task_id,
        "status": task_info["status"],
        "progress": task_info["progress"],
        "current_step": task_info["current_step"]
    }

    # 只在任务完成时返回结果
    if task_info["status"] == "completed":
        response_data["result"] = task_info["result"]
    elif task_info["status"] == "failed":
        response_data["error"] = task_info["error"]

    return JSONResponse(
        content={
            "code": 0,
            "message": "获取任务状态成功",
            "data": response_data
        },
        media_type="application/json; charset=utf-8"
    )

@router.delete("/tasks/{task_id}")
async def cancel_task(task_id: str):
    """取消指定的任务"""
    task_info = task_manager.get_task(task_id)

    if not task_info:
        raise HTTPException(status_code=404, detail="任务不存在或已过期")

    # 只有正在处理中的任务才能取消
    if task_info["status"] not in ["pending", "processing"]:
        raise HTTPException(status_code=400, detail=f"任务状态为 {task_info['status']}，无法取消")

    # 标记任务为已取消
    task_manager.fail_task(task_id, "用户已取消此任务")

    logger.info(f"Task {task_id} has been cancelled by user")

    return JSONResponse(
        content={
            "code": 0,
            "message": "任务已成功取消",
            "data": {"task_id": task_id}
        },
        media_type="application/json; charset=utf-8"
    )