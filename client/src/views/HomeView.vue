<template>
  <div class="home-view">
    <div class="home-header">
      <h1>智能学习笔记生成系统</h1>
      <el-button @click="goToNotes" size="small" type="info">
        我的笔记
      </el-button>
    </div>
    <FileUploader />
  </div>
</template>

<script setup>
import { useRouter } from 'vue-router'
import FileUploader from '@/components/FileUploader.vue'

const router = useRouter()

const goToNotes = () => {
  router.push('/notes')
}
</script>

<style scoped>
.home-view {
  min-height: 100vh;
  padding: var(--space-xxl) var(--space-m);
  background-color: var(--background-color);
}

.home-header h1 {
  transition: all 0.3s ease;
}

.home-header h1:hover {
  transform: scale(1.02);
}

.home-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: var(--space-xxl);
  flex-wrap: wrap;
  gap: var(--space-m);
}

.home-header h1 {
  margin: 0;
  color: var(--text-primary);
  font-size: var(--font-size-xxl);
  font-weight: 600;
}

@media (max-width: 768px) {
  .home-header {
    flex-direction: column;
    text-align: center;
  }

  .home-header h1 {
    margin-bottom: var(--space-m);
  }
}
</style>