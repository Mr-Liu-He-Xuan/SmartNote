import os
import logging
from typing import Dict, Any, Optional
from pptx import Presentation
from PIL import Image
import io
import tempfile
import comtypes.client
import pythoncom
from openai import OpenAI
from app.config import QWEN_API_KEY
from app.utils.error_handler import ErrorClassifier

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DocumentParser:
    """文档解析服务 - 支持Qwen-Long模型直接处理文件"""

    def __init__(self):
        # 初始化OpenAI客户端（用于Qwen-Long的OpenAI兼容接口）
        self.client = OpenAI(
            api_key=QWEN_API_KEY,
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
        )

    @staticmethod
    def detect_file_type(filename: str) -> str:
        """检测文件类型"""
        filename = filename.lower()
        if filename.endswith('.docx'):
            return 'docx'
        elif filename.endswith('.pdf'):
            return 'pdf'
        # PPT文件格式已禁用，不再支持
        elif filename.endswith(('.pptx', '.ppt')):
            raise ValueError(f"不支持的文件格式。系统当前仅支持Word(.docx)、PDF和图片格式。")
        elif filename.endswith(('.png', '.jpg', '.jpeg', '.bmp', '.gif', '.tiff', '.webp')):
            return 'image'
        else:
            supported_formats = "PDF、Word(.docx)、PPT(.pptx)、图片(.png/.jpg/.jpeg/.bmp/.gif/.tiff/.webp)"
            raise ValueError(f"不支持的文件格式。建议：请确保文件扩展名正确（{supported_formats}），或重命名文件使用正确的扩展名。")

    def upload_file_to_qwen(self, file_path: str, file_type: str) -> str:
        """上传文件到Qwen-Long并返回file-id"""
        try:
            purpose = "file-extract"

            # 上传文件
            try:
                with open(file_path, "rb") as file:
                    file_object = self.client.files.create(
                        file=file,
                        purpose=purpose
                    )
            except Exception as e:
                logger.error(f"文件上传到Qwen-Long失败: {str(e)}")
                raise ValueError(f"文件上传失败: {str(e)}。建议：检查文件是否损坏，或尝试重新上传。如果是Word文档，请确保使用.docx格式。")

            logger.info(f"文件上传成功，file-id: {file_object.id}")
            return file_object.id

        except Exception as e:
            logger.error(f"文件上传失败: {str(e)}")
            enhanced_error = ErrorClassifier.enhance_error_message(str(e), "文件上传")
            raise ValueError(enhanced_error)

    def convert_ppt_to_images(self, ppt_path: str) -> list:
        """PPT文件格式已禁用，不再支持"""
        return []

            # 打开PPT文件
            try:
                # 尝试不同的打开方式
                try:
                    presentation = powerpoint.Presentations.Open(ppt_path, WithWindow=True)
                except:
                    try:
                        presentation = powerpoint.Presentations.Open(ppt_path, ReadOnly=True)
                    except:
                        presentation = powerpoint.Presentations.Open(ppt_path)
            except Exception as e:
                logger.error(f"打开PPT文件失败: {str(e)}")
                powerpoint.Quit()
                pythoncom.CoUninitialize()
                raise ValueError(f"无法打开PPT文件: {str(e)}。建议：检查文件是否损坏，或尝试重新保存PPT文件。")

            image_paths = []

            # 遍历每张幻灯片
            for i in range(1, presentation.Slides.Count + 1):
                try:
                    slide = presentation.Slides(i)

                    # 创建临时文件保存图片
                    temp_path = os.path.join(tempfile.gettempdir(), f"slide_{i}.png")

                    # 导出幻灯片为图片
                    # Export方法参数：FileName, FilterName, ScaleWidth, ScaleHeight
                    slide.Export(temp_path, "PNG")
                    image_paths.append(temp_path)
                    logger.info(f"已导出第{i}张幻灯片为图片: {temp_path}")
                except Exception as e:
                    logger.error(f"导出第{i}张幻灯片失败: {str(e)}")
                    continue  # 继续处理下一张幻灯片，而不是完全失败

                image_paths.append(temp_path)

                logger.info(f"已导出第{i}张幻灯片为图片: {temp_path}")

            # 关闭演示文稿和PowerPoint应用
            presentation.Close()
            powerpoint.Quit()

            # 清理COM
            pythoncom.CoUninitialize()

            return image_paths

        except Exception as e:
            logger.error(f"PPT转图片失败: {str(e)}")

            # 尝试清理COM
            try:
                pythoncom.CoUninitialize()
            except:
                pass

            enhanced_error = ErrorClassifier.enhance_error_message(str(e), "PPT转图片")
            raise ValueError(enhanced_error)

    def parse_document(self, file_path: str, filename: str) -> Dict[str, Any]:
        """解析文档 - 直接上传到Qwen-Long"""
        try:
            file_type = self.detect_file_type(filename)

            # 所有支持的文件类型都直接上传到Qwen-Long
            file_id = self.upload_file_to_qwen(file_path, file_type)

            return {
                "file_id": file_id,
                "filename": filename,
                "file_type": file_type,
                "is_ppt": False
            }

        except Exception as e:
            logger.error(f"Document parsing failed for {filename}: {str(e)}")
            raise