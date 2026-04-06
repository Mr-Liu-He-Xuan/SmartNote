# -*- coding: utf-8 -*-
import hashlib
import json
import os
import time
from typing import Optional, Dict, Any
from pathlib import Path

class CacheService:
    """缓存服务，用于避免重复生成相同内容的笔记"""

    def __init__(self, cache_dir: str = None):
        if cache_dir is None:
            cache_dir = os.path.join(os.path.dirname(__file__), "..", "temp", "cache")
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        # 缓存过期时间（24小时）
        self.cache_ttl = 24 * 60 * 60  # seconds

    def _generate_cache_key(self, text: str, file_type: str, model: str = "qwen-max") -> str:
        """生成缓存键"""
        # 使用文本内容、文件类型和模型的组合哈希
        content_to_hash = f"{text}|{file_type}|{model}"
        return hashlib.md5(content_to_hash.encode('utf-8')).hexdigest()

    def get_cached_note(self, text: str, file_type: str, model: str = "qwen-max") -> Optional[str]:
        """获取缓存的笔记"""
        cache_key = self._generate_cache_key(text, file_type, model)
        cache_file = self.cache_dir / f"{cache_key}.json"

        if not cache_file.exists():
            return None

        try:
            with open(cache_file, 'r', encoding='utf-8') as f:
                cache_data = json.load(f)

            # 检查缓存是否过期
            if time.time() - cache_data.get('timestamp', 0) > self.cache_ttl:
                # 缓存过期，删除文件
                cache_file.unlink(missing_ok=True)
                return None

            return cache_data.get('note')

        except (json.JSONDecodeError, KeyError, IOError):
            # 缓存文件损坏，删除它
            cache_file.unlink(missing_ok=True)
            return None

    def cache_note(self, text: str, file_type: str, note: str, model: str = "qwen-max") -> None:
        """缓存生成的笔记"""
        cache_key = self._generate_cache_key(text, file_type, model)
        cache_file = self.cache_dir / f"{cache_key}.json"

        cache_data = {
            'timestamp': time.time(),
            'text_hash': hashlib.md5(text.encode('utf-8')).hexdigest(),
            'file_type': file_type,
            'model': model,
            'note': note
        }

        try:
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(cache_data, f, ensure_ascii=False, indent=2)
        except IOError:
            # 缓存写入失败，不影响主流程
            pass

    def clear_expired_cache(self) -> int:
        """清理过期缓存，返回清理的文件数量"""
        cleaned_count = 0
        current_time = time.time()

        for cache_file in self.cache_dir.glob("*.json"):
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    cache_data = json.load(f)

                if current_time - cache_data.get('timestamp', 0) > self.cache_ttl:
                    cache_file.unlink()
                    cleaned_count += 1

            except (json.JSONDecodeError, KeyError, IOError):
                # 文件损坏，直接删除
                cache_file.unlink(missing_ok=True)
                cleaned_count += 1

        return cleaned_count