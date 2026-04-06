<template>
  <div class="file-uploader">
    <!-- 文件上传区域 -->
    <el-card class="upload-card" shadow="hover">
      <el-upload
        ref="uploadRef"
        :auto-upload="false"
        :show-file-list="false"
        :on-change="handleFileChange"
        :on-exceed="handleExceed"
        :accept="acceptTypes"
        drag
        action=""
        :disabled="uploading"
      >
        <el-icon class="el-icon--upload" :class="{ 'upload-icon-disabled': uploading }">
          <upload-filled />
        </el-icon>
        <div class="el-upload__text" :class="{ 'upload-text-disabled': uploading }">
          <template v-if="!uploading">
            将文件拖到此处，或<em>点击上传</em>
          </template>
          <template v-else>
            <el-icon class="is-loading"><loading /></el-icon>
            正在解析文件...
          </template>
        </div>
        <template #tip>
          <div class="el-upload__tip">
            <div class="format-support">
              <span class="format-badge pdf">PDF</span>
              <span class="format-badge docx">DOCX</span>
              <span class="format-badge image">图片</span>
            </div>
            <div class="size-limit">最大文件大小：15MB</div>
          </div>
        </template>
      </el-upload>

      <!-- 文件信息显示 -->
      <div v-if="selectedFile" class="file-info">
        <el-tag size="small" :type="getFileTypeTagType(selectedFile.type)" closable @close="clearFile">
          {{ selectedFile.name }} ({{ formatFileSize(selectedFile.size) }})
        </el-tag>
      </div>

      <!-- 开始解析按钮 -->
      <el-button
        v-if="selectedFile && !uploading"
        type="primary"
        @click="handleUpload"
        class="upload-button"
        :disabled="!selectedFile"
      >
        开始上传
      </el-button>
    </el-card>

    <!-- Loading 状态 -->
    <el-card v-if="uploading" class="loading-card" shadow="never">
      <div class="loading-content">
        <el-progress :percentage="progress" :stroke-width="6" :show-text="false" />
        <div class="progress-info">
          <span class="progress-stage">{{ getStageDescription(processingStage) }}</span>
          <span v-if="estimatedTimeLeft" class="progress-time">预计剩余: {{ estimatedTimeLeft }}</span>
        </div>
        <p class="loading-text">{{ currentStep }}</p>
        <el-button
          size="small"
          @click="handleCancelOperation"
          class="cancel-button"
        >
          <el-icon><close /></el-icon>
          取消{{ getStageDescription(processingStage) }}
        </el-button>
      </div>
    </el-card>

    <!-- 错误提示 -->
    <ErrorMessage
      v-model="showError"
      :message="errorMessage"
      @close="handleErrorClose"
    />

    <!-- 骨架屏加载状态 -->
    <SkeletonLoader :loading="showSkeleton" :rows="10" v-if="showSkeleton" />

      </div>
</template>

<script setup>
import { ref, computed, onUnmounted } from 'vue'
import { UploadFilled, Loading, Close } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import request from '@/api/request'
import { generateBatchWithProgress } from '@/api/batchGenerate'
import { ElMessage, ElMessageBox, ElLoading } from 'element-plus'
import ErrorMessage from '@/components/ErrorMessage.vue'
import SkeletonLoader from '@/components/SkeletonLoader.vue'

const router = useRouter()
const uploadRef = ref(null)
const selectedFile = ref(null)
const uploading = ref(false)
const parseResult = ref(null)
const errorMessage = ref('')
const showError = ref(false)
const showSkeleton = ref(false)
const progress = ref(0)
const currentStep = ref('准备解析...')
const currentTaskId = ref(null)
const pollInterval = ref(null)
const loadingInstance = ref(null)
const startTime = ref(null)
const estimatedTimeLeft = ref(null)
const processingStage = ref('upload') // upload, parse, generate, complete
const batchCancelFunction = ref(null) // 用于存储批量生成的取消函数

// 支持的文件类型
const acceptTypes = '.pdf,.docx,.png,.jpg,.jpeg,.bmp,.gif,.tiff,.webp'

// 文件类型映射
const fileTypeMap = {
  pdf: 'PDF文档',
  docx: 'Word文档',
  pptx: 'PPT演示文稿',
  ppt: 'PPT演示文稿',
  image: '图片文件'
}

// 获取文件类型名称
const getFileTypeName = (fileType) => {
  return fileTypeMap[fileType] || '未知格式'
}

// 获取文件类型标签样式
const getFileTypeTagType = (mimeType) => {
  if (mimeType.includes('pdf')) return 'danger'
  if (mimeType.includes('word') || mimeType.includes('document')) return 'success'
  if (mimeType.includes('presentation')) return 'warning'
  if (mimeType.includes('image')) return 'info'
  return 'primary'
}

// 格式化文件大小
const formatFileSize = (bytes) => {
  if (bytes === 0) return '0 Bytes'
  const k = 1024
  const sizes = ['Bytes', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
}

// 解析统计信息
const parseStats = computed(() => {
  return parseResult.value?.parse_stats || {
    file_size: selectedFile.value?.size || 0,
    char_count: 0,
    has_content: false
  }
})

// 处理文件选择
const handleFileChange = (file) => {
  // 验证文件类型
  const validTypes = [
    'application/pdf',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'application/msword',
    'image/png',
    'image/jpeg',
    'image/jpg',
    'image/bmp',
    'image/gif',
    'image/tiff',
    'image/webp'
  ]

  if (!validTypes.includes(file.raw.type)) {
    errorMessage.value = '不支持的文件格式。系统当前仅支持Word(.docx)、PDF和图片格式。'
    showError.value = true
    uploadRef.value.clearFiles()
    selectedFile.value = null
    return
  }

  // 验证文件大小（前端验证，后端也会验证）
  if (file.raw.size > 15 * 1024 * 1024) {
    errorMessage.value = '文件大小超过 50MB 限制。'
    showError.value = true
    uploadRef.value.clearFiles()
    selectedFile.value = null
    return
  }

  // 对于较大的PPT文件，给出友好提示
  if (file.raw.type.includes('presentation') && file.raw.size > 3 * 1024 * 1024) {
    ElMessage.warning({
      message: `检测到较大的PPT文件（${formatFileSize(file.raw.size)}），建议拆分为多个小文件以获得更好的处理效果和稳定性。`,
      duration: 5000
    })
  }

  selectedFile.value = file.raw
  errorMessage.value = ''
  showError.value = false
}

// 处理文件数量超出
const handleExceed = () => {
  ElMessage.warning('只能上传一个文件')
}

// 清除选中的文件
// 处理错误关闭
const handleErrorClose = () => {
  errorMessage.value = ''
  showError.value = false
}

const clearFile = () => {
  uploadRef.value.clearFiles()
  selectedFile.value = null
  errorMessage.value = ''
  showError.value = false
}

// 清除解析结果
const clearResult = () => {
  parseResult.value = null
  clearFile()
  stopPolling()
}

// 简化的预估剩余时间计算
const calculateEstimatedTimeLeft = (currentProgress) => {
  if (currentProgress <= 0) return null;

  // 简单的线性估算：剩余百分比 * 0.5秒
  const remainingSeconds = Math.max(1, Math.floor((100 - currentProgress) * 0.5));

  if (remainingSeconds > 60) {
    const minutes = Math.floor(remainingSeconds / 60);
    const seconds = remainingSeconds % 60;
    return `${minutes}分${seconds}秒`;
  } else if (remainingSeconds > 5) {
    return `${remainingSeconds}秒`;
  } else if (remainingSeconds > 0) {
    return '几秒钟';
  } else {
    return '即将完成';
  }
}

// 格式化阶段描述
const getStageDescription = (stage) => {
  const descriptions = {
    upload: '上传文件',
    parse: '解析文档',
    generate: '生成笔记',
    complete: '处理完成'
  }
  return descriptions[stage] || '处理中'
}

// 处理取消操作
const handleCancelOperation = async () => {
  // 显示确认对话框
  try {
    await ElMessageBox.confirm(
      `确定要取消${getStageDescription(processingStage.value)}吗？此操作将中断当前处理流程。`,
      '确认取消操作',
      {
        confirmButtonText: '立即取消',
        cancelButtonText: '继续处理',
        type: 'warning',
        closeOnClickModal: false,
        closeOnPressEscape: false
      }
    )

    // 用户确认取消
    uploading.value = false
    showSkeleton.value = false

    // 如果有任务ID，尝试通知后端取消任务
    if (currentTaskId.value) {
      try {
        await request.delete(`/tasks/${currentTaskId.value}`)
      } catch (error) {
        console.warn('Failed to cancel backend task:', error)
      }
    }

    // 停止所有前端操作
    stopPolling()

    // 显示取消成功消息
    ElMessage.success({
      message: `${getStageDescription(processingStage.value)}已取消`,
      duration: 2000
    })

  } catch (error) {
    // 用户点击了取消按钮（继续处理）
    console.log('User chose to continue processing')
  }
}

// 停止轮询和清理所有资源
const stopPolling = () => {
  // 停止轮询
  if (pollInterval.value) {
    clearInterval(pollInterval.value)
    pollInterval.value = null
  }

  // 关闭加载指示器
  if (loadingInstance.value) {
    loadingInstance.value.close()
    loadingInstance.value = null
  }

  // 取消批量生成（如果正在进行）
  if (batchCancelFunction.value) {
    try {
      batchCancelFunction.value()
    } catch (error) {
      console.warn('Batch cancel error:', error)
    }
    batchCancelFunction.value = null
  }

  // 重置所有状态
  currentTaskId.value = null
  startTime.value = null
  estimatedTimeLeft.value = null
  processingStage.value = 'upload'
  progress.value = 0
  currentStep.value = '准备解析...'
}

// 分割文本为段落
const splitTextIntoSegments = (text, maxChars = 5000) => {
  const segments = []
  let currentSegment = ''

  // 按段落分割（以换行符为界）
  const paragraphs = text.split('\n\n')

  for (const paragraph of paragraphs) {
    // 如果当前段落加上现有内容不超过限制，添加到当前段落
    if ((currentSegment + '\n\n' + paragraph).length <= maxChars) {
      currentSegment = currentSegment ? currentSegment + '\n\n' + paragraph : paragraph
    } else {
      // 如果当前段落本身就超过限制，进一步按句子分割
      if (paragraph.length > maxChars) {
        // 先保存当前累积的段落
        if (currentSegment) {
          segments.push(currentSegment)
          currentSegment = ''
        }

        // 按句子分割长段落
        const sentences = paragraph.split(/[。！？.!?]+/)
        let sentenceSegment = ''

        for (const sentence of sentences) {
          if ((sentenceSegment + sentence + '。').length <= maxChars) {
            sentenceSegment += sentence + '。'
          } else {
            if (sentenceSegment) {
              segments.push(sentenceSegment)
              sentenceSegment = sentence + '。'
            } else {
              // 单个句子也超过限制，强制分割
              segments.push(sentence.substring(0, maxChars))
            }
          }
        }

        if (sentenceSegment) {
          segments.push(sentenceSegment)
        }
      } else {
        // 保存当前累积的段落，开始新的段落
        if (currentSegment) {
          segments.push(currentSegment)
        }
        currentSegment = paragraph
      }
    }
  }

  // 添加最后一个段落
  if (currentSegment) {
    segments.push(currentSegment)
  }

  return segments
}

// 调用大模型生成智能笔记（支持批量）
const generateSmartNote = async (text, file_type, parse_stats) => {
  if (!text || !text.trim()) {
    return
  }

  try {
    // 检查解析后的文本大小，决定是否使用批量生成
    const textSize = new Blob([text]).size
    const shouldUseBatch = textSize > 100 * 1024 // 超过100KB使用批量生成

    if (shouldUseBatch) {
      // 使用批量生成
      const segments = splitTextIntoSegments(text)

      if (segments.length <= 1) {
        // 如果分割后只有一段，回退到单次生成
        return await generateSingleNote(text, file_type, parse_stats)
      }

      currentStep.value = `正在批量生成笔记（共${segments.length}段）...`

      // 创建进度通知
      const progressNotification = ElMessage.info({
        message: `正在生成第1/${segments.length}段...`,
        duration: 0, // 持续显示直到手动关闭
        showClose: true
      })

      let finalMarkdown = ''
      let completedSegments = 0

      // 取消函数
      let cancelFunction = null

      try {
        // 更新UI状态为生成阶段
        processingStage.value = 'generate'
        startTime.value = Date.now()
        estimatedTimeLeft.value = null

        // 开始批量生成
        cancelFunction = generateBatchWithProgress(
          { segments, file_type, content_stats: parse_stats },
          (progressData) => {
            // 处理进度更新
            if (progressData.status === 'processing' || progressData.status === 'retrying') {
              currentStep.value = progressData.message
              // 更新进度条
              const currentProgress = Math.floor((progressData.current / segments.length) * 100)
              progress.value = currentProgress
              // 更新预估剩余时间
              const currentTime = Date.now()
              estimatedTimeLeft.value = calculateEstimatedTimeLeft(currentProgress)

              if (progressNotification) {
                progressNotification.close()
              }
              // 使用loading状态而不是message，避免多个弹窗
              currentTaskId.value = 'batch-generate'
            } else if (progressData.status === 'success') {
              completedSegments++
              finalMarkdown += (finalMarkdown ? '\n\n---\n\n' : '') + progressData.markdown
              currentStep.value = `已完成 ${completedSegments}/${segments.length} 段`
              // 更新进度条
              const currentProgress = Math.floor((completedSegments / segments.length) * 100)
              progress.value = currentProgress
              // 更新预估剩余时间
              const currentTime = Date.now()
              estimatedTimeLeft.value = calculateEstimatedTimeLeft(
                currentProgress,
                currentTime,
                'generate',
                selectedFile.value?.size || 0,
                completedSegments,
                segments.length
              )
            } else if (progressData.status === 'error') {
              // 处理单个段落错误
              console.error('段落生成错误:', progressData.message)
              currentStep.value = `第${progressData.current}段失败: ${progressData.message}`
              // 继续处理其他段落，不中断整个流程
            }
          },
          (error) => {
            // 处理整体错误
            console.error('批量生成错误:', error)
            if (progressNotification) {
              progressNotification.close()
            }
            throw error
          },
          (finalResult) => {
            // 处理完成
            if (progressNotification) {
              progressNotification.close()
            }
            parseResult.value.text = finalResult
            currentStep.value = '批量生成完成！'
            progress.value = 100
            estimatedTimeLeft.value = null
            processingStage.value = 'complete'
          }
        )

        // 等待完成（这里需要一个Promise来等待SSE完成）
        // 由于SSE是事件驱动的，我们需要创建一个Promise来包装
        await new Promise((resolve, reject) => {
          const originalCancel = cancelFunction
          cancelFunction = () => {
            originalCancel()
            reject(new Error('用户取消了批量生成'))
          }

          // 设置超时
          const timeout = setTimeout(() => {
            reject(new Error('批量生成超时'))
          }, 300000) // 5分钟超时

          // 监听完成事件（通过闭包变量）
          const checkCompletion = () => {
            if (completedSegments === segments.length) {
              clearTimeout(timeout)
              resolve()
            } else {
              setTimeout(checkCompletion, 100)
            }
          }
          checkCompletion()
        })

      } catch (error) {
        if (cancelFunction) {
          cancelFunction()
        }
        throw error
      }

    } else {
      // 使用单次生成
      return await generateSingleNote(text, file_type, parse_stats)
    }

  } catch (error) {
    console.error('大模型生成失败:', error)
    // 大模型生成失败时显示弹窗提醒，不使用原始解析内容
    currentStep.value = '智能笔记生成失败'

    // 提供具体的错误信息和解决方案
    let errorMsg = '智能笔记生成失败'
    let solution = ''

    if (error.message.includes('输入文本过长') || error.message.includes('字符')) {
      errorMsg = '文档内容过长'
      solution = '建议：分割大文档为多个小文档分别处理，或提取关键章节进行处理。'
    } else if (error.message.includes('API密钥') || error.message.includes('认证') || error.message.includes('401')) {
      errorMsg = 'API认证失败'
      solution = '建议：检查QWEN_API_KEY配置是否正确，或联系系统管理员。'
    } else if (error.message.includes('超时') || error.message.includes('timeout') || error.response?.status === 408) {
      errorMsg = 'API请求超时'
      solution = '建议：检查网络连接，或尝试上传较小的文件。大文件可能需要更长的处理时间。'
    } else if (error.response?.status === 429) {
      errorMsg = 'API调用频率超出限制'
      solution = '建议：稍后重试，或联系系统管理员增加API配额。'
    } else if (error.response?.status >= 500) {
      errorMsg = 'API服务器错误'
      solution = '建议：稍后重试，或联系技术支持。'
    } else if (error.message.includes('空结果') || error.message.includes('empty')) {
      errorMsg = 'API返回空结果'
      solution = '建议：稍后重试，或尝试简化输入内容。'
    } else {
      errorMsg = error.message || '未知错误'
      solution = '建议：稍后重试，或联系技术支持并提供错误详情。'
    }

    // 显示错误弹窗
    ElMessageBox({
      title: '智能笔记生成失败',
      message: `${errorMsg}。${solution}`,
      type: 'error',
      showCancelButton: true,
      confirmButtonText: '重试',
      cancelButtonText: '取消',
      closeOnClickModal: false,
      closeOnPressEscape: false
    }).then(() => {
      // 重试
      retryCurrentOperation()
    }).catch(() => {
      // 取消
      stopPolling()
      uploading.value = false
      showSkeleton.value = false
      parseResult.value = null // 清空解析结果，因为无法生成智能笔记
    })

    // 抛出错误以停止后续流程
    throw error
  }
}

// 单次生成函数
const generateSingleNote = async (text, file_type, parse_stats) => {
  currentStep.value = '正在智能生成笔记...'
  const requestData = {
    file_info: {
      filename: selectedFile.value?.name || 'unknown',
      file_type: file_type,
      size: selectedFile.value?.size || 0
    },
    content_stats: parse_stats
  }
  const response = await request.post('/generate', requestData, {
    timeout: 120000 // 120秒超时，适应大模型生成的较长处理时间
  })
  if (response && response.markdown) {
    // 更新解析结果为大模型生成的Markdown内容
    parseResult.value.text = response.markdown
    currentStep.value = '智能笔记生成完成！'
  } else {
    // 如果响应没有markdown，显示错误并停止流程
    throw new Error('API返回无效的笔记内容')
  }
}

// 轮询任务状态
const pollTaskStatus = async (taskId) => {
  try {
    const response = await request.get(`/tasks/${taskId}`)
    const taskData = response

    // 初始化开始时间
    if (!startTime.value) {
      startTime.value = Date.now()
    }

    // 更新预估剩余时间
    const currentTime = Date.now()
    estimatedTimeLeft.value = calculateEstimatedTimeLeft(taskData.progress || 0)

    if (taskData.status === 'completed') {
      // 任务完成
      progress.value = 100
      processingStage.value = 'generate'
      currentStep.value = '解析完成，正在生成智能笔记...'

      // 先保存原始解析结果
      parseResult.value = { ...taskData.result }

      // 检查解析后的文本大小是否超过100KB (102400字节)
      const extractedTextSize = taskData.result.text ? new Blob([taskData.result.text]).size : 0;
      if (extractedTextSize > 100 * 1024) {
        ElMessage.info({
          message: '大文件将自动分段处理',
          duration: 3000
        });
      }

      // 确保必要的字段存在
      if (!parseResult.value.filename && selectedFile.value) {
        parseResult.value.filename = selectedFile.value.name
      }
      if (!parseResult.value.file_type && taskData.result?.file_type) {
        parseResult.value.file_type = taskData.result.file_type
      }

      // 显示骨架屏准备加载结果
      showSkeleton.value = true

      try {
        // 调用大模型生成智能笔记
        await generateSmartNote(
          taskData.result.text,
          taskData.result.file_type,
          taskData.result.parse_stats
        )

        ElMessage.success({
          message: '文件解析和智能笔记生成成功！',
          duration: 2000
        })
        stopPolling()
        uploading.value = false
        showSkeleton.value = false

        // 确保 parseResult 包含必要的字段
        if (!parseResult.value.filename && selectedFile.value) {
          parseResult.value.filename = selectedFile.value.name
        }
        if (!parseResult.value.file_type && taskData.result?.file_type) {
          parseResult.value.file_type = taskData.result.file_type
        }

        // 文件上传完成后，将文件ID和文件信息传递给编辑页面
        router.push({
          path: '/editor',
          query: {
            filename: encodeURIComponent(parseResult.value.filename),
            fileType: parseResult.value.file_type,
            fileId: parseResult.value.file_id
          }
        })
      } catch (error) {
        // 大模型生成失败已经在generateSmartNote中处理了弹窗
        // 这里只需要清理状态
        stopPolling()
        uploading.value = false
        showSkeleton.value = false
        // 不要跳转到编辑页面，因为没有有效的智能笔记
        return
      }
    } else if (taskData.status === 'cancelled') {
      // 任务已取消
      progress.value = 0
      processingStage.value = 'parse'
      currentStep.value = '任务已取消'

      ElMessage.info({
        message: '任务已成功取消',
        duration: 2000
      })

      stopPolling()
      uploading.value = false
      parseResult.value = null

    } else if (taskData.status === 'failed') {
      // 任务失败
      progress.value = 0
      processingStage.value = 'parse'
      currentStep.value = '解析失败'

      // 防止重复显示错误消息
      if (showError.value) {
        stopPolling()
        uploading.value = false
        return
      }

      // 提供具体的错误解决方案
      let errorMsg = taskData.error || '文件解析失败'
      let solution = ''

      if (errorMsg.includes('加密')) {
        solution = '建议：请提供未加密的PDF文件'
      } else if (errorMsg.includes('大小')) {
        solution = '建议：压缩文件或分割大文件后再上传'
      } else if (errorMsg.includes('格式')) {
        solution = '建议：请确保文件格式正确，支持PDF、Word、PPT、图片'
      } else if (errorMsg.includes('OCR') || errorMsg.includes('图片') || errorMsg.includes('image') || errorMsg.includes('PaddleOCR')) {
        solution = '建议：确保图片清晰且包含可读文字，或尝试提高图片质量。如果图片是纯图或手写内容，可能无法识别。'
      } else if (errorMsg.includes('未检测到') || errorMsg.includes('未找到') || errorMsg.includes('空')) {
        solution = '建议：重新上传包含文字内容的文件，或确保图片中的文字清晰可读。'
      } else {
        solution = '建议：稍后重试，或检查文件是否符合要求'
      }

      errorMessage.value = `${errorMsg}。${solution}`
      showError.value = true

      // 显示带重试按钮的错误弹窗
      ElMessageBox({
        title: '文件解析失败',
        message: `${errorMsg}。${solution}`,
        type: 'error',
        showCancelButton: true,
        confirmButtonText: '重试',
        cancelButtonText: '取消',
        closeOnClickModal: false,
        closeOnPressEscape: false
      }).then(() => {
        // 重试解析
        if (selectedFile.value) {
          handleUpload()
        }
      }).catch(() => {
        // 取消
        stopPolling()
        uploading.value = false
        parseResult.value = null
      })
    } else {
      // 任务进行中
      progress.value = taskData.progress || 0
      currentStep.value = taskData.current_step || '处理中...'
      processingStage.value = 'parse'

      // 更新预估剩余时间
      estimatedTimeLeft.value = calculateEstimatedTimeLeft(progress.value)
    }
  } catch (error) {
    if (error.response?.status === 404) {
      // 任务不存在或已过期
      errorMessage.value = '任务已过期或不存在，请重新上传文件'
      showError.value = true
      ElMessage.error('任务已过期，请重新上传文件')
      stopPolling()
      uploading.value = false
    } else {
      // 其他错误，继续轮询
      console.warn('Polling error:', error)
    }
  }
}

// 处理上传和解析
const handleUpload = async () => {
  if (!selectedFile.value) {
    ElMessage.warning('请选择要解析的文件')
    return
  }

  uploading.value = true
  parseResult.value = null
  errorMessage.value = ''
  showError.value = false
  progress.value = 0
  currentStep.value = '准备上传...'
  currentTaskId.value = null
  startTime.value = Date.now()
  estimatedTimeLeft.value = null
  processingStage.value = 'upload'

  // 显示加载指示器
  loadingInstance.value = ElLoading.service({
    text: '正在上传文件...',
    background: 'rgba(0, 0, 0, 0.7)'
  })

  try {
    const formData = new FormData()
    formData.append('file', selectedFile.value)

    // 调用后端/parse接口（使用新版处理方式）
    const result = await request.post('/parse', formData, {
      headers: {
        'Content-Type': 'multipart/form-data'
      },
      timeout: 300000, // 300秒超时（5分钟），适应PPT转换和大文件处理
      onUploadProgress: (progressEvent) => {
        // 更新上传进度
        if (progressEvent.total > 0) {
          const uploadProgress = Math.floor((progressEvent.loaded / progressEvent.total) * 100)
          progress.value = uploadProgress
          currentStep.value = `正在上传文件... (${uploadProgress}%)`
          processingStage.value = 'upload'

          // 更新预估剩余时间
          const currentTime = Date.now()
          // 简化上传进度的时间估算，只传递必要参数
          estimatedTimeLeft.value = `${Math.max(1, Math.floor((100 - uploadProgress) * 0.5))}秒`
        }
      }
    })

    // 获取任务ID
    const taskId = result.task_id
    if (!taskId) {
      throw new Error('未收到任务ID')
    }

    currentTaskId.value = taskId
    loadingInstance.value.close()
    loadingInstance.value = null

    // 开始轮询任务状态
    pollInterval.value = setInterval(() => {
      pollTaskStatus(taskId)
    }, 1000) // 每秒轮询一次

  } catch (error) {
    // 停止加载指示器
    if (loadingInstance.value) {
      loadingInstance.value.close()
      loadingInstance.value = null
    }

    // 处理不同类型的错误，提供具体解决方案
    let errorMsg = '文件解析启动失败'
    let solution = ''

    if (error.response?.status === 413) {
      errorMsg = '文件大小超过限制（50MB）'
      solution = '建议：压缩文件或分割大文件后再上传'
    } else if (error.response?.status === 400) {
      const errorMessageText = error.message || '文件格式不支持或文件损坏'
      errorMsg = errorMessageText
      if (errorMessageText.includes('加密')) {
        solution = '建议：请提供未加密的PDF文件'
      } else if (errorMessageText.includes('格式')) {
        solution = '建议：请确保文件格式正确，支持PDF、Word、PPT、图片'
      } else if (errorMessageText.includes('图片') || errorMessageText.includes('image')) {
        solution = '建议：确保图片格式正确且未损坏，支持PNG、JPG、JPEG、BMP、GIF、TIFF、WebP格式'
      } else {
        solution = '建议：检查文件是否损坏，或尝试重新保存文件'
      }
    } else if (error.code === 'ECONNABORTED') {
      errorMsg = '请求超时'
      solution = '建议：检查网络连接，或尝试上传较小的文件。对于大文件，系统可能需要更多处理时间。'
    } else if (error.message === 'Network Error' || error.message?.includes('ERR_CONNECTION_RESET')) {
      errorMsg = '服务器连接中断'
      solution = '建议：这通常是因为文件过大导致服务器内存不足。请尝试将大PPT文件拆分为多个小文件（每份不超过3MB）分别上传，或联系管理员增加服务器内存配置。'
    } else if (error.response?.status === 500) {
      errorMsg = '服务器处理错误'
      solution = '建议：稍后重试，或联系技术支持。如果是大文件，请尝试拆分文件后再上传。'
    } else if (error.response?.status === 502 || error.response?.status === 504) {
      errorMsg = '网关错误或超时'
      solution = '建议：服务器处理时间过长。请尝试上传较小的文件，或将大文件拆分为多个部分分别处理。'
    } else {
      errorMsg = error.message || '未知错误'
      solution = '建议：稍后重试，或检查文件是否符合要求。对于大文件（>5MB），建议拆分为小文件处理。'
    }

    errorMessage.value = `${errorMsg}。${solution}`
    showError.value = true

    // 显示带重试按钮的错误弹窗
    ElMessageBox({
      title: '文件上传失败',
      message: `${errorMsg}。${solution}`,
      type: 'error',
      showCancelButton: true,
      confirmButtonText: '重试',
      cancelButtonText: '取消',
      closeOnClickModal: false,
      closeOnPressEscape: false
    }).then(() => {
      // 重试上传
      if (selectedFile.value) {
        handleUpload()
      }
    }).catch(() => {
      // 取消
      uploading.value = false
      parseResult.value = null
      stopPolling()
    })
  }
}

// 重试当前操作
const retryCurrentOperation = () => {
  if (currentTaskId.value) {
    // 如果是解析阶段失败，重新开始轮询
    uploading.value = true
    showError.value = false
    errorMessage.value = ''
    startTime.value = Date.now()
    estimatedTimeLeft.value = null
    processingStage.value = 'parse'

    // 重新开始轮询
    pollInterval.value = setInterval(() => {
      pollTaskStatus(currentTaskId.value)
    }, 1000)
  } else if (selectedFile.value && !parseResult.value) {
    // 如果是上传阶段失败，重新上传
    handleUpload()
  } else if (parseResult.value && parseStats.value.has_content) {
    // 如果是生成阶段失败，重新生成
    uploading.value = true
    showSkeleton.value = true
    progress.value = 0
    currentStep.value = '重新生成智能笔记...'
    startTime.value = Date.now()
    estimatedTimeLeft.value = null
    processingStage.value = 'generate'

    generateSmartNote(
      parseResult.value.text,
      parseResult.value.file_type,
      parseResult.value.parse_stats
    ).catch(() => {
      // 错误已经在generateSmartNote中处理
      uploading.value = false
      showSkeleton.value = false
    })
  }
}

// 组件卸载时清理
onUnmounted(() => {
  stopPolling()
})

// 继续到编辑器
const handleContinueToEditor = () => {
  // 直接跳转到编辑页面，携带文件信息（不再检查是否有有效内容）
  if (parseResult.value) {
    // 跳转到编辑页面，携带文件信息
    router.push({
      path: '/editor',
      query: {
        filename: encodeURIComponent(parseResult.value.filename),
        fileType: parseResult.value.file_type
      }
    })
  } else {
    // 处理失败时显示错误信息
    console.error('parseResult is null or undefined');
    ElMessage.warning('文件处理失败，请查看错误信息并重新上传');
  }
}
</script>

<style scoped>
.file-uploader {
  padding: var(--space-xl);
  max-width: 960px;
  margin: 0 auto;
}

.upload-card {
  border-radius: var(--radius-xl);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  box-shadow: var(--shadow-light);
}

.upload-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-hover);
}

.el-upload {
  width: 100%;
}

.el-upload-dragger {
  width: 100%;
  padding: var(--space-xxl) var(--space-xl);
  border-radius: var(--radius-xl);
  transition: all 0.3s ease;
  border: 2px dashed var(--border-color-light);
}

.el-upload-dragger:hover {
  border-color: var(--primary-color);
  background-color: #f0f9ff;
}

/* 拖拽区域激活状态 */
.el-upload-dragger.is-dragover {
  border-color: var(--primary-color);
  background-color: #ecf5ff;
  animation: pulse 0.5s ease-in-out;
}

.upload-icon-disabled,
.upload-text-disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

/* 格式支持徽章 */
.format-support {
  display: flex;
  gap: 8px;
  margin-bottom: 8px;
  flex-wrap: wrap;
  justify-content: center;
}

.format-badge {
  padding: 2px 8px;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 500;
  color: white;
}

.format-badge.pdf {
  background-color: var(--error-color);
}

.format-badge.docx {
  background-color: var(--success-color);
}

.format-badge.pptx {
  background-color: var(--warning-color);
}

.format-badge.image {
  background-color: var(--primary-color);
}

.size-limit {
  font-size: 13px;
  color: #909399;
  text-align: center;
  margin-top: 4px;
}

.upload-icon-disabled,
.upload-text-disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.file-info {
  margin: var(--space-xl) 0;
  display: flex;
  justify-content: center;
  flex-wrap: wrap;
}

.file-info .el-tag {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
}

.upload-button {
  margin-top: var(--space-xl);
  width: 100%;
  height: 44px;
  font-size: var(--font-size-l);
  font-weight: 500;
  transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
}

.upload-button:active {
  transform: scale(0.98);
  box-shadow: var(--shadow-hover);
}

.loading-card {
  margin-top: var(--space-l);
  padding: var(--space-xxl);
  border-radius: var(--radius-xl);
  background-color: var(--card-background-light);
  box-shadow: var(--shadow-medium);
  animation: fadeInUp 0.3s ease;
}

@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(20px); }
  to { opacity: 1; transform: translateY(0); }
}

.loading-content {
  text-align: center;
}

.progress-info {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin: var(--space-xl) 0 var(--space-s) 0;
  padding: 0 var(--space-m);
}

.progress-stage {
  font-weight: 600;
  color: var(--text-primary);
  font-size: var(--font-size-l);
}

.progress-time {
  color: var(--text-secondary);
  font-size: var(--font-size-m);
  background-color: #f5f5f5;
  padding: 2px 8px;
  border-radius: 4px;
  font-weight: 500;
}

.cancel-button {
  margin-top: 16px;
  background-color: #f5f5f5;
  border-color: #dcdfe6;
  color: #606266;
  padding: 8px 16px;
  transition: all 0.2s ease;
}

.cancel-button:hover {
  background-color: #ebeef5;
  border-color: #c0c4cc;
  transform: translateY(-1px);
}

.loading-text {
  margin: var(--space-s) 0;
  font-weight: 500;
  color: var(--text-primary);
  font-size: var(--font-size-m);
  min-height: 1.5em;
}

.cancel-button {
  margin-top: 16px;
  background-color: #f5f5f5;
  border-color: #dcdfe6;
  color: #606266;
  padding: 8px 16px;
}

.cancel-button:hover {
  background-color: #ebeef5;
  border-color: #c0c4cc;
}

.error-alert {
  margin-top: 24px;
  border-radius: 12px;
}

.parse-result-card {
  margin-top: 32px;
  border-radius: 16px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
  animation: fadeInUp 0.4s ease;
}

@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(20px); }
  to { opacity: 1; transform: translateY(0); }
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}

.header-title {
  font-weight: 600;
  font-size: 18px;
  color: #303133;
}

.result-summary {
  margin-bottom: 28px;
  padding-bottom: 24px;
  border-bottom: 1px solid #ebeef5;
}

.section-title {
  font-size: 18px;
  font-weight: 600;
  margin-bottom: 20px;
  color: #303133;
  display: flex;
  align-items: center;
  gap: 8px;
}

.parsed-text-container {
  background-color: #f8f9fa;
  border-radius: 12px;
  padding: 20px;
  max-height: 450px;
  overflow-y: auto;
  border: 1px solid #ebeef5;
  line-height: 1.6;
}

.parsed-text-container pre {
  white-space: pre-wrap;
  word-wrap: break-word;
  margin: 0;
  font-family: 'Courier New', monospace;
  font-size: 14px;
  line-height: 1.6;
}

.no-content-warning {
  padding: 20px 0;
}

.action-buttons {
  margin-top: 28px;
  display: flex;
  gap: 16px;
  justify-content: center;
  flex-wrap: wrap;
}

.action-buttons .el-button {
  min-width: 120px;
  height: 40px;
}

/* 响应式设计 */
@media (max-width: 768px) {
  .file-uploader {
    padding: 16px;
    margin: 0 16px;
  }

  .el-upload-dragger {
    padding: 32px 16px;
  }

  .loading-card {
    padding: 24px 16px;
  }

  .loading-text {
    font-size: 16px;
    margin: 16px 0 10px 0;
  }

  .action-buttons {
    flex-direction: column;
    gap: 12px;
  }

  .action-buttons .el-button {
    width: 100%;
    min-width: auto;
  }

  .card-header {
    flex-direction: column;
    align-items: stretch;
  }

  .button {
    align-self: flex-end;
  }
}

@media (max-width: 480px) {
  .el-upload-dragger {
    padding: 28px 12px;
  }

  .upload-button {
    height: 48px;
    font-size: 16px;
  }

  .parsed-text-container {
    padding: 16px;
    max-height: 350px;
  }
}

@keyframes pulse {
  0% { transform: scale(1); }
  50% { transform: scale(1.02); }
  100% { transform: scale(1); }
}

.error-alert {
  margin-top: 20px;
}

.parse-result-card {
  margin-top: 24px;
  border-radius: 12px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-title {
  font-weight: 600;
  font-size: 16px;
  color: #303133;
}

.result-summary {
  margin-bottom: 24px;
  padding-bottom: 24px;
  border-bottom: 1px solid #ebeef5;
}

.section-title {
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 16px;
  color: #303133;
}

.parsed-text-container {
  background-color: #f8f9fa;
  border-radius: 8px;
  padding: 16px;
  max-height: 400px;
  overflow-y: auto;
  border: 1px solid #ebeef5;
}

.parsed-text-container pre {
  white-space: pre-wrap;
  word-wrap: break-word;
  margin: 0;
  font-family: 'Courier New', monospace;
  font-size: 14px;
  line-height: 1.6;
}

.no-content-warning {
  padding: 16px 0;
}

.action-buttons {
  margin-top: 24px;
  display: flex;
  gap: 12px;
  justify-content: center;
}

/* 响应式设计 */
@media (max-width: 768px) {
  .file-uploader {
    padding: 16px;
    margin: 0 16px;
  }

  .el-upload-dragger {
    padding: 24px 16px;
  }

  .action-buttons {
    flex-direction: column;
  }

  .action-buttons .el-button {
    width: 100%;
  }
}
</style>