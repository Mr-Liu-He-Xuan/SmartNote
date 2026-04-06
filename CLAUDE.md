# 智能学习笔记生成系统

## 项目概述

基于 通义千问（Qwen）大模型的学习笔记工具。导入 PDF/Word/PPT/图片，生成结构化笔记，支持编辑与导出 Markdown/Word/PDF。无需登录，数据存浏览器本地。

## 技术栈

| 层级  | 技术                                             |
| :-- | :--------------------------------------------- |
| 前端  | Vue 3 + UEditor Plus + IndexedDB               |
| 后端  | FastAPI + 通义千问（Qwen）API (qwen-max)        |
| 解析  | python-pptx / python-docx / PyPDF2 / PaddleOCR |
| 导出  | python-docx / WeasyPrint                       |

## UI 设计

### 页面流程
上传页 → 双栏编辑页 → 导出

### 动画与交互体验
- **页面过渡**：页面间切换使用流畅的滑动动画
- **加载状态**：骨架屏带有流光动画效果，提升等待体验
- **微交互**：按钮点击、卡片悬停、拖拽区域均有精细反馈动画
- **错误处理**：错误提示带有抖动动画，成功操作有淡入确认效果
- **无障碍支持**：所有动画尊重系统 `prefers-reduced-motion` 设置

### 上传页（HomeView）
- 中央大文件上传区域（拖拽+点击）
- 支持的格式标签：PDF Word PPT 图片
- 拖拽文件时上传区域有脉冲动画反馈
- 上传后显示文件名和解析进度（带动画效果）

### 编辑页（DualPaneEditorView）
- 左侧：智能生成的笔记（UEditor Plus 编辑器，可编辑）
- 右侧：原始文件内容（只读显示，便于参考）
- 顶部：文件名 + 导出按钮（悬停有阴影效果）
- 自动保存提示（平滑淡入动画）
- 响应式设计：移动端自动切换为上下布局

### 关键交互
- 上传成功自动跳转编辑器（带页面过渡动画）
- 编辑器修改后2秒自动保存（成功提示带动画）
- 导出时选择格式并保存，显示下载进度
- 所有交互元素均有即时视觉反馈


## 开发规范
- 前端：Composition API，组件大驼峰，函数小驼峰
- 后端：RESTful API，函数小写下划线，Pydantic 校验

## 服务管理指南

### 后端服务关闭
当使用以下命令启动后端服务时：
```bash
# 开发模式
uvicorn app.main:app --host 0.0.0.0 --port 8002 --reload

# 或使用启动脚本
python run_server.py
```

**关闭方法**：
- 在终端中按 `Ctrl+C` 终止进程
- 如果进程在后台运行，使用 `ps aux | grep uvicorn` 找到进程ID，然后 `kill -9 <PID>`

### 前端服务关闭
当使用以下命令启动前端服务时：
```bash
# 开发模式
npm run dev
```

**关闭方法**：
- 在终端中按 `Ctrl+C` 终止进程
- 如果进程在后台运行，使用 `ps aux | grep vite` 找到进程ID，然后 `kill -9 <PID>`

### 自动清理建议
- 定期检查并清理 `server/app/temp/` 目录中的临时文件

### 字符编码支持
- **已完成修复**：所有后端Python文件均已添加UTF-8编码声明（`# -*- coding: utf-8 -*-`）
- **API响应**：所有JSON响应均设置正确的charset=utf-8头
- **错误处理**：统一错误处理器（ErrorClassifier）安全处理所有Unicode字符
- **文件操作**：所有文件读写操作显式指定encoding='utf-8'参数

### API调用链路
- **强制真实API调用**：移除了所有模拟/回退逻辑，系统强制使用配置的QWEN_API_KEY调用通义千问大模型 (qwen-max)
- **详细日志记录**：后端日志显示完整的API调用信息，包括请求URL、响应状态码和响应时间
- **环境配置**：.env文件必须位于server/目录，包含有效的QWEN_API_KEY
- **错误处理**：API key未配置或API调用失败时返回明确的错误信息

## 前端目录结构（client）
```
client/ # 前端项目根目录 
├── src/ # 源代码目录 
│ ├── components/ # 公共组件目录
│ │ ├── FileUploader.vue # 文件上传组件（含动画交互）
│ │ ├── SkeletonLoader.vue # 骨架屏加载组件（含流光动画）
│ │ ├── ErrorMessage.vue # 错误提示组件（含动画效果）
│ │ └── EmptyState.vue # 空状态组件
│ ├── views/ # 页面视图目录 
│ │ ├── HomeView.vue # 首页（上传入口，含微交互）
│ │ ├── DualPaneEditorView.vue # 双栏编辑器页面（左侧可编辑笔记，右侧原始内容参考）
│ │ └── NotesListView.vue # 笔记列表页面
│ ├── utils/ # 工具函数目录 
│ │ └── indexedDB.js # IndexedDB 封装（本地存储）
│ ├── api/ # 接口封装目录 
│ │ └── request.js # Axios 请求封装
│ ├── styles/ # 样式目录
│ ├── App.vue # 根组件（含页面过渡动画）
│ └── main.js # 入口文件 
├── index.html # HTML 模板
├── vite.config.js # Vite 配置 
├── package.json # 依赖配置
├── package-lock.json # 依赖锁定文件
└── node_modules/ # Node.js 依赖目录
```

## 后端目录结构（server）
```
server/ # 后端项目根目录 
├── app/ # 应用代码目录  
│ ├── routers/ # API 路由目录   
│ │ ├── upload.py # 上传解析路由   
│ │ ├── generate.py # 笔记生成路由   
│ │ └── export.py # 导出文件路由 
│ ├── services/ # 业务逻辑目录 
│ │ ├── parser.py # 文档解析服务 
│ │ ├── generator.py # 通义千问（Qwen）生成服务 (qwen-max)
│ │ ├── exporter.py # 格式导出服务 
│ │ └── task_manager.py # 异步任务管理服务
│ ├── utils/ # 工具函数目录 
│ │ ├── file_handler.py # 文件处理工具 
│ │ └── error_handler.py # 统一错误处理工具
│ ├── config.py # 配置文件（配置大模型 API Key 等）
│ ├── main.py # FastAPI 入口文件 
│ ├── middleware.py # 中间件文件（CORS、日志等）
│ ├── schemas.py # Pydantic 数据模型定义
│ └── temp/ # 临时文件目录（自动生成，用于文件处理）
├── requirements.txt # Python 依赖列表 
├── run_server.py # 服务器启动脚本
├── .env # 环境变量配置文件（包含 QWEN_API_KEY）
└── .env.example # 环境变量示例文件
```

## API 接口

| 序号  | 接口                | 详细简介         | 实现文件                           |
| :-- | :---------------- | :----------- | :----------------------------- |
| 1   | POST /parse       | ![[解析API接口]] | upload.py, parser.py           |
| 2   | POST /generate    | ![[生成API接口]]（强制真实API调用，无模拟数据，使用 qwen-max 模型） | generate.py, generator.py      |
| 3   | POST /export      | ![[导出API接口]] | export.py, exporter.py         |
| 4   | POST /generate-batch | ![[批量生成API接口]]（SSE流式响应，实时进度推送） | generate_batch.py, generator.py |

## 项目根目录结构
```
SmartNote/ # 项目根目录
├── client/ # 前端项目目录
├── server/ # 后端项目目录
├── CLAUDE.md # Claude Code 项目指令文件
├── README.md # 项目说明文档
└── .gitignore # Git 忽略文件
```