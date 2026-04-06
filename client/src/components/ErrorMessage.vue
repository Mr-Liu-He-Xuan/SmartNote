<template>
  <Transition name="error-message">
    <el-alert
      v-if="visible && message"
      type="error"
      :closable="closable"
      @close="handleClose"
      show-icon
      class="error-message-component"
    >
      {{ message }}
    </el-alert>
  </Transition>
</template>

<script setup>
import { ref, watch } from 'vue'

// 定义props
const props = defineProps({
  // 错误消息内容
  message: {
    type: String,
    default: ''
  },
  // 是否显示错误消息
  modelValue: {
    type: Boolean,
    default: false
  },
  // 是否可关闭
  closable: {
    type: Boolean,
    default: true
  }
})

// 定义emit事件
const emit = defineEmits(['update:modelValue', 'close'])

// 内部可见性状态
const visible = ref(props.modelValue)

// 监听外部modelValue的变化
watch(() => props.modelValue, (newValue) => {
  visible.value = newValue
})

// 处理关闭事件
const handleClose = () => {
  visible.value = false
  emit('update:modelValue', false)
  emit('close')
}
</script>

<style scoped>
.error-message-component {
  margin-top: 20px;
  border-radius: 12px;
  transition: all 0.3s ease;
}

/* Error message animations */
.error-message-enter-active {
  animation: shake 0.5s ease;
}
.error-message-leave-active {
  animation: fadeOut 0.3s ease;
}

@keyframes shake {
  0%, 100% { transform: translateX(0); }
  25% { transform: translateX(-5px); }
  75% { transform: translateX(5px); }
}

@keyframes fadeOut {
  from { opacity: 1; transform: translateY(0); }
  to { opacity: 0; transform: translateY(-10px); }
}

/* Reduced motion support */
@media (prefers-reduced-motion: reduce) {
  .error-message-enter-active,
  .error-message-leave-active {
    animation: none !important;
  }
}
</style>