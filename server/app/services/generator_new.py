import os
import json
import time
import asyncio
from typing import Dict, Any, Optional, List, Generator
from openai import OpenAI
from app.config import QWEN_API_KEY
from app.utils.error_handler import ErrorClassifier
from app.services.cache_service import CacheService

class NoteGenerator:
    """大模型笔记生成服务 - 支持Qwen-Long模型直接处理文件"""

    def __init__(self):
        if not QWEN_API_KEY:
            raise ValueError("QWEN_API_KEY environment variable is required")

        # 初始化OpenAI客户端（用于Qwen-Long的OpenAI兼容接口）
        self.client = OpenAI(
            api_key=QWEN_API_KEY,
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
        )

        self.cache_service = CacheService()

    def analyze_content(self, file_info: Dict[str, Any], content_stats: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """分析内容特征，用于动态调整Prompt"""
        analysis = {
            'file_type': file_info.get('file_type', 'unknown'),
            'is_ppt': file_info.get('is_ppt', False),
            'slide_count': file_info.get('slide_count', 0) if file_info.get('is_ppt') else 0,
            'recommendations': {}
        }

        # 基于文件类型的特殊处理
        if file_info.get('is_ppt'):
            analysis['recommendations']['format_style'] = 'outline'
            analysis['recommendations']['emphasis'] = 'key_points'
        elif file_info.get('file_type') == 'docx':
            analysis['recommendations']['format_style'] = 'paragraph'
            analysis['recommendations']['emphasis'] = 'detailed_content'
        elif file_info.get('file_type') == 'pdf':
            analysis['recommendations']['format_style'] = 'balanced'
            analysis['recommendations']['emphasis'] = 'balanced'
        else:
            # 默认策略
            analysis['recommendations']['format_style'] = 'balanced'
            analysis['recommendations']['emphasis'] = 'balanced'

        return analysis

    def _build_prompt(self, file_info: Dict[str, Any], analysis: Optional[Dict[str, Any]] = None) -> list:
        """构建生成笔记的提示词 - 返回消息列表格式"""
        messages = []

        # 不添加任何系统消息，直接使用文件引用

        # 系统消息2：文件引用
        if file_info.get('is_ppt'):
            # PPT文件（已转为图片）
            file_ids = file_info.get('file_ids', [])
            file_id_refs = [f"fileid://{file_id}" for file_id in file_ids]
            messages.append({
                'role': 'system',
                'content': ','.join(file_id_refs)
            })
        else:
            # 单个文件（PDF/Word/图片）
            file_id = file_info.get('file_id')
            if file_id:
                messages.append({
                    'role': 'system',
                    'content': f"fileid://{file_id}"
                })

        # 用户消息：具体问题
        user_message = """
你是一名严格的内容处理助手，必须遵守以下规则：
1. **仅基于上传文件的实际内容生成笔记**，禁止添加任何外部知识、假设或示例中的特定术语
2. **绝对禁止复制或引用本提示词中的任何内容**，包括但不限于“定义解释”、“核心原理”、“关键公式”等结构化要求
3. **内容必须完全源自文件本身**，如果文件中没有相关内容，则相应部分留空或省略
4. **使用Markdown格式**，但结构应根据文件内容自然形成，不强制套用固定模板
5. **保持原始语言**：中文文件用中文输出，英文术语保留原样
6. **重点突出**：用粗体标记文件中的关键概念和重要术语
7. **禁止创造性发挥**：不添加文件中不存在的案例、公式、思考题或扩展阅读建议

请直接输出基于文件内容的Markdown格式笔记，不要包含任何指令确认、规则说明或元描述。立即开始从文件中提取内容并格式化输出。
"""

        messages.append({
            'role': 'user',
            'content': '基于上传的文件内容，直接生成Markdown格式的学习笔记。不要添加任何指令确认、规则说明或元描述。立即开始从文件中提取内容并格式化输出。'
        })

        return messages

    def _call_qwen_long_api(self, messages: list) -> str:
        """调用Qwen-Long API - 添加详细诊断日志"""
        try:
            # 调用前诊断日志
            print(f"[DIAGNOSTIC] AI调用开始 - 时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"[DIAGNOSTIC] 模型: qwen-long")
            print(f"[DIAGNOSTIC] 消息数量: {len(messages)}")

            # 记录请求开始时间
            start_time = time.time()
            print(f"[API_CALL] 请求模型: qwen-long")

            response = self.client.chat.completions.create(
                model="qwen-long",
                messages=messages,
                stream=False
            )

            # 计算响应时间
            end_time = time.time()
            response_time = (end_time - start_time) * 1000  # 转换为毫秒

            print(f"[API_CALL] 响应时间: {response_time:.2f}ms")

            # 返回后诊断日志
            if response and hasattr(response, 'choices') and len(response.choices) > 0:
                content = response.choices[0].message.content
                print(f"[DIAGNOSTIC] AI返回成功 - 内容长度: {len(content) if content else 0} 字符")
                print(f"[DIAGNOSTIC] 前100字符预览: {content[:100] if content else '无内容'}...")
            else:
                print("[DIAGNOSTIC] AI返回异常 - 无有效内容")

            return response.choices[0].message.content

        except Exception as e:
            # 异常诊断日志
            print(f"[DIAGNOSTIC] AI调用异常 - 错误类型: {type(e).__name__}")
            print(f"[DIAGNOSTIC] 错误详情: {str(e)}")
            import traceback
            print(f"[DIAGNOSTIC] 完整堆栈: {traceback.format_exc()}")

            enhanced_error = ErrorClassifier.enhance_error_message(str(e), "API请求")
            raise ValueError(enhanced_error)

    def generate_note(self, file_info: Dict[str, Any], content_stats: Optional[Dict[str, Any]] = None) -> str:
        """生成结构化笔记 - 直接使用Qwen-Long处理文件"""
        try:
            print(f"[DIAGNOSTIC] 开始生成笔记 - 文件信息: {file_info}")

            # 分析内容特征
            analysis = self.analyze_content(file_info, content_stats)
            messages = self._build_prompt(file_info, analysis)

            # 生成缓存键
            cache_key_data = {
                'file_id': file_info.get('file_id'),
                'file_ids': file_info.get('file_ids', []),
                'file_type': file_info.get('file_type'),
                'is_ppt': file_info.get('is_ppt', False)
            }

            # 尝试从缓存获取
            cache_key = str(cache_key_data)
            cached_note = self.cache_service.get_cached_note(cache_key, file_info.get('file_type', 'unknown'), "qwen-long")
            if cached_note:
                print(f"[DIAGNOSTIC] 从缓存获取笔记成功 - 缓存键: {cache_key[:20]}...")
                return cached_note
            else:
                print(f"[DIAGNOSTIC] 缓存未命中 - 将调用AI生成新笔记")

            # 调用API生成笔记
            print(f"[DIAGNOSTIC] 调用AI生成笔记 - 开始")
            markdown_note = self._call_qwen_long_api(messages)
            print(f"[DIAGNOSTIC] 调用AI生成笔记 - 完成")

            if not markdown_note or not markdown_note.strip():
                raise ValueError("API返回空结果。建议：稍后重试，或尝试简化输入内容。")

            # 保存前诊断日志
            print(f"[DIAGNOSTIC] 准备保存结果 - 内容长度: {len(markdown_note.strip())} 字符")
            print(f"[DIAGNOSTIC] 前100字符预览: {markdown_note.strip()[:100]}...")

            # 缓存生成的笔记
            self.cache_service.cache_note(cache_key, file_info.get('file_type', 'unknown'), markdown_note.strip(), "qwen-long")

            # 保存后诊断日志
            print(f"[DIAGNOSTIC] 结果保存成功 - 缓存键: {cache_key[:20]}...")

            return markdown_note.strip()

        except Exception as e:
            # 异常诊断日志
            print(f"[DIAGNOSTIC] 笔记生成异常 - 错误类型: {type(e).__name__}")
            print(f"[DIAGNOSTIC] 错误详情: {str(e)}")
            import traceback
            print(f"[DIAGNOSTIC] 完整堆栈: {traceback.format_exc()}")

            # 使用ErrorClassifier的安全Unicode处理
            error_details = f"Original error: {repr(e)}\nTraceback: {traceback.format_exc()}"
            enhanced_error = ErrorClassifier.enhance_error_message(error_details, "笔记生成")
            raise ValueError(enhanced_error)

    def generate_batch(self, file_infos: List[Dict[str, Any]], content_stats: Optional[Dict[str, Any]] = None) -> Generator[Dict[str, Any], None, None]:
        """
        批量生成笔记，支持进度反馈

        Args:
            file_infos: 文件信息列表
            content_stats: 内容统计信息

        Yields:
            进度信息字典: {current: 当前文件索引, total: 总文件数, status: 状态, markdown: 当前文件生成的markdown}
        """
        if not file_infos:
            yield {"current": 0, "total": 0, "status": "error", "message": "没有需要处理的文件"}
            return

        total = len(file_infos)

        for i, file_info in enumerate(file_infos, 1):
            try:
                # 发送进度更新：正在处理当前文件
                yield {"current": i, "total": total, "status": "processing", "message": f"正在生成第{i}/{total}个文件的笔记..."}

                # 调用API生成当前文件的笔记
                analysis = self.analyze_content(file_info, content_stats)
                messages = self._build_prompt(file_info, analysis)
                markdown_note = self._call_qwen_long_api(messages)

                if not markdown_note or not markdown_note.strip():
                    raise ValueError("API返回空结果")

                # 发送成功结果
                yield {
                    "current": i,
                    "total": total,
                    "status": "success",
                    "message": f"第{i}/{total}个文件生成完成",
                    "markdown": markdown_note.strip()
                }

                # 添加小延迟避免API调用过于频繁
                time.sleep(0.1)

            except Exception as e:
                # 尝试重试一次
                try:
                    yield {"current": i, "total": total, "status": "retrying", "message": f"第{i}/{total}个文件失败，正在重试..."}
                    time.sleep(1)  # 等待1秒后重试

                    analysis = self.analyze_content(file_info, content_stats)
                    messages = self._build_prompt(file_info, analysis)
                    markdown_note = self._call_qwen_long_api(messages)

                    if not markdown_note or not markdown_note.strip():
                        raise ValueError("API返回空结果")

                    yield {
                        "current": i,
                        "total": total,
                        "status": "success",
                        "message": f"第{i}/{total}个文件重试成功",
                        "markdown": markdown_note.strip()
                    }

                except Exception as retry_e:
                    # 重试也失败，发送错误信息
                    error_msg = str(retry_e)
                    yield {
                        "current": i,
                        "total": total,
                        "status": "error",
                        "message": f"第{i}/{total}个文件生成失败: {error_msg}",
                        "error": True
                    }
                    # 继续处理下一个文件，而不是完全停止
                    continue