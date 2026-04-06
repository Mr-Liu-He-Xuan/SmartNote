from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel
from typing import Optional
import os
import re
from urllib.parse import quote, unquote, quote_plus
from app.services.exporter import DocumentExporter
from app.config import TEMP_DIR

router = APIRouter()

class ExportRequest(BaseModel):
    format: str  # markdown, docx, pdf
    markdown: str

@router.post("/export")
async def export_document(request: ExportRequest):
    """
    将Markdown笔记导出为指定格式文件

    支持格式: markdown, docx, pdf
    """
    if not request.markdown:
        raise HTTPException(status_code=400, detail="Markdown content is required")

    if request.format not in ["markdown", "docx", "pdf"]:
        raise HTTPException(status_code=400, detail="Unsupported export format. Supported: markdown, docx, pdf")

    try:
        # 创建导出器实例
        exporter = DocumentExporter()

        # 导出文件
        file_path = exporter.export(
            markdown_content=request.markdown,
            export_format=request.format,
            output_dir=TEMP_DIR
        )

        # 生成临时下载URL（对文件名进行URL编码确保安全性）
        filename = os.path.basename(file_path)
        safe_filename = quote(filename, safe='')  # 对文件名进行URL编码
        download_url = f"/download/{safe_filename}"

        return JSONResponse(
            content={
                "code": 0,
                "message": "导出成功",
                "data": {
                    "download_url": download_url
                }
            },
            media_type="application/json; charset=utf-8"
        )

    except ValueError as e:
        safe_error_msg = ErrorClassifier.enhance_error_message(e, "")
        return JSONResponse(
            content={
                "code": 1,
                "message": safe_error_msg,
                "data": None
            },
            status_code=400,
            media_type="application/json; charset=utf-8"
        )
    except Exception as e:
        detailed_error = f"导出失败: {e}"
        safe_detailed_error = ErrorClassifier.enhance_error_message(detailed_error, "")
        return JSONResponse(
            content={
                "code": 1,
                "message": safe_detailed_error,
                "data": None
            },
            status_code=500,
            media_type="application/json; charset=utf-8"
        )

@router.get("/download/{encoded_filename}")
async def download_file(encoded_filename: str):
    """
    下载导出的文件（支持URL编码的文件名）
    """
    # URL解码文件名
    try:
        filename = unquote(encoded_filename)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid filename encoding")

    # 验证文件名安全性（只允许字母、数字、下划线、连字符、点、中文字符和空格）
    if not re.match(r'^[\w\-\. \u4e00-\u9fff]+$', filename):
        raise HTTPException(status_code=400, detail="Invalid filename")

    file_path = os.path.join(TEMP_DIR, filename)

    # 额外的安全检查：确保文件路径在TEMP_DIR目录下
    if not os.path.abspath(file_path).startswith(os.path.abspath(TEMP_DIR)):
        raise HTTPException(status_code=403, detail="Access denied")

    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found")

    # 根据文件扩展名设置Content-Type
    content_type = "application/octet-stream"
    if filename.endswith('.md'):
        content_type = "text/markdown"
    elif filename.endswith('.docx'):
        content_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    elif filename.endswith('.pdf'):
        content_type = "application/pdf"

    # 为FileResponse设置正确的Content-Disposition头，支持UTF-8文件名
    ascii_filename = filename.encode('ascii', 'ignore').decode('ascii') or 'download'
    utf8_filename = quote_plus(filename.encode('utf-8'))

    headers = {
        'Content-Disposition': f'attachment; filename="{ascii_filename}"; filename*=UTF-8\'\'{utf8_filename}'
    }

    return FileResponse(
        path=file_path,
        media_type=content_type,
        headers=headers
    )