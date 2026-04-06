<template>
  <div class="notes-list-view">
    <div class="list-header">
      <h1 class="page-title">我的学习笔记</h1>
      <el-button type="primary" @click="handleCreateNew" size="small">
        新建笔记
      </el-button>
    </div>

    <!-- 加载状态 -->
    <SkeletonLoader :loading="loading" :rows="8" v-if="loading" />

    <!-- 空状态 -->
    <EmptyState
      v-else-if="notes.length === 0"
      title="暂无学习笔记"
      description="点击下方按钮开始创建您的第一份智能学习笔记"
    >
      <template #actions>
        <el-button type="primary" @click="handleCreateNew">
          新建笔记
        </el-button>
      </template>
    </EmptyState>

    <!-- 笔记列表 -->
    <div v-else class="notes-grid">
      <div
        v-for="note in notes"
        :key="note.id"
        class="note-card"
        @click="handleOpenNote(note)"
      >
        <div class="note-header">
          <h3 class="note-title">{{ note.filename || '未命名笔记' }}</h3>
          <span class="note-date">
            {{ formatDate(note.updatedAt) }}
          </span>
        </div>
        <div class="note-preview">
          {{ getPreviewText(note.markdownContent) }}
        </div>
        <div class="note-footer">
          <el-tag size="small" type="info">
            {{ getFileType(note.filename) }}
          </el-tag>
          <div class="note-actions">
            <el-button size="small" @click.stop="handleExport(note)" circle>
              <el-icon><download /></el-icon>
            </el-button>
            <el-button size="small" @click.stop="handleDelete(note)" circle>
              <el-icon><delete /></el-icon>
            </el-button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import dbManager from '@/utils/indexedDB'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Download, Delete } from '@element-plus/icons-vue'
import EmptyState from '@/components/EmptyState.vue'
import SkeletonLoader from '@/components/SkeletonLoader.vue'

const router = useRouter()
const notes = ref([])
const loading = ref(false)

// 格式化日期
const formatDate = (dateString) => {
  if (!dateString) return '未知时间'
  const date = new Date(dateString)
  const now = new Date()
  const diffTime = now - date
  const diffDays = Math.floor(diffTime / (1000 * 60 * 60 * 24))

  if (diffDays === 0) {
    return '今天'
  } else if (diffDays === 1) {
    return '昨天'
  } else if (diffDays < 7) {
    return `${diffDays}天前`
  } else {
    return date.toLocaleDateString('zh-CN')
  }
}

// 获取预览文本
const getPreviewText = (content) => {
  if (!content) return '暂无内容...'
  // 移除Markdown语法，只保留纯文本
  const plainText = content
    .replace(/[#*`~_\-]/g, '')
    .replace(/\[[^\]]+\]\([^)]+\)/g, '') // 移除链接
    .replace(/!\[[^\]]*\]\([^)]+\)/g, '') // 移除图片
    .replace(/\n+/g, ' ')
    .trim()

  return plainText.length > 100 ? plainText.substring(0, 100) + '...' : plainText
}

// 获取文件类型
const getFileType = (filename) => {
  if (!filename) return '笔记'
  const ext = filename.split('.').pop().toLowerCase()
  const typeMap = {
    md: 'Markdown',
    docx: 'Word',
    pdf: 'PDF'
  }
  return typeMap[ext] || '笔记'
}

// 加载笔记列表
const loadNotes = async () => {
  try {
    loading.value = true
    await dbManager.init()
    const allNotes = await dbManager.getAllNotes()
    notes.value = allNotes.sort((a, b) =>
      new Date(b.updatedAt) - new Date(a.updatedAt)
    )
  } catch (error) {
    console.error('加载笔记列表失败:', error)
    ElMessage.error('加载笔记列表失败')
    notes.value = []
  } finally {
    loading.value = false
  }
}

// 新建笔记
const handleCreateNew = () => {
  router.push('/')
}

// 打开笔记
const handleOpenNote = (note) => {
  router.push({
    path: '/editor',
    query: {
      noteId: note.id,
      filename: encodeURIComponent(note.filename || '未命名笔记')
    }
  })
}

// 导出笔记
const handleExport = async (note) => {
  try {
    // 创建临时编辑器实例来处理导出
    const exportContent = note.markdownContent || '# ' + (note.filename || '未命名笔记')

    const blob = new Blob([exportContent], { type: 'text/markdown;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${note.filename || '学习笔记'}.md`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
    ElMessage.success('笔记已导出')
  } catch (error) {
    console.error('导出失败:', error)
    ElMessage.error('导出失败')
  }
}

// 删除笔记
const handleDelete = (note) => {
  ElMessageBox.confirm(
    `确定要删除 "${note.filename || '未命名笔记'}" 吗？`,
    '删除确认',
    {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    }
  ).then(async () => {
    try {
      await dbManager.deleteNote(note.id)
      ElMessage.success('笔记已删除')
      loadNotes()
    } catch (error) {
      console.error('删除失败:', error)
      ElMessage.error('删除失败')
    }
  }).catch(() => {
    // 用户取消删除
  })
}

// 页面加载时获取笔记列表
onMounted(() => {
  loadNotes()
})
</script>

<style scoped>
.notes-list-view {
  padding: var(--space-xl);
  max-width: 1200px;
  margin: 0 auto;
}

.list-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: var(--space-xl);
  flex-wrap: wrap;
  gap: var(--space-m);
}

.page-title {
  font-size: var(--font-size-xxl);
  font-weight: 600;
  color: var(--text-primary);
  margin: 0;
}

.notes-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
  gap: var(--space-l);
}

.note-card {
  background-color: var(--card-background);
  border-radius: var(--radius-xl);
  box-shadow: var(--shadow-light);
  padding: var(--space-l);
  cursor: pointer;
  transition: all 0.2s ease;
  border: 1px solid var(--border-color-light);
}

.note-card:hover {
  box-shadow: var(--shadow-hover);
  transform: translateY(-2px);
}

.note-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: var(--space-m);
}

.note-title {
  font-size: var(--font-size-l);
  font-weight: 600;
  color: var(--text-primary);
  margin: 0;
  line-height: 1.4;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.note-date {
  font-size: var(--font-size-s);
  color: var(--text-secondary);
  margin-left: var(--space-m);
  white-space: nowrap;
}

.note-preview {
  font-size: var(--font-size-m);
  color: var(--text-secondary);
  line-height: var(--line-height-m);
  margin-bottom: var(--space-l);
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.note-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.note-actions .el-button {
  margin-left: var(--space-xs);
}

@media (max-width: 768px) {
  .notes-list-view {
    padding: var(--space-m);
  }

  .notes-grid {
    grid-template-columns: 1fr;
    gap: var(--space-m);
  }

  .list-header {
    flex-direction: column;
    align-items: stretch;
  }

  .page-title {
    font-size: var(--font-size-xl);
  }

  .note-card {
    padding: var(--space-m);
  }

  .note-title {
    font-size: var(--font-size-m);
  }

  .note-actions .el-button {
    margin-left: var(--space-xs);
  }
}
</style>