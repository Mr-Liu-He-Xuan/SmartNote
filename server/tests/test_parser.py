import os
import sys
import unittest

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.services.parser import DocumentParser


class TestTextSplitting(unittest.TestCase):
    """测试文本分段功能"""

    def test_small_text_no_splitting(self):
        """测试小文本不需要分段"""
        text = "这是一个小文本。"
        segments = DocumentParser.split_text(text, max_size=100 * 1024)
        self.assertEqual(len(segments), 1)
        self.assertEqual(segments[0]["content"], text)
        self.assertEqual(segments[0]["segment_number"], 1)

    def test_large_text_splitting(self):
        """测试大文本正确分段"""
        # 创建300KB的测试文本（约300,000字节）
        sentence = "这是一个完整的句子，用于测试文本分段功能。"  # 约63字节
        # 精确计算重复次数，使总大小略小于300KB，确保分成3个分段
        target_size = 295 * 1024  # 295KB，确保能分成3个分段
        sentence_with_newline = sentence + "\n"
        sentence_size = len(sentence_with_newline.encode('utf-8'))
        repetitions = target_size // sentence_size
        large_text = sentence_with_newline * repetitions

        # 验证文本大小在合理范围内
        text_size = len(large_text.encode('utf-8'))
        self.assertGreater(text_size, 200 * 1024)  # 确保大于200KB
        self.assertLess(text_size, 300 * 1024)      # 确保小于300KB

        segments = DocumentParser.split_text(large_text, max_size=100 * 1024)

        # 验证返回3个分段（295KB应该分成3个分段）
        self.assertEqual(len(segments), 3)

        # 验证每个分段都不超过100KB
        for i, segment in enumerate(segments):
            segment_size = len(segment["content"].encode('utf-8'))
            self.assertLessEqual(segment_size, 100 * 1024,
                               f"Segment {i+1} exceeds 100KB limit")
            self.assertEqual(segment["segment_number"], i + 1)

        # 验证所有分段内容拼接后的字符总数与原文本一致
        total_chars = sum(len(seg["content"]) for seg in segments)
        self.assertEqual(total_chars, len(large_text))

        # 验证内容完整性（通过检查关键句子是否存在）
        reconstructed_content = "".join([seg["content"] for seg in segments])
        self.assertIn("这是一个完整的句子，用于测试文本分段功能。", reconstructed_content)

    def test_sentence_boundary_preservation(self):
        """测试句子边界不被切断"""
        # 创建包含完整句子的文本
        sentences = [
            "第一句话结束。",
            "第二句话也结束了！",
            "第三句话问号？",
            "第四句话英文句号.",
            "第五句话英文感叹号!",
            "第六句话英文问号?"
        ]
        text = "\n".join(sentences) * 500  # 重复500次创建大文本

        segments = DocumentParser.split_text(text, max_size=100)

        # 检查每个分段的结尾是否在句子边界
        for segment in segments:
            content = segment["content"]
            if content:
                # 最后一个字符应该是句子结束标点或换行符
                last_char = content.rstrip()[-1] if content.rstrip() else ''
                self.assertIn(last_char, '。！？.!?\n',
                             f"Segment ends with '{last_char}', not a sentence boundary")

    def test_very_long_single_sentence(self):
        """测试超长单句的处理"""
        # 创建一个超长的句子（没有标点）
        long_sentence = "这是一个没有标点符号的超长句子" * 1000  # 约15KB
        segments = DocumentParser.split_text(long_sentence, max_size=1000)  # 1KB限制

        # 应该被切分成多个分段
        self.assertGreater(len(segments), 1)

        # 每个分段都不应超过限制
        for segment in segments:
            segment_size = len(segment["content"].encode('utf-8'))
            self.assertLessEqual(segment_size, 1000)

    def test_empty_text(self):
        """测试空文本处理"""
        segments = DocumentParser.split_text("", max_size=100 * 1024)
        self.assertEqual(len(segments), 1)
        self.assertEqual(segments[0]["content"], "")
        self.assertEqual(segments[0]["segment_number"], 1)
        self.assertEqual(segments[0]["estimated_tokens"], 0)

    def test_whitespace_only_text(self):
        """测试只有空白字符的文本"""
        whitespace_text = "   \n\t  \n   "
        segments = DocumentParser.split_text(whitespace_text, max_size=100 * 1024)
        self.assertEqual(len(segments), 1)
        # 空白文本应该被保留但token数为0
        self.assertEqual(segments[0]["estimated_tokens"], 0)


if __name__ == '__main__':
    unittest.main()