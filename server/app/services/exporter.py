import os
import tempfile
import uuid
from typing import Optional
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.oxml.ns import qn
import markdown
import re
from app.utils.error_handler import ErrorClassifier

class DocumentExporter:
    """文档导出服务"""

    def __init__(self):
        pass

    def _sanitize_filename(self, filename: str) -> str:
        """清理文件名，移除非法字符并确保URL安全"""
        # 移除Windows非法文件名字符
        sanitized = re.sub(r'[<>:"/\\|?*]', '_', filename)
        # 移除URL不安全字符（保留空格、中文、字母数字、下划线、连字符、点）
        sanitized = re.sub(r'[^\w\-\. \u4e00-\u9fff]', '_', sanitized)
        # 限制长度
        if len(sanitized) > 100:
            sanitized = sanitized[:100]
        return sanitized or "exported_note"

    def _extract_title_from_markdown(self, markdown_content: str) -> str:
        """从Markdown内容中提取标题作为文件名"""
        lines = markdown_content.strip().split('\n')
        for line in lines:
            if line.startswith('# '):
                title = line[2:].strip()
                if title:
                    return self._sanitize_filename(title)
        return "学习笔记"

    def export(self, markdown_content: str, export_format: str, output_dir: str) -> str:
        """
        导出Markdown内容为指定格式

        Args:
            markdown_content: Markdown格式的内容
            export_format: 导出格式 (markdown, docx, pdf)
            output_dir: 输出目录

        Returns:
            导出文件的完整路径
        """
        if not markdown_content.strip():
            enhanced_error = ErrorClassifier.enhance_error_message("Markdown内容为空", "导出")
            raise ValueError(enhanced_error)

        # 生成文件名
        title = self._extract_title_from_markdown(markdown_content)
        filename = f"{title}_{uuid.uuid4().hex[:8]}"

        if export_format == "markdown":
            return self._export_markdown(markdown_content, filename, output_dir)
        elif export_format == "docx":
            return self._export_docx(markdown_content, filename, output_dir)
        elif export_format == "pdf":
            return self._export_pdf(markdown_content, filename, output_dir)
        else:
            raise ValueError(f"Unsupported export format: {export_format}")

    def _export_markdown(self, markdown_content: str, filename: str, output_dir: str) -> str:
        """导出为Markdown文件"""
        file_path = os.path.join(output_dir, f"{filename}.md")

        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(markdown_content)

        return file_path

    def _export_docx(self, markdown_content: str, filename: str, output_dir: str) -> str:
        """导出为Word文档"""
        try:
            from docx import Document
        except ImportError:
            enhanced_error = ErrorClassifier.enhance_error_message("缺少DOCX导出依赖", "Word导出")
            raise ValueError(enhanced_error)

        file_path = os.path.join(output_dir, f"{filename}.docx")

        # 创建Word文档
        doc = Document()

        # 设置默认字体
        style = doc.styles['Normal']
        style.font.name = '微软雅黑'
        style._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
        style.font.size = Pt(12)

        # 将Markdown转换为HTML，然后解析为Word内容
        html_content = markdown.markdown(markdown_content)

        # 简单的Markdown到Word转换（可以根据需要扩展）
        lines = markdown_content.split('\n')

        for line in lines:
            line = line.strip()
            if not line:
                # 空行，添加段落分隔
                doc.add_paragraph()
                continue

            # 处理标题
            if line.startswith('# '):
                p = doc.add_heading(line[2:], level=1)
            elif line.startswith('## '):
                p = doc.add_heading(line[3:], level=2)
            elif line.startswith('### '):
                p = doc.add_heading(line[4:], level=3)
            elif line.startswith('#### '):
                p = doc.add_heading(line[5:], level=4)
            elif line.startswith('##### '):
                p = doc.add_heading(line[6:], level=5)
            elif line.startswith('###### '):
                p = doc.add_heading(line[7:], level=6)
            # 处理列表项
            elif line.startswith('- ') or line.startswith('* '):
                p = doc.add_paragraph(line[2:], style='List Bullet')
            elif re.match(r'^\d+\.', line):
                p = doc.add_paragraph(line[line.find('.')+1:].strip(), style='List Number')
            # 处理粗体
            elif '**' in line or '__' in line:
                p = doc.add_paragraph()
                self._add_formatted_text(p, line)
            else:
                p = doc.add_paragraph(line)

            # 设置段落样式
            if 'p' in locals():
                p.style.font.name = '微软雅黑'
                p.style._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

        try:
            doc.save(file_path)
            return file_path
        except Exception as e:
            enhanced_error = ErrorClassifier.enhance_error_message(str(e), "Word文档保存")
            raise ValueError(enhanced_error)

    def _add_formatted_text(self, paragraph, text):
        """添加带格式的文本（粗体、斜体等）"""
        # 简单处理粗体
        parts = []
        current = ""
        in_bold = False

        i = 0
        while i < len(text):
            if text[i:i+2] == '**':
                if in_bold:
                    # 结束粗体
                    run = paragraph.add_run(current)
                    run.bold = True
                    current = ""
                    in_bold = False
                    i += 2
                else:
                    # 开始粗体
                    if current:
                        paragraph.add_run(current)
                        current = ""
                    in_bold = True
                    i += 2
            else:
                current += text[i]
                i += 1

        if current:
            if in_bold:
                run = paragraph.add_run(current)
                run.bold = True
            else:
                paragraph.add_run(current)

    def _export_pdf(self, markdown_content: str, filename: str, output_dir: str) -> str:
        """导出为PDF文档"""
        file_path = os.path.join(output_dir, f"{filename}.pdf")

        # 尝试使用WeasyPrint（延迟导入）
        try:
            from weasyprint import HTML, CSS
        except ImportError:
            # 如果没有安装WeasyPrint，返回HTML文件作为替代
            html_content = markdown.markdown(
                markdown_content,
                extensions=['tables', 'fenced_code']
            )

            css_content = """
            body {
                font-family: "Microsoft YaHei", "SimSun", sans-serif;
                line-height: 1.6;
                margin: 40px;
                color: #333;
            }
            h1, h2, h3, h4, h5, h6 {
                color: #2c3e50;
                margin-top: 24px;
                margin-bottom: 16px;
            }
            h1 { font-size: 2em; border-bottom: 1px solid #eee; padding-bottom: 10px; }
            h2 { font-size: 1.5em; }
            h3 { font-size: 1.25em; }
            p { margin: 16px 0; }
            ul, ol { margin: 16px 0; padding-left: 30px; }
            li { margin: 8px 0; }
            code {
                background-color: #f8f9fa;
                padding: 2px 4px;
                border-radius: 3px;
                font-family: monospace;
            }
            pre {
                background-color: #f8f9fa;
                padding: 16px;
                border-radius: 6px;
                overflow-x: auto;
                font-family: monospace;
            }
            table {
                border-collapse: collapse;
                width: 100%;
                margin: 16px 0;
            }
            th, td {
                border: 1px solid #ddd;
                padding: 12px;
                text-align: left;
            }
            th {
                background-color: #f8f9fa;
                font-weight: bold;
            }
            """

            full_html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="utf-8">
                <style>{css_content}</style>
            </head>
            <body>
                {html_content}
            </body>
            </html>
            """

            html_file_path = os.path.join(output_dir, f"{filename}.html")
            with open(html_file_path, 'w', encoding='utf-8') as f:
                f.write(full_html)

            enhanced_error = ErrorClassifier.enhance_error_message("缺少PDF导出依赖", "PDF导出")
            raise ValueError(f"{enhanced_error}。下载HTML文件手动转换为PDF：{html_file_path}")

        # 如果WeasyPrint可用，继续正常流程
        try:
            # 将Markdown转换为HTML
            html_content = markdown.markdown(
                markdown_content,
                extensions=['tables', 'fenced_code']
            )

            # 添加基本的CSS样式
            css_content = """
            body {
                font-family: "Microsoft YaHei", "SimSun", sans-serif;
                line-height: 1.6;
                margin: 40px;
                color: #333;
            }
            h1, h2, h3, h4, h5, h6 {
                color: #2c3e50;
                margin-top: 24px;
                margin-bottom: 16px;
            }
            h1 { font-size: 2em; border-bottom: 1px solid #eee; padding-bottom: 10px; }
            h2 { font-size: 1.5em; }
            h3 { font-size: 1.25em; }
            p { margin: 16px 0; }
            ul, ol { margin: 16px 0; padding-left: 30px; }
            li { margin: 8px 0; }
            code {
                background-color: #f8f9fa;
                padding: 2px 4px;
                border-radius: 3px;
                font-family: monospace;
            }
            pre {
                background-color: #f8f9fa;
                padding: 16px;
                border-radius: 6px;
                overflow-x: auto;
                font-family: monospace;
            }
            table {
                border-collapse: collapse;
                width: 100%;
                margin: 16px 0;
            }
            th, td {
                border: 1px solid #ddd;
                padding: 12px;
                text-align: left;
            }
            th {
                background-color: #f8f9fa;
                font-weight: bold;
            }
            """

            # 创建完整的HTML文档
            full_html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="utf-8">
                <style>{css_content}</style>
            </head>
            <body>
                {html_content}
            </body>
            </html>
            """

            # 生成PDF
            HTML(string=full_html).write_pdf(file_path)

            return file_path

        except Exception as e:
            # WeasyPrint运行时错误，也返回HTML作为备选
            html_file_path = os.path.join(output_dir, f"{filename}.html")
            with open(html_file_path, 'w', encoding='utf-8') as f:
                f.write(full_html)

            enhanced_error = ErrorClassifier.enhance_error_message(str(e), "PDF生成")
            raise ValueError(f"{enhanced_error}。下载HTML文件手动转换为PDF：{html_file_path}")