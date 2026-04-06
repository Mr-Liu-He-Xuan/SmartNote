// 批量生成笔记API，支持SSE进度监听
import request from '@/api/request'

/**
 * 批量生成笔记并监听进度
 * @param {Object} params - 请求参数
 * @param {string[]} params.segments - 文本段落数组
 * @param {string} params.file_type - 文件类型
 * @param {Object} params.content_stats - 内容统计信息
 * @param {Function} onProgress - 进度回调函数
 * @param {Function} onError - 错误回调函数
 * @param {Function} onComplete - 完成回调函数
 * @returns {Function} 取消函数
 */
export function generateBatchWithProgress(
  { segments, file_type, content_stats },
  onProgress,
  onError,
  onComplete
) {
  // 构建请求体
  const requestBody = {
    segments,
    file_type,
    content_stats
  }

  // EventSource不支持POST方法，需要使用fetch + ReadableStream
  // 创建AbortController用于取消
  const abortController = new AbortController()

  // 使用fetch进行POST请求并处理SSE响应
  fetch('/generate-batch', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify(requestBody),
    signal: abortController.signal
  })
  .then(response => {
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    function processStream() {
      reader.read().then(({ done, value }) => {
        if (done) {
          // 流结束
          return
        }

        buffer += decoder.decode(value, { stream: true })

        // 处理完整的事件
        const lines = buffer.split('\n')
        buffer = lines.pop() || '' // 保留不完整的最后一行

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6))

              if (data.status === 'error') {
                onError?.(new Error(data.message))
              } else if (data.status === 'completed') {
                onComplete?.(data.final_markdown)
              } else {
                // 处理进度更新
                onProgress?.(data)
              }
            } catch (error) {
              console.error('Error parsing SSE message:', error)
              onError?.(error)
            }
          }
        }

        // 继续读取
        processStream()
      }).catch(error => {
        if (error.name !== 'AbortError') {
          console.error('SSE stream error:', error)
          onError?.(new Error('连接服务器失败，请检查网络或稍后重试'))
        }
      })
    }

    processStream()
  })
  .catch(error => {
    if (error.name !== 'AbortError') {
      console.error('SSE connection error:', error)
      onError?.(new Error('连接服务器失败，请检查网络或稍后重试'))
    }
  })

  // 返回取消函数
  return () => {
    abortController.abort()
  }
}

/**
 * 使用Promise包装的批量生成功能（不带实时进度）
 * @param {Object} params - 请求参数
 * @returns {Promise<string>} 生成的完整Markdown
 */
export async function generateBatch(params) {
  const response = await fetch('/api/generate-batch', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify(params)
  })

  if (!response.ok) {
    const errorText = await response.text()
    throw new Error(`HTTP error! status: ${response.status}, ${errorText}`)
  }

  // 对于SSE响应，我们需要特殊处理
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let finalMarkdown = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break

    const chunk = decoder.decode(value, { stream: true })
    // 解析SSE格式的数据
    const lines = chunk.split('\n')
    for (const line of lines) {
      if (line.startsWith('data: ')) {
        try {
          const data = JSON.parse(line.slice(6))
          if (data.status === 'completed' && data.final_markdown) {
            finalMarkdown = data.final_markdown
          } else if (data.status === 'error') {
            throw new Error(data.message)
          }
        } catch (e) {
          console.warn('Failed to parse SSE data:', e)
        }
      }
    }
  }

  return finalMarkdown
}