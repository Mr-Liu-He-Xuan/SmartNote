<template>
  <div class="dual-pane-editor">
    <!-- 顶部工具栏 -->
    <div class="editor-header">
      <div class="filename-section">
        <el-input
          v-model="filename"
          size="small"
          placeholder="未命名笔记"
          @blur="handleFilenameChange"
          style="width: 300px; margin-right: 20px;"
        />
        <el-button @click="goBack" size="small">返回上传页</el-button>
      </div>
      <div class="header-actions">
        <el-select v-model="exportFormat" size="small" style="margin-right: 10px;">
          <el-option label="Markdown" value="markdown"></el-option>
          <el-option label="Word" value="docx"></el-option>
          <el-option label="PDF" value="pdf"></el-option>
        </el-select>
        <el-button type="primary" @click="handleExport" size="small" :loading="exporting">
          {{ exporting ? '导出中...' : '导出' }}
        </el-button>
      </div>
    </div>

    <!-- 自动保存提示 -->
    <div v-if="showAutoSave" class="auto-save-notification">
      <el-alert type="success" :closable="false" show-icon>
        已自动保存
      </el-alert>
    </div>

    <!-- 错误提示 -->
    <ErrorMessage
      v-model="showError"
      :message="errorMessage"
      @close="handleErrorClose"
    />

    <!-- 双栏编辑器容器 -->
    <div class="dual-pane-container">
      <!-- 左侧：生成的笔记（可编辑） -->
      <div class="note-pane">
        <div class="pane-header">
          <h3>📝 智能笔记</h3>
          <el-tag type="success" size="small">可编辑</el-tag>
        </div>
        <div ref="editorContainer" class="ueditor-container"></div>
      </div>

      <!-- 分割线 -->
      <div class="divider">
        <el-divider direction="vertical"></el-divider>
      </div>

      <!-- 右侧：原文件内容（只读） -->
      <div class="original-pane">
        <div class="pane-header">
          <h3>📄 原始内容</h3>
          <el-tag type="info" size="small">只读</el-tag>
        </div>
        <div class="original-content">
          <pre>{{ parsedText }}</pre>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import dbManager from '@/utils/indexedDB'
import { ElMessage } from 'element-plus'
import { marked } from 'marked'
import ErrorMessage from '@/components/ErrorMessage.vue'
import request from '@/api/request'

// 路由和状态
const router = useRouter()
const route = useRoute()
const editorContainer = ref(null)
const ueditorInstance = ref(null)
const filename = ref('')
const parsedText = ref('')
const exportFormat = ref('markdown')
const exporting = ref(false)
const showAutoSave = ref(false)
const showError = ref(false)
const errorMessage = ref('')
let autoSaveTimer = null

// 初始化UEditor Plus
const initUEditor = async () => {
  try {
    // 动态加载UEditor Plus
    const UEditorPlus = await import('ueditor-plus')

    // 初始化编辑器
    ueditorInstance.value = new UEditorPlus.Editor({
      container: editorContainer.value,
      initialContent: '',
      autoHeightEnabled: true,
      wordCount: false,
      elementPathEnabled: false,
      // 禁用不必要的工具栏按钮，保持简洁
      toolbars: [
        ['bold', 'italic', 'underline', 'strikethrough'],
        ['header', 'fontfamily', 'fontsize'],
        ['list-ul', 'list-ol', 'blockquote'],
        ['link', 'image', 'table'],
        ['code', 'codeblock'],
        ['undo', 'redo']
      ]
    })

    ueditorInstance.value.ready(() => {
      // 设置初始内容
      let initialContent = ''

      // 如果路由中有fileId参数，调用后端API获取Qwen-Long生成的Markdown内容
      if (route.query.fileId) {
        // 调用后端/generate接口获取生成的Markdown
        const fileId = route.query.fileId
        const fileType = route.query.fileType
        const filename = route.query.filename ? decodeURIComponent(route.query.filename) : '未命名笔记'

        // 调用generate API
        callGenerateAPI(fileId, fileType, filename).then(markdown => {
          if (markdown) {
            ueditorInstance.value.setContent(markdown)
            // 更新原始内容显示（可选）
            parsedText.value = '文件已通过Qwen-Long处理，显示生成的智能笔记。'
          }
        }).catch(error => {
          console.error('Failed to generate markdown:', error)
          ElMessage.error('生成智能笔记失败: ' + error.message)
          // 使用默认内容
          initialContent = '# 请在此处编辑您的学习笔记\n\n## 核心要点\n\n- \n\n## 详细内容\n\n'
          ueditorInstance.value.setContent(initialContent)
        })
      } else if (route.query.markdown) {
        // 如果路由中有markdown参数，直接使用
        initialContent = decodeURIComponent(route.query.markdown)
      } else if (parsedText.value) {
        // 否则根据解析的文本生成初始内容
        initialContent = generateMarkdownContent(parsedText.value)
      } else {
        // 默认内容
        initialContent = '# 请在此处编辑您的学习笔记\n\n## 核心要点\n\n- \n\n## 详细内容\n\n'
      }

      ueditorInstance.value.setContent(initialContent)
      filename.value = route.query.filename ? decodeURIComponent(route.query.filename) : '未命名笔记'

      // 监听内容变化，设置自动保存
      ueditorInstance.value.on('contentChange', debounce(handleContentChange, 2000))

      // 设置文档标题
      if (filename.value && filename.value !== '未命名笔记') {
        document.title = `${filename.value} - 智能学习笔记`
      }
    })
  } catch (error) {
    console.error('UEditor Plus加载失败:', error)
    // 回退到简单的textarea编辑器
    fallbackToTextarea()
  }
}

// 回退到简单文本区域
const fallbackToTextarea = () => {
  const textarea = document.createElement('textarea')
  textarea.style.width = '100%'
  textarea.style.height = '100%'
  textarea.style.minHeight = '400px'
  textarea.style.padding = '12px'
  textarea.style.border = '1px solid #ddd'
  textarea.style.borderRadius = '4px'
  textarea.style.fontFamily = 'monospace'
  textarea.placeholder = 'UEditor Plus加载失败，请在此处编辑Markdown内容...'

  if (editorContainer.value) {
    editorContainer.value.innerHTML = ''
    editorContainer.value.appendChild(textarea)
  }

  // 简单的内容变更监听
  textarea.addEventListener('input', debounce(() => {
    handleContentChange()
  }, 2000))

  // 设置初始内容
  if (parsedText.value) {
    textarea.value = generateMarkdownContent(parsedText.value)
  }
}

// 生成初始Markdown内容
const generateMarkdownContent = (text) => {
  if (!text || !text.trim()) {
    return '# 请在此处编辑您的学习笔记\n\n## 核心要点\n\n- \n\n## 详细内容\n\n'
  }

  // 更智能的文本转Markdown逻辑
  const lines = text.split('\n').filter(line => line.trim())
  if (lines.length === 0) {
    return '# 学习笔记\n\n请输入内容...'
  }

  let markdown = ''

  // 尝试识别标题
  const firstLine = lines[0].trim()
  if (firstLine.length <= 50 && !firstLine.includes('.') && !firstLine.match(/^\d/)) {
    markdown += `# ${firstLine}\n\n`
    lines.shift()
  } else {
    markdown += '# 学习笔记\n\n'
  }

  // 分析剩余内容
  const keyPoints = []
  const details = []

  lines.forEach(line => {
    const trimmed = line.trim()
    if (!trimmed) return

    // 识别可能是要点的内容
    if (trimmed.length <= 80 &&
        (trimmed.startsWith('- ') ||
         trimmed.match(/^[•●◦]/) ||
         trimmed.match(/^[0-9]+\./) ||
         trimmed.includes('：') ||
         trimmed.includes(':'))) {
      keyPoints.push(trimmed)
    } else {
      details.push(trimmed)
    }
  })

  // 添加核心要点
  if (keyPoints.length > 0) {
    markdown += '## 核心要点\n\n'
    keyPoints.forEach(point => {
      if (point.startsWith('- ')) {
        markdown += `${point}\n`
      } else if (point.match(/^[0-9]+\./)) {
        markdown += `- ${point}\n`
      } else {
        markdown += `- ${point}\n`
      }
    })
    markdown += '\n'
  }

  // 添加详细内容
  if (details.length > 0) {
    markdown += '## 详细内容\n\n'
    details.forEach(detail => {
      markdown += `${detail}\n\n`
    })
  }

  return markdown
}

// 处理内容变化（自动保存）
const handleContentChange = async () => {
  let content = ''

  // 获取编辑器内容
  if (ueditorInstance.value && typeof ueditorInstance.value.getContent === 'function') {
    content = ueditorInstance.value.getContent()
  } else if (editorContainer.value) {
    // 回退到textarea的情况
    const textarea = editorContainer.value.querySelector('textarea')
    if (textarea) {
      content = textarea.value
    }
  }

  if (!content) return

  const noteData = {
    id: route.query.noteId || Date.now().toString(), // 使用noteId或时间戳作为ID
    filename: filename.value || '未命名笔记',
    originalText: parsedText.value,
    markdownContent: content,
    updatedAt: new Date().toISOString()
  }

  try {
    await dbManager.saveNote(noteData)
    showAutoSave.value = true
    setTimeout(() => {
      showAutoSave.value = false
    }, 2000)

    // 更新路由参数，便于刷新后恢复
    if (!route.query.noteId) {
      router.replace({
        query: {
          ...route.query,
          noteId: noteData.id,
          markdown: encodeURIComponent(content),
          filename: encodeURIComponent(filename.value)
        }
      })
    }
  } catch (error) {
    console.error('自动保存失败:', error)
    errorMessage.value = '自动保存失败，请检查浏览器设置'
    showError.value = true
    ElMessage.error('自动保存失败，请检查浏览器设置')
  }
}

// 防抖函数
const debounce = (func, wait) => {
  let timeout
  return function executedFunction(...args) {
    const later = () => {
      clearTimeout(timeout)
      func(...args)
    }
    clearTimeout(timeout)
    timeout = setTimeout(later, wait)
  }
}

// 调用后端生成API
const callGenerateAPI = async (fileId, fileType, filename) => {
  try {
    const response = await request.post('/generate', {
      file_info: {
        filename: filename,
        file_type: fileType,
        size: 0 // 大小未知，可以省略
      },
      file_id: fileId
    })

    if (response && response.markdown) {
      return response.markdown
    } else {
      throw new Error('API返回无效的笔记内容')
    }
  } catch (error) {
    console.error('Generate API failed:', error)
    throw error
  }
}

// 导出功能
const handleExport = async () => {
  if (!ueditorInstance.value && !editorContainer.value) {
    ElMessage.warning('编辑器未初始化，请稍后重试')
    return
  }

  let content = ''
  if (ueditorInstance.value && typeof ueditorInstance.value.getContent === 'function') {
    content = ueditorInstance.value.getContent()
  } else {
    const textarea = editorContainer.value.querySelector('textarea')
    if (textarea) {
      content = textarea.value
    }
  }

  if (!content.trim()) {
    ElMessage.warning('笔记内容为空，无法导出')
    return
  }

  exporting.value = true

  try {
    // 如果是markdown格式，直接下载
    if (exportFormat.value === 'markdown') {
      downloadMarkdown(content)
    } else {
      // 调用后端API进行格式转换
      await callExportAPI(content, exportFormat.value)
    }
  } catch (error) {
    console.error('导出失败:', error)
    errorMessage.value = `导出失败: ${error.message || '未知错误'}`
    showError.value = true
    ElMessage.error(`导出失败: ${error.message || '未知错误'}`)
  } finally {
    exporting.value = false
  }
}

// 下载Markdown文件
const downloadMarkdown = (content) => {
  const blob = new Blob([content], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${filename.value || '学习笔记'}.md`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
  ElMessage.success('Markdown文件已下载')
}

// 调用后端导出API
const callExportAPI = async (content, format) => {
  try {
    const response = await request.post('/export', {
      format: format,
      markdown: content
    })

    if (response && response.download_url) {
      // 触发文件下载
      const downloadUrl = `/api${response.download_url}`
      const a = document.createElement('a')
      a.href = downloadUrl
      a.download = `${filename.value || '学习笔记'}.${format === 'docx' ? 'docx' : 'pdf'}`
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      ElMessage.success(`${format.toUpperCase()}文件已开始下载`)
    } else {
      throw new Error('导出API返回无效的下载链接')
    }
  } catch (error) {
    // 如果后端API不可用，提供客户端导出方案
    if (format === 'pdf') {
      await exportClientSidePDF(content)
    } else if (format === 'docx') {
      ElMessage.warning('Word导出需要后端支持，请先实现后端导出功能')
    }
  }
}

// 客户端PDF导出（备用方案）
const exportClientSidePDF = async (content) => {
  try {
    // 动态导入html2pdf
    const html2pdf = await import('html2pdf.js')

    // 创建临时div用于渲染Markdown
    const tempDiv = document.createElement('div')
    tempDiv.style.padding = '20px'
    tempDiv.innerHTML = marked(content) // 需要marked库来渲染Markdown

    document.body.appendChild(tempDiv)

    await html2pdf.default(tempDiv, {
      margin: 10,
      filename: `${filename.value || '学习笔记'}.pdf`,
      image: { type: 'jpeg', quality: 0.98 },
      html2canvas: { scale: 2 },
      jsPDF: { unit: 'mm', format: 'a4', orientation: 'portrait' }
    })

    document.body.removeChild(tempDiv)
    ElMessage.success('PDF文件已下载')
  } catch (error) {
    console.warn('客户端PDF导出失败:', error)
    ElMessage.warning('PDF导出需要后端支持，请先实现后端导出功能')
  }
}

// 处理文件名变更
const handleFilenameChange = async () => {
  if (!filename.value.trim()) {
    filename.value = '未命名笔记'
  }

  // 更新文档标题
  document.title = `${filename.value} - 智能学习笔记`

  // 触发一次保存以更新文件名
  await handleContentChange()
}

// 返回上传页
const goBack = () => {
  router.push('/')
}

// 处理错误关闭
const handleErrorClose = () => {
  errorMessage.value = ''
  showError.value = false
}

// 处理键盘快捷键
const handleKeydown = (event) => {
  // Ctrl/Cmd + S 保存
  if ((event.ctrlKey || event.metaKey) && event.key === 's') {
    event.preventDefault()
    handleContentChange()
    ElMessage.success('已手动保存')
  }
  // Ctrl/Cmd + E 导出
  if ((event.ctrlKey || event.metaKey) && event.key === 'e') {
    event.preventDefault()
    handleExport()
  }
}

// 页面加载时初始化
onMounted(async () => {
  try {
    await dbManager.init()

    // 优先从IndexedDB恢复已保存的笔记
    if (route.query.noteId) {
      try {
        const savedNote = await dbManager.getNote(route.query.noteId)
        if (savedNote) {
          parsedText.value = savedNote.originalText || ''
          filename.value = savedNote.filename || '未命名笔记'
          // 内容将在UEditor初始化时设置
        } else {
          // 如果IndexedDB中没有找到，尝试从路由参数恢复
          restoreFromRouteParams()
        }
      } catch (error) {
        console.warn('从IndexedDB恢复笔记失败:', error)
        restoreFromRouteParams()
      }
    } else {
      // 没有noteId，直接从路由参数恢复
      restoreFromRouteParams()
    }

    // 初始化UEditor
    await initUEditor()

    // 添加全局键盘事件监听
    document.addEventListener('keydown', handleKeydown)
  } catch (error) {
    console.error('初始化失败:', error)
    errorMessage.value = '编辑器初始化失败'
    showError.value = true
    ElMessage.error('编辑器初始化失败')
  }
})

// 从路由参数恢复数据
const restoreFromRouteParams = () => {
  if (route.query.text) {
    parsedText.value = decodeURIComponent(route.query.text)
  }
  if (route.query.filename) {
    filename.value = decodeURIComponent(route.query.filename)
  }
}

// 组件卸载前清理
onBeforeUnmount(() => {
  if (autoSaveTimer) {
    clearTimeout(autoSaveTimer)
  }
  if (ueditorInstance.value && ueditorInstance.value.off) {
    ueditorInstance.value.off('contentChange')
  }
  // 移除全局事件监听
  document.removeEventListener('keydown', handleKeydown)
})
</script>

<style scoped>
.dual-pane-editor {
  height: 100vh;
  display: flex;
  flex-direction: column;
  background-color: var(--background-color);
}

.editor-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: var(--space-xl);
  background-color: var(--card-background);
  border-bottom: 1px solid var(--border-color-light);
  flex-wrap: wrap;
  gap: var(--space-m);
  transition: all 0.3s ease;
}

.editor-header:hover {
  box-shadow: var(--shadow-hover);
}

.filename-section {
  display: flex;
  align-items: center;
  gap: var(--space-m);
  min-width: 200px;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: var(--space-s);
}

.auto-save-notification {
  padding: var(--space-s) var(--space-xl);
  background-color: var(--card-background);
  animation: fadeInUp 0.3s ease;
}

@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

/* Reduced motion support */
@media (prefers-reduced-motion: reduce) {
  .auto-save-notification {
    animation: none !important;
  }
}

.dual-pane-container {
  display: flex;
  flex: 1;
  overflow: hidden;
}

.note-pane {
  flex: 1;
  display: flex;
  flex-direction: column;
  border-right: 1px solid var(--border-color-light);
  background-color: var(--card-background);
}

.original-pane {
  flex: 1;
  display: flex;
  flex-direction: column;
  background-color: var(--card-background-light);
}

.pane-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: var(--space-m) var(--space-xl);
  border-bottom: 1px solid var(--border-color-light);
  background-color: var(--card-background);
}

.pane-header h3 {
  margin: 0;
  font-size: var(--font-size-l);
  font-weight: 600;
  color: var(--text-primary);
}

.ueditor-container {
  flex: 1;
  padding: var(--space-xl);
  overflow: auto;
}

.original-content {
  flex: 1;
  padding: var(--space-xl);
  overflow: auto;
  background-color: var(--card-background-light);
}

.original-content pre {
  white-space: pre-wrap;
  word-wrap: break-word;
  margin: 0;
  font-family: 'Courier New', monospace;
  font-size: 14px;
  line-height: 1.6;
  color: var(--text-secondary);
}

.divider {
  width: 1px;
  background-color: var(--border-color-light);
  display: flex;
  align-items: center;
  justify-content: center;
}

/* Button press effects */
.el-button {
  transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
}

.el-button:active {
  transform: scale(0.98);
  box-shadow: var(--shadow-hover);
}

/* 响应式布局 */
@media (max-width: 768px) {
  .editor-header {
    padding: var(--space-m);
    flex-direction: column;
    align-items: stretch;
  }

  .filename-section,
  .header-actions {
    width: 100%;
    justify-content: space-between;
  }

  .filename-section .el-input {
    width: calc(100% - 120px) !important;
  }

  .dual-pane-container {
    flex-direction: column;
  }

  .note-pane {
    border-right: none;
    border-bottom: 1px solid var(--border-color-light);
  }

  .divider {
    width: 100%;
    height: 1px;
    flex-direction: row;
  }

  .ueditor-container,
  .original-content {
    padding: var(--space-m);
  }
}

@media (max-width: 480px) {
  .filename-section .el-input {
    width: calc(100% - 100px) !important;
  }

  .auto-save-notification {
    padding: var(--space-xs) var(--space-m);
  }
}
</style>