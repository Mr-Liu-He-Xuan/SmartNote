# 智能学习笔记生成系统

基于大模型的学习笔记工具。导入 PDF/Word/PPT/图片，生成结构化笔记，支持编辑与导出 Markdown/Word/PDF。无需登录，数据存浏览器本地。

## 技术栈

| 层级 | 技术 |
| :-- | :-- |
| 前端 | Vue 3 + UEditor Plus + IndexedDB |
| 后端 | FastAPI + 通义千问 API (qwen-max) |
| 解析 | python-pptx / python-docx / PyPDF2 / PaddleOCR |
| 导出 | python-docx / WeasyPrint |

## 依赖详解

### Python后端依赖 (server/requirements.txt)

**Web框架与API**:
- `fastapi==0.115.4` - 高性能Web框架，用于构建RESTful API
- `uvicorn==0.32.1` - ASGI服务器，用于运行FastAPI应用
- `python-multipart==0.0.9` - 处理multipart/form-data文件上传

**文档解析**:
- `python-docx==1.1.2` - 解析和处理Word (.docx) 文件
- `PyPDF2==3.0.1` - 解析PDF文件，支持多页文档和元数据提取
- `python-pptx==1.0.2` - 解析PowerPoint (.pptx) 文件，提取幻灯片内容
- `paddleocr==2.7.3` - 基于PaddlePaddle的OCR引擎，支持中英文文字识别
- `paddlepaddle==3.3.1` - PaddleOCR的底层深度学习框架
- `numpy==1.26.4` - 数值计算库，PaddlePaddle的依赖（必须使用1.x版本）

**HTTP与工具**:
- `requests==2.32.3` - HTTP客户端库，用于API调用
- `python-dotenv==1.0.1` - 加载.env环境变量文件
- `markdown==3.7` - Markdown解析和处理

**文件导出**:
- `weasyprint==62.1` - HTML转PDF导出，支持CSS样式
- `lxml>=3.1.0` - XML/HTML处理库，python-docx和weasyprint的依赖

### Node.js前端依赖 (client/package.json)

**核心框架**:
- `vue@3.4.0` - 渐进式JavaScript框架，构建用户界面
- `vue-router@4.6.4` - Vue官方路由管理器

**UI组件库**:
- `element-plus@2.7.0` - 基于Vue 3的桌面端组件库，提供现代化UI组件

**富文本编辑器**:
- `ueditor-plus@0.0.1` - 百度UEditor的Vue 3封装版本
- `ueditor-plus-main@4.5.0` - UEditor Plus的核心功能包

**HTTP客户端**:
- `axios@1.6.0` - Promise-based HTTP客户端，用于API请求

**文档处理**:
- `html2pdf.js@0.14.0` - 将HTML页面转换为PDF文件
- `marked@17.0.5` - 高性能Markdown解析器

**构建工具**:
- `vite@5.0.0` - 新一代前端构建工具，提供快速开发服务器
- `@vitejs/plugin-vue@5.0.0` - Vite的Vue插件，支持Vue单文件组件

### 依赖兼容性说明

**重要版本约束**:
- **Python 3.12.7**: 项目经过测试确认在此版本下稳定运行
- **numpy 1.26.4**: 必须使用1.x版本，2.x版本与PaddlePaddle不兼容
- **PaddleOCR 2.7.3**: 需要配合PaddlePaddle 3.3.1使用

**Windows特定依赖**:
- WeasyPrint在Windows上需要额外安装GTK运行时环境
- PaddleOCR首次使用时会自动下载约18MB的中文OCR模型

**依赖安装命令**:
```bash
# 后端依赖安装
cd server
pip install -r requirements.txt

# 前端依赖安装  
cd ../client
npm install
```

## 目录结构

```
SmartNote/
├── client/              # 前端项目
│   ├── src/             # 源代码
│   └── package.json     # 前端依赖
├── server/              # 后端项目  
│   ├── app/             # 应用代码
│   └── requirements.txt # Python依赖
├── README.md            # 本说明文件
└── .gitignore           # Git忽略文件
```

## 环境要求

- Python 3.12.7 (必需)
- Node.js 16+
- pip (Python包管理器)
- npm (Node.js包管理器)

## 安装步骤

### 1. 克隆项目
```bash
git clone <repository-url>
cd SmartNote
```

### 2. 安装后端依赖
```bash
# 进入后端目录
cd server

# 创建虚拟环境（推荐）
# 确保使用Python 3.12.7
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
venv\Scripts\activate     # Windows

# 安装Python依赖
pip install -r requirements.txt
```

### 3. 安装前端依赖
```bash
# 进入前端目录
cd ../client

# 安装Node.js依赖
npm install
```

### 4. 配置API密钥（必需）

要使用通义千问 API 进行智能笔记生成，需要配置API密钥：

```bash
# 在server目录下创建.env文件
echo "QWEN_API_KEY=your-api-key-here" > .env
```

> **注意**: 项目强制使用通义千问 qwen-max 模型进行智能笔记生成，必须配置有效的API密钥。系统已移除所有模拟/回退逻辑，未配置API密钥将无法生成笔记。

## 运行项目

### 开发模式

**启动后端服务:**
```bash
# 在server目录下
cd server
uvicorn app.main:app --host 0.0.0.0 --port 8002 --reload
```

**启动前端服务:**
```bash
# 在client目录下
cd ../client
npm run dev
```

访问 `http://localhost:3000` 即可使用应用。

### 生产模式

**构建前端:**
```bash
cd client
npm run build
```

**运行生产后端:**
```bash
cd server
uvicorn app.main:app --host 0.0.0.0 --port 8002
```

将前端构建产物部署到Web服务器，或使用Vite预览：
```bash
cd client
npm run preview
```

## 功能特性

### 文件支持
- **PDF**: 多页文档解析，支持加密PDF（需无密码）
- **Word (.docx)**: 段落、标题、表格、页眉页脚解析
- **PPT (.pptx)**: 幻灯片、文本框、表格、备注解析  
- **图片**: PNG/JPG/JPEG/BMP/GIF/TIFF/WebP格式，支持OCR文字识别

### 核心功能
- **双栏编辑界面**: 左侧智能生成的笔记（可编辑），右侧原始文件内容（只读参考）
- **异步解析**: 大文件后台处理，实时进度显示
- **批量生成**: 支持大文档分段处理，SSE流式响应实时推送进度
- **自动保存**: 编辑内容2秒内自动保存到浏览器本地存储
- **多格式导出**: Markdown/Word/PDF格式导出
- **离线使用**: 所有数据存储在浏览器IndexedDB中
- **响应式设计**: 支持桌面和移动设备，移动端自动切换为上下布局
- **真实AI生成**: 使用通义千问 qwen-max 模型生成高质量结构化笔记

### 错误处理
- 文件损坏检测与提示
- 加密文件处理建议  
- 大小限制（50MB）提醒
- 网络错误重试机制
- OCR失败备用方案

## 项目配置

### 环境变量
在 `server/.env` 文件中配置：

```bash
# 通义千问 API配置（必需）
QWEN_API_KEY=your-api-key

# 临时文件目录（默认为server/app/temp）
TEMP_DIR=/path/to/temp
```

### 文件大小限制
默认限制为50MB，可在以下位置修改：

- 前端: `client/src/components/FileUploader.vue` (第240行)
- 后端: `server/app/utils/file_handler.py` (第7行)

## 故障排除

### 常见问题

**1. PaddleOCR安装失败**
```bash
# 尝试使用国内源
pip install paddleocr -i https://pypi.tuna.tsinghua.edu.cn/simple
```

**2. WeasyPrint PDF导出失败**
```bash
# Windows需要安装额外依赖
# 下载并安装: https://github.com/tschoonj/GTK-for-Windows-Runtime-Environment-Installer
```

**3. 前端依赖安装慢**
```bash
# 使用国内镜像源
npm config set registry https://registry.npmmirror.com
```

**4. 跨域问题**
确保后端运行在 `http://localhost:8002`，前端Vite配置已设置代理。

### 调试技巧

**查看后端日志:**
```bash
# 启动时添加--log-level debug
uvicorn app.main:app --host 0.0.0.0 --port 8002 --reload --log-level debug
```

**查看前端控制台:**
按F12打开开发者工具，查看Console和Network标签页。

## 贡献指南

1. Fork项目
2. 创建feature分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 创建Pull Request

## 许可证

本项目仅供学习和研究使用。

## 联系方式

如有问题，请提交Issue或联系项目维护者。