<template>
  <div class="empty-state">
    <div class="empty-icon">
      <slot name="icon">
        <el-icon :size="48" color="#909399">
          <document />
        </el-icon>
      </slot>
    </div>
    <div class="empty-title">{{ title }}</div>
    <div class="empty-description">{{ description }}</div>
    <div class="empty-actions" v-if="$slots.actions || actions.length > 0">
      <slot name="actions">
        <el-button
          v-for="(action, index) in actions"
          :key="index"
          :type="action.type || 'primary'"
          @click="action.onClick"
          size="small"
        >
          {{ action.text }}
        </el-button>
      </slot>
    </div>
  </div>
</template>

<script setup>
import { Document } from '@element-plus/icons-vue'

defineProps({
  title: {
    type: String,
    default: '暂无内容'
  },
  description: {
    type: String,
    default: '这里还没有任何内容'
  },
  actions: {
    type: Array,
    default: () => []
  }
})
</script>

<style scoped>
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: var(--space-xxl);
  text-align: center;
  color: var(--text-secondary);
}

.empty-icon {
  margin-bottom: var(--space-l);
}

.empty-title {
  font-size: var(--font-size-xl);
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: var(--space-s);
}

.empty-description {
  font-size: var(--font-size-m);
  line-height: var(--line-height-m);
  margin-bottom: var(--space-xl);
}

.empty-actions .el-button {
  margin: 0 var(--space-s);
}

@media (max-width: 768px) {
  .empty-state {
    padding: var(--space-xl);
  }

  .empty-title {
    font-size: var(--font-size-l);
  }

  .empty-description {
    font-size: var(--font-size-s);
  }
}
</style>