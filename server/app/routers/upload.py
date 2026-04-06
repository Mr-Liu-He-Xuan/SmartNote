from fastapi import APIRouter, File, UploadFile, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from typing import Dict, Any
import os
import logging
import uuid
from app.services.parser_new import DocumentParser  # 确保使用正确的解析器
from app.utils.file_handler import save_upload_file, cleanup_temp_file, validate_file_extension
from app.services.task_manager import task_manager
from app.utils.error_handler import ErrorClassifier
from app.schemas_new import APIResponse

# 配置日志
logger = logging.getLogger(__name__)

router = APIRouter()

# 支持的文件扩展名
ALLOWED_EXTENSIONS = ['.pdf', '.docx', '.png', '.jpg', '.jpeg', '.bmp', '.gif', '.tiff', '.webp']

def get_file_size(file_path: str) -> int:
    """获取文件大小"""
    return os.path.getsize(file_path)

def estimate_total_pages(file_path: str, file_type: str) -> int:
    """估算文件总页数/处理单元数，用于进度计算"""
    try:
        if file_type == 'pdf':
            from PyPDF2 import PdfReader
            reader = PdfReader(file_path)
            return len(reader.pages)
        elif file_type == 'pptx':
            from pptx import Presentation
            prs = Presentation(file_path)
            return len(prs.slides)
        elif file_type == 'docx':
            # DOCX没有明确的页数概念，按段落估算
            from docx import Document
            doc = Document(file_path)
            return max(1, len(doc.paragraphs) // 10)  # 每10段落算1页
        else:
            # 图片和其他格式视为1页
            return 1
    except Exception as e:
        logger.warning(f"Failed to estimate pages for {file_path}: {e}")
        return 1

async def parse_document_background(task_id: str, temp_file_path: str, filename: str):
    """后台任务：直接上传文件到Qwen-Long，不进行本地解析"""
    try:
        # 初始化进度
        task_manager.update_progress(task_id, 5, "正在初始化文件上传...")

        # 创建解析器实例
        parser = DocumentParser()
        file_type = parser.detect_file_type(filename)

        # 直接上传文件到Qwen-Long，不进行本地解析
        task_manager.update_progress(task_id, 30, "正在上传文件到Qwen-Long...")
        file_id = parser.upload_file_to_qwen(temp_file_path, file_type)

        # 构建结果
        result = {
            "file_id": file_id,
            "filename": filename,
            "file_type": file_type,
            "is_ppt": file_type == 'pptx',
            "message": "文件已成功上传到Qwen-Long，无需本地解析"
        }

        # 更新进度
        task_manager.update_progress(task_id, 100, "文件上传完成！")

        # 标记任务完成
        task_manager.complete_task(task_id, result)
        logger.info(f"Successfully uploaded {filename} to Qwen-Long")
    """后台任务：直接上传文件到Qwen-Long，不进行本地解析"""
    try:
        # 初始化进度
        task_manager.update_progress(task_id, 5, "正在初始化文件上传...")

        # 创建解析器实例
        parser = DocumentParser()
        file_type = parser.detect_file_type(filename)

        # 直接上传文件到Qwen-Long，不进行本地解析
        task_manager.update_progress(task_id, 30, "正在上传文件到Qwen-Long...")
        file_id = parser.upload_file_to_qwen(temp_file_path, file_type)

        # 构建结果
        result = {
            "file_id": file_id,
            "filename": filename,
            "file_type": file_type,
            "is_ppt": file_type == 'pptx',
            "message": "文件已成功上传到Qwen-Long，无需本地解析"
        }

        # 更新进度
        task_manager.update_progress(task_id, 100, "文件上传完成！")

        # 标记任务完成
        task_manager.complete_task(task_id, result)
        logger.info(f"Successfully uploaded {filename} to Qwen-Long")

    except ValueError as e:
        logger.warning(f"Upload validation error for {filename}: {e}")
        detailed_error = ErrorClassifier.enhance_error_message(e, "文件上传")
        task_manager.fail_task(task_id, detailed_error)
    except Exception as e:
        logger.error(f"Unexpected upload error for {filename}: {e}")
        detailed_error = ErrorClassifier.enhance_error_message(e, "文件上传")
        task_manager.fail_task(task_id, detailed_error)
    finally:
        # 清理临时文件
        cleanup_temp_file(temp_file_path)

        # 创建解析器实例
        parser = DocumentParser()
        file_type = parser.detect_file_type(filename)

        # 估算总处理单元数
        total_units = estimate_total_pages(temp_file_path, file_type)
        task_manager.update_progress(task_id, 10, f"检测到{total_units}个处理单元，开始解析...")

        # 根据文件类型进行解析
        if file_type == 'docx':
            text = parser.parse_docx(temp_file_path)
            task_manager.update_progress(task_id, 100, "Word文档解析完成！")
        elif file_type == 'pdf':
            # PDF需要逐页处理以提供进度
            from PyPDF2 import PdfReader
            reader = PdfReader(temp_file_path)

            # 检查PDF是否加密
            if reader.is_encrypted:
                try:
                    reader.decrypt("")
                except Exception:
                    raise ValueError("PDF文档已加密，无法解析。请提供未加密的PDF文件。")

            text_parts = []
            processed_pages = 0

            for page_num, page in enumerate(reader.pages, 1):
                try:
                    page_text = page.extract_text()
                    if page_text and page_text.strip():
                        text_parts.append(f"### 第 {page_num} 页")
                        text_parts.append(page_text.strip())
                        text_parts.append("")  # 空行分隔

                    processed_pages += 1
                    # 更新进度（跳过初始10%）
                    progress = 10 + int((processed_pages / total_units) * 80)
                    task_manager.update_progress(task_id, progress, f"正在解析第 {page_num} 页...")

                except Exception as page_error:
                    logger.warning(f"PDF page {page_num} extraction failed: {str(page_error)}")
                    text_parts.append(f"### 第 {page_num} 页")
                    text_parts.append(f"[第 {page_num} 页解析失败: {str(page_error)}]")
                    text_parts.append("")
                    processed_pages += 1

            text = "\n".join(text_parts) if text_parts else "PDF文档中未找到可提取的文本内容。"
            task_manager.update_progress(task_id, 95, "PDF文档解析完成，整理结果...")

        elif file_type == 'pptx':
            # 不进行本地解析，直接上传到Qwen-Long
            parser = DocumentParser()
            file_id = parser.upload_file_to_qwen(temp_file_path, file_type)

            # 返回文件ID，让前端直接传给Qwen-Long
            return {
                "file_id": file_id,
                "filename": filename,
                "file_type": file_type,
                "is_ppt": True
            }

        elif file_type == 'image':
            text = parser.parse_image(temp_file_path)
            task_manager.update_progress(task_id, 100, "图片OCR解析完成！")
        else:
            raise ValueError(f"不支持的文件类型: {file_type}")

        # 构建基础结果
        base_result = {
            "text": text,
            "filename": filename,
            "file_type": file_type,
            "char_count": len(text),
            "has_content": bool(text.strip()),
            "parse_stats": {
                "file_size": get_file_size(temp_file_path),
                "char_count": len(text),
                "has_content": bool(text.strip()),
                "total_units": total_units
            }
        }

        # 智能分段（用于后续的批量生成）
        try:
            segments = parser.split_text(
                text=text,
                file_type=file_type,
                max_size=100 * 1024,  # 100KB per segment
                max_segments=50       # 最多50个分段
            )

            # 提取纯内容列表（兼容现有API）
            segment_contents = [seg["content"] for seg in segments]

            # 添加分段信息到结果
            base_result["segments"] = segments
            base_result["segment_contents"] = segment_contents
            base_result["segment_count"] = len(segments)

        except Exception as e:
            logger.warning(f"Failed to create segments for {filename}: {e}")
            # 如果分段失败，回退到不分段
            base_result["segments"] = [{"content": text, "segment_number": 1, "estimated_tokens": len(text) // 4}]
            base_result["segment_contents"] = [text]
            base_result["segment_count"] = 1

        result = base_result

        # 标记任务完成
        task_manager.complete_task(task_id, result)
        logger.info(f"Successfully parsed {filename}, char_count: {len(text)}")

    except ValueError as e:
        logger.warning(f"Parse validation error for {filename}: {e}")

        detailed_error = ErrorClassifier.enhance_error_message(e, "文档解析")

        task_manager.fail_task(task_id, detailed_error)
    except Exception as e:
        logger.error(f"Unexpected parse error for {filename}: {e}")

        detailed_error = ErrorClassifier.enhance_error_message(e, "文档解析")

        task_manager.fail_task(task_id, detailed_error)
    finally:
        # 清理临时文件
        cleanup_temp_file(temp_file_path)

@router.post("/parse")
async def parse_document_async(file: UploadFile = File(...), background_tasks: BackgroundTasks = BackgroundTasks()):
    """
    异步解析上传的文档文件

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