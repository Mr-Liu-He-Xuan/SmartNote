import json
import asyncio
from typing import Optional, List
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from app.config import QWEN_API_KEY
from app.services.generator_new import NoteGenerator
from app.utils.error_handler import ErrorClassifier
from app.schemas_new import GenerateBatchRequest

router = APIRouter()

async def generate_progress_events(file_infos: List[dict], content_stats: Optional[dict] = None):
    """生成SSE事件流 - 支持Qwen-Long直接处理文件"""
    try:
        if not QWEN_API_KEY:
            error_msg = "QWEN_API_KEY environment variable is not set. Please configure it in .env file."
            yield f"data: {json.dumps({'current': 0, 'total': 0, 'status': 'error', 'message': error_msg}, ensure_ascii=False)}\n\n"
            return

        generator = NoteGenerator()

        # 收集所有生成的markdown内容
        all_markdown_parts = []

        # 处理每个文件
        for i, file_info in enumerate(file_infos, 1):
            try:
                # 发送进度更新：正在处理当前文件
                yield f"data: {json.dumps({'current': i, 'total': len(file_infos), 'status': 'processing', 'message': f'正在生成第{i}/{len(file_infos)}个文件的笔记...'}, ensure_ascii=False)}\n\n"
                await asyncio.sleep(0.01)

                # 调用API生成当前文件的笔记
                markdown_note = generator.generate_note(file_info, content_stats)

                if not markdown_note or not markdown_note.strip():
                    raise ValueError("API返回空结果")

                # 发送成功结果
                success_result = {
                    "current": i,
                    "total": len(file_infos),
                    "status": "success",
                    "message": f"第{i}/{len(file_infos)}个文件生成完成",
                    "markdown": markdown_note.strip()
                }
                yield f"data: {json.dumps(success_result, ensure_ascii=False)}\n\n"
                all_markdown_parts.append(markdown_note.strip())

                # 添加小延迟避免API调用过于频繁
                await asyncio.sleep(0.1)

            except Exception as e:
                # 尝试重试一次
                try:
                    yield f"data: {json.dumps({'current': i, 'total': len(file_infos), 'status': 'retrying', 'message': f'第{i}/{len(file_infos)}个文件失败，正在重试...'}, ensure_ascii=False)}\n\n"
                    await asyncio.sleep(1)  # 等待1秒后重试

                    # 重试生成笔记
                    markdown_note = generator.generate_note(file_info, content_stats)

                    if not markdown_note or not markdown_note.strip():
                        raise ValueError("API返回空结果")

                    # 发送成功结果
                    success_result = {
                        "current": i,
                        "total": len(file_infos),
                        "status": "success",
                        "message": f"第{i}/{len(file_infos)}个文件重试成功",
                        "markdown": markdown_note.strip()
                    }
                    yield f"data: {json.dumps(success_result, ensure_ascii=False)}\n\n"
                    all_markdown_parts.append(markdown_note.strip())

                except Exception as retry_e:
                    # 重试也失败，发送错误信息
                    error_msg = str(retry_e)
                    error_result = {
                        "current": i,
                        "total": len(file_infos),
                        "status": "error",
                        "message": f"第{i}/{len(file_infos)}个文件生成失败: {error_msg}",
                        "error": True
                    }
                    yield f"data: {json.dumps(error_result, ensure_ascii=False)}\n\n"
                    # 继续处理下一个文件，而不是完全停止
                    continue

        # 发送最终完成事件
        final_markdown = "\n\n---\n\n".join(all_markdown_parts)
        yield f"data: {json.dumps({'current': len(file_infos), 'total': len(file_infos), 'status': 'completed', 'message': '批量生成完成', 'final_markdown': final_markdown}, ensure_ascii=False)}\n\n"

    except Exception as e:
        error_msg = str(e)
        if "timeout" in error_msg.lower() or "超时" in error_msg:
            detailed_error = f"笔记生成超时: {error_msg}。建议：检查网络连接，或稍后重试。"
        elif "memory" in error_msg.lower() or "内存" in error_msg:
            detailed_error = f"内存不足导致生成失败: {error_msg}。建议：简化输入内容或分割大文档后重试。"
        elif "api" in error_msg.lower() or "密钥" in error_msg:
            detailed_error = f"API配置错误: {error_msg}。建议：检查QWEN_API_KEY环境变量设置。"
        else:
            detailed_error = f"批量生成失败: {error_msg}。建议：稍后重试。"

        safe_detailed_error = ErrorClassifier.enhance_error_message(detailed_error, "")
        yield f"data: {json.dumps({'current': 0, 'total': 0, 'status': 'error', 'message': safe_detailed_error}, ensure_ascii=False)}\n\n"

@router.post("/generate-batch")
async def generate_batch_stream(request: GenerateBatchRequest):
    """
    批量生成笔记并实时推送进度 - 支持Qwen-Long直接处理文件

    使用 Server-Sent Events (SSE) 实时推送进度到前端
    前端需要使用 EventSource 或类似机制监听事件
    """
    # 修改请求格式以适应新的文件信息结构
    if not hasattr(request, 'file_infos') or not request.file_infos:
        raise HTTPException(status_code=400, detail="File infos list is required and cannot be empty")

    return StreamingResponse(
        generate_progress_events(request.file_infos, request.content_stats),
        media_type="text/event-stream; charset=utf-8"
    )