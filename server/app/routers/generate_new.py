# -*- coding: utf-8 -*-
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from typing import Optional
import os
from app.config import QWEN_API_KEY
from app.services.generator_new import NoteGenerator
from app.utils.error_handler import ErrorClassifier
from app.schemas_new import GenerateRequest, MergeNotesRequest

router = APIRouter()

@router.post("/generate")
async def generate_note(request: GenerateRequest):
    """
    调用大模型生成结构化笔记 - 支持Qwen-Long直接处理文件

    输入：文件信息（包含file_id或file_ids）和元数据
    输出：Markdown格式的结构化笔记
    """
    file_info = request.file_info
    if not file_info:
        raise HTTPException(status_code=400, detail="File info is required")

    try:
        # 必须使用真实的API调用（移除所有模拟数据）
        if not QWEN_API_KEY:
            raise ValueError("QWEN_API_KEY environment variable is not set. Please configure it in .env file.")

        generator = NoteGenerator()
        markdown_note = generator.generate_note(
            file_info=file_info,
            content_stats=request.content_stats
        )

        # 确保返回的JSON内容正确处理Unicode字符
        return JSONResponse(
            content={
                "code": 0,
                "message": "生成成功",
                "data": {"markdown": markdown_note}
            },
            media_type="application/json; charset=utf-8"
        )
    except ValueError as e:
        # 使用ErrorClassifier处理Unicode字符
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
        # 使用ErrorClassifier处理Unicode字符
        error_msg = str(e)
        if "timeout" in error_msg.lower() or "超时" in error_msg:
            detailed_error = f"笔记生成超时: {error_msg}。建议：检查网络连接，或稍后重试。如果问题持续，请联系技术支持。"
        elif "memory" in error_msg.lower() or "内存" in error_msg:
            detailed_error = f"内存不足导致生成失败: {error_msg}。建议：简化输入内容或分割大文档后重试。"
        elif "api" in error_msg.lower() or "密钥" in error_msg:
            detailed_error = f"API配置错误: {error_msg}。建议：检查QWEN_API_KEY环境变量设置，或联系系统管理员。"
        else:
            detailed_error = f"笔记生成失败: {error_msg}。建议：稍后重试，或联系技术支持并提供错误详情。"

        # 确保详细错误消息正确处理Unicode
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

@router.post("/merge-notes")
async def merge_notes(request: MergeNotesRequest):
    """
    合并多段笔记为一篇连贯的完整笔记

    输入：多段Markdown格式的笔记列表
    输出：合并后的完整Markdown笔记
    """
    notes_list = request.notes_list
    if not notes_list:
        raise HTTPException(status_code=400, detail="Notes list is required")

    try:
        generator = NoteGenerator()
        merged_note = generator.merge_notes(notes_list)

        return JSONResponse(
            content={
                "code": 0,
                "message": "合并成功",
                "data": {"markdown": merged_note}
            },
            media_type="application/json; charset=utf-8"
        )
    except Exception as e:
        # 使用ErrorClassifier处理Unicode字符
        error_msg = str(e)
        detailed_error = f"笔记合并失败: {error_msg}。建议：检查输入的笔记格式是否正确，或联系技术支持。"

        # 确保详细错误消息正确处理Unicode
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