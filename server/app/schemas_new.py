from pydantic import BaseModel
from typing import Optional, Any, Dict, List

class APIResponse(BaseModel):
    """统一API响应格式"""
    code: int
    message: str
    data: Optional[Any] = None

class ErrorResponse(BaseModel):
    """统一错误响应格式"""
    code: int
    message: str
    data: None = None

class GenerateRequest(BaseModel):
    """生成笔记请求模型 - 支持文件信息"""
    file_info: Dict[str, Any]  # 包含file_id或file_ids等文件信息
    file_type: Optional[str] = None  # docx/pdf/pptx/image
    original_filename: Optional[str] = None
    content_stats: Optional[Dict[str, Any]] = None  # 包含结构特征统计

class GenerateBatchRequest(BaseModel):
    """批量生成笔记请求模型 - 支持文件信息列表"""
    file_infos: List[Dict[str, Any]]  # 文件信息列表
    content_stats: Optional[Dict[str, Any]] = None  # 包含结构特征统计

class MergeNotesRequest(BaseModel):
    """合并笔记请求模型"""
    notes_list: list[str]