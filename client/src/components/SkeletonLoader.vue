<template>
  <div class="skeleton-loader">
    <el-skeleton
      :rows="rows"
      :loading="loading"
      animated
      :throttle="0"
    >
      <slot />
    </el-skeleton>
  </div>
</template>

<script setup>
defineProps({
  loading: {
    type: Boolean,
    default: false
  },
  rows: {
    type: Number,
    default: 5
  }
})
</script>

<style scoped>
.skeleton-loader {
  padding: var(--space-m);
}

/* 自定义骨架屏样式 */
:deep(.el-skeleton__item) {
  margin-bottom: var(--space-m);
  border-radius: var(--radius-m);
  position: relative;
  overflow: hidden;
}

:deep(.el-skeleton__item)::before {
  content: '';
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(
    90deg,
    transparent,
    rgba(255, 255, 255, 0.2),
    transparent
  );
  animation: shimmer 1.5s infinite;
}

:deep(.el-skeleton__paragraph-item) {
  height: 20px;
}

:deep(.el-skeleton__h1) {
  height: 32px;
  margin-bottom: var(--space-l);
}

@keyframes shimmer {
  0% { left: -100%; }
  100% { left: 100%; }
}

/* Reduced motion support */
@media (prefers-reduced-motion: reduce) {
  :deep(.el-skeleton__item)::before {
    animation: none;
  }
}

@media (max-width: 768px) {
  .skeleton-loader {
    padding: var(--space-s);
  }
}
</style>