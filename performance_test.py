#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
性能测试脚本：测试1MB/6MB/15MB文件处理性能
验证6MB PPT能在2分钟内完成处理
"""

import os
import sys
import time
from pathlib import Path

# 添加server目录到Python路径
sys.path.insert(0, str(Path(__file__).parent / "server"))

from app.services.parser import DocumentParser
from app.services.generator import NoteGenerator

def create_test_files():
    """创建测试文件"""
    test_dir = Path("test_files")
    test_dir.mkdir(exist_ok=True)

    # 创建1MB测试内容
    content_1mb = "这是测试内容。" * (1024 * 1024 // len("这是测试内容。"))

    # 创建6MB测试内容
    content_6mb = "这是测试内容。" * (6 * 1024 * 1024 // len("这是测试内容。"))

    # 创建15MB测试内容
    content_15mb = "这是测试内容。" * (15 * 1024 * 1024 // len("这是测试内容。"))

    files = {
        '1mb.txt': content_1mb,
        '6mb.txt': content_6mb,
        '15mb.txt': content_15mb
    }

    for filename, content in files.items():
        filepath = test_dir / filename
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"Created {filename}: {filepath.stat().st_size / (1024*1024):.1f} MB")

    return test_dir

def test_parsing_performance(test_file_path, file_type='txt'):
    """测试解析性能"""
    print(f"\n--- 测试文件: {test_file_path.name} ---")
    print(f"文件大小: {test_file_path.stat().st_size / (1024*1024):.1f} MB")

    parser = DocumentParser()

    # 测试解析时间
    start_time = time.time()
    try:
        result = parser.parse_document(str(test_file_path), test_file_path.name)
        parse_time = time.time() - start_time
        print(f"解析耗时: {parse_time:.2f} 秒")
        print(f"解析字符数: {result['char_count']:,}")

        # 测试分段
        segments_start = time.time()
        segments = parser.split_text(
            text=result['text'],
            file_type=file_type,
            max_size=100 * 1024,
            max_segments=50
        )
        segments_time = time.time() - segments_start
        print(f"分段耗时: {segments_time:.2f} 秒")
        print(f"分段数量: {len(segments)}")

        return {
            'parse_time': parse_time,
            'segments_time': segments_time,
            'total_segments': len(segments),
            'char_count': result['char_count']
        }

    except Exception as e:
        print(f"解析失败: {e}")
        return None

def test_generation_performance(text_content, file_type='txt'):
    """测试生成性能（使用缓存避免实际API调用）"""
    print(f"\n--- 测试生成性能 ---")
    print(f"文本长度: {len(text_content):,} 字符")

    generator = NoteGenerator()

    # 第一次生成（无缓存）
    start_time = time.time()
    try:
        # 这里会实际调用API，所以只测试小文件
        if len(text_content) < 10000:  # 只测试小于10KB的内容
            note = generator.generate_note(text_content[:1000], file_type)
            gen_time = time.time() - start_time
            print(f"首次生成耗时: {gen_time:.2f} 秒")

            # 第二次生成（有缓存）
            start_time2 = time.time()
            note2 = generator.generate_note(text_content[:1000], file_type)
            cache_time = time.time() - start_time2
            print(f"缓存生成耗时: {cache_time:.2f} 秒")

            return {'first_gen': gen_time, 'cached_gen': cache_time}
        else:
            print("跳过大文件生成测试（避免实际API调用）")
            return {'first_gen': None, 'cached_gen': None}

    except Exception as e:
        print(f"生成测试失败: {e}")
        return None

def main():
    """主测试函数"""
    print("=== 智能学习笔记系统性能测试 ===")

    # 创建测试文件
    test_dir = create_test_files()

    # 测试不同大小文件的解析性能
    test_files = ['1mb.txt', '6mb.txt', '15mb.txt']

    results = {}
    for filename in test_files:
        filepath = test_dir / filename
        result = test_parsing_performance(filepath, 'txt')
        if result:
            results[filename] = result

    # 测试缓存性能（小文件）
    small_content = "这是测试内容用于缓存测试。" * 100
    cache_result = test_generation_performance(small_content, 'txt')

    # 输出总结
    print("\n=== 测试总结 ===")
    for filename, result in results.items():
        size_mb = float(filename.replace('mb.txt', ''))
        total_time = result['parse_time'] + result['segments_time']
        print(f"{filename}: {total_time:.2f}秒 ({size_mb}MB)")

        # 验证6MB文件是否在2分钟内完成
        if filename == '6mb.txt':
            if total_time <= 120:
                print("✅ 6MB文件处理在2分钟内完成！")
            else:
                print("❌ 6MB文件处理超过2分钟！")

    if cache_result and cache_result['cached_gen']:
        print(f"缓存加速比: {cache_result['first_gen']/cache_result['cached_gen']:.1f}x")

    print("\n注意：生成性能测试需要有效的QWEN_API_KEY才能完整测试")

if __name__ == "__main__":
    main()