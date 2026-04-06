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

        # 系统消息1：角色定义
        messages.append({
            'role': 'system',
            'content': '你是一位资深学科教师和教育专家，擅长将复杂知识点转化为深度学习材料。请根据提供的文档内容生成结构化的、具有理解-应用-拓展三个层次的深度学习笔记。'
        })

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
要求：
1. 使用Markdown格式，包含清晰的标题层级（#、##、###）
2. **每个主要章节必须包含以下五个核心要素**：
   - **定义解释**：清晰准确的概念定义，使用生活化语言解释专业术语
   - **核心原理**：深入浅出的原理解释，揭示本质而非表面现象
   - **关键公式**：如有数学公式，需完整呈现、解释每个符号含义，并说明公式的物理/实际意义
   - **实际案例**：提供2-3个贴近生活的具体应用实例，展示理论如何解决实际问题
   - **常见误区**：明确指出学习过程中容易犯的3个典型错误，并给出正确理解方式
3. **增加'## 知识图谱'章节**：
   - 使用思维导图式的层级结构
   - 清晰列出本章与前后章节的知识关联和逻辑脉络
   - 标注前置依赖知识和后续延伸方向
4. **添加'## 思考题'部分**：
   - 提供3个有深度的引导性问题，分别对应理解、应用、拓展三个层次
   - 问题应能促进批判性思维和知识迁移
5. **对于算法类内容**：
   - 必须给出详细的**伪代码**（包含注释说明每一步的作用）
   - 或提供**流程图描述**（用文字详细描述流程图的每个节点和决策分支）
   - 解释算法的时间复杂度和空间复杂度
6. **增加'## 扩展阅读'建议**：
   - 推荐2-3个高质量的深入学习资源（优先推荐经典书籍、权威论文、优质在线课程）
   - 对每个资源简要说明其特点和适用场景
7. **增加'## 关联知识'章节**，包含三个子章节：
   - ### prerequisite（前置基础）：学习当前内容必须掌握的3-5个核心基础知识
   - ### extension（延伸拓展）：基于当前内容可以进一步探索的3-5个高级概念
   - ### application（实际应用）：当前知识在工业界、学术界或日常生活中的5个具体应用场景
8. **内容层次要求**：
   - **理解层**：确保概念解释准确、原理阐述清晰
   - **应用层**：提供丰富的实例和实践指导
   - **拓展层**：激发深度思考和知识迁移
9. 用粗体标记所有关键概念和重要术语
10. 保持内容的专业性、准确性和完整性，避免过度简化
11. 如果原文是中文，请用中文生成笔记；如果原文包含英文术语，请保留英文术语并在括号中提供中文解释

请直接输出Markdown格式的笔记，不要包含其他说明文字。确保内容丰富、结构完整、层次分明，真正达到深度学习材料的标准。
"""

        messages.append({
            'role': 'user',
            'content': user_message
        })

        return messages

    def _call_qwen_long_api(self, messages: list) -> str:
        """调用Qwen-Long API"""
        try:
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

            return response.choices[0].message.content

        except Exception as e:
            enhanced_error = ErrorClassifier.enhance_error_message(str(e), "API请求")
            raise ValueError(enhanced_error)

    def generate_note(self, file_info: Dict[str, Any], content_stats: Optional[Dict[str, Any]] = None) -> str:
        """生成结构化笔记 - 直接使用Qwen-Long处理文件"""
        try:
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
                return cached_note

            # 调用API生成笔记
            markdown_note = self._call_qwen_long_api(messages)
            if not markdown_note or not markdown_note.strip():
                raise ValueError("API返回空结果。建议：稍后重试，或尝试简化输入内容。")

            # 缓存生成的笔记
            self.cache_service.cache_note(cache_key, file_info.get('file_type', 'unknown'), markdown_note.strip(), "qwen-long")
            return markdown_note.strip()

        except Exception as e:
            # 使用ErrorClassifier的安全Unicode处理
            import traceback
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