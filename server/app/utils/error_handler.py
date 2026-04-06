# -*- coding: utf-8 -*-
"""
统一错误处理工具，提供一致的错误消息格式和解决方案建议
"""

import re
from typing import Dict, List, Tuple


class ErrorClassifier:
    """错误分类器，用于识别错误类型并提供相应的解决方案"""

    @staticmethod
    def classify_error(error_msg: str) -> Tuple[str, str]:
        """
        分类错误并返回错误类型和解决方案

        Args:
            error_msg: 原始错误消息

        Returns:
            tuple: (错误类型, 解决方案建议)
        """
        error_msg_lower = error_msg.lower()

        # 文件相关错误
        if any(keyword in error_msg_lower for keyword in ['corrupted', '损坏', 'invalid', '无效']):
            return "FILE_CORRUPTED", "文件已损坏或格式无效。建议：重新下载文件，或用原生应用程序（Word/PowerPoint/Acrobat）打开并另存为新文件。"

        elif any(keyword in error_msg_lower for keyword in ['encrypted', '加密', 'password', '密码']):
            return "FILE_ENCRYPTED", "文件受密码保护。建议：移除密码保护后再上传，或提供未加密版本。"

        elif any(keyword in error_msg_lower for keyword in ['permission', '权限', 'access denied']):
            return "PERMISSION_ERROR", "权限不足。建议：检查文件或目录权限设置，确保应用程序有读取/写入权限。"

        elif any(keyword in error_msg_lower for keyword in ['size', '大小', '50mb', 'large', 'big']):
            return "FILE_TOO_LARGE", "文件过大。建议：压缩文件或分割大文件后再上传（最大50MB）。对于大文档，可考虑提取关键章节分别处理。"

        # 内存相关错误
        elif any(keyword in error_msg_lower for keyword in ['memory', '内存', 'out of memory', 'ram']):
            return "MEMORY_ERROR", "内存不足。建议：分割大文件为多个小文件分别处理，或增加系统内存后重试。"

        # 网络/API相关错误
        elif any(keyword in error_msg_lower for keyword in ['timeout', '超时', 'connection', '连接']):
            return "NETWORK_ERROR", "网络连接问题。建议：检查网络连接和防火墙设置，确保可以访问所需服务。"

        elif any(keyword in error_msg_lower for keyword in ['401', 'unauthorized', '未授权', '密钥', 'key', 'api key']):
            return "AUTH_ERROR", "API密钥无效或未授权。建议：检查API密钥配置是否正确，或在服务提供商控制台获取新的API密钥。"

        elif any(keyword in error_msg_lower for keyword in ['429', 'rate limit', '频率', '配额']):
            return "RATE_LIMIT_ERROR", "API调用频率超出限制。建议：等待几分钟后重试，或联系服务提供商升级您的API配额。"

        elif any(keyword in error_msg_lower for keyword in ['500', '503', 'internal server', '服务不可用']):
            return "SERVER_ERROR", "服务器内部错误。建议：稍后重试，或联系技术支持报告此问题。"

        # 依赖/环境相关错误
        elif any(keyword in error_msg_lower for keyword in ['import', 'dependency', '依赖', 'module not found', 'no module']):
            return "DEPENDENCY_ERROR", "缺少依赖库。建议：运行相应的pip install命令安装缺失的包，或联系系统管理员检查环境配置。"

        # OCR/图片相关错误
        elif any(keyword in error_msg_lower for keyword in ['ocr', 'paddle', 'image', '图片', 'format', '格式']):
            return "OCR_ERROR", "图片处理失败。建议：确保图片清晰（分辨率300DPI以上）、包含可读文字，且为标准格式（PNG/JPG）。避免上传截图或模糊图片。"

        # 磁盘空间错误
        elif any(keyword in error_msg_lower for keyword in ['space', '空间', 'disk', '磁盘', 'full']):
            return "DISK_SPACE_ERROR", "磁盘空间不足。建议：清理磁盘空间或选择其他存储位置。"

        else:
            return "UNKNOWN_ERROR", "未知错误。建议：检查输入内容和系统状态，或联系技术支持并提供完整的错误详情。"

    @staticmethod
    def _safe_unicode_string(value) -> str:
        """
        安全地将任意值转换为UTF-8字符串，避免UnicodeEncodeError/UnicodeDecodeError

        Args:
            value: 任意类型的值

        Returns:
            UTF-8编码的安全字符串
        """
        if value is None:
            return ""

        if isinstance(value, str):
            # 已经是字符串，确保可以安全编码/解码
            try:
                # 尝试用UTF-8编码再解码，处理可能的编码问题
                return value.encode('utf-8', errors='replace').decode('utf-8')
            except (UnicodeEncodeError, UnicodeDecodeError):
                # 如果失败，使用repr并清理
                return repr(value).encode('utf-8', errors='replace').decode('utf-8')
        elif isinstance(value, bytes):
            # 字节数据，尝试用UTF-8解码
            try:
                return value.decode('utf-8', errors='replace')
            except UnicodeDecodeError:
                # 如果UTF-8解码失败，尝试其他常见编码
                for encoding in ['gbk', 'latin1', 'cp1252']:
                    try:
                        return value.decode(encoding, errors='replace')
                    except UnicodeDecodeError:
                        continue
                # 所有编码都失败，使用repr
                return repr(value).encode('utf-8', errors='replace').decode('utf-8')
        else:
            # 其他类型，转换为字符串
            try:
                str_value = str(value)
                return str_value.encode('utf-8', errors='replace').decode('utf-8')
            except (UnicodeEncodeError, UnicodeDecodeError):
                return repr(value).encode('utf-8', errors='replace').decode('utf-8')

    @staticmethod
    def enhance_error_message(original_error, context="") -> str:
        """
        增强错误消息，添加上下文和解决方案

        Args:
            original_error: 原始错误消息（可以是任意类型）
            context: 错误发生的上下文（如"PDF解析"、"笔记生成"等）

        Returns:
            增强后的错误消息
        """
        # 安全地转换为UTF-8字符串
        safe_error = ErrorClassifier._safe_unicode_string(original_error)
        safe_context = ErrorClassifier._safe_unicode_string(context)

        error_type, solution = ErrorClassifier.classify_error(safe_error)

        if safe_context:
            enhanced_msg = f"{safe_context}失败: {safe_error}。{solution}"
        else:
            enhanced_msg = f"{safe_error}。{solution}"

        # 确保返回的消息是UTF-8编码的
        return ErrorClassifier._safe_unicode_string(enhanced_msg)