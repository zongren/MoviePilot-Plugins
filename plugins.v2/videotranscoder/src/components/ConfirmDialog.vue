<script setup>
import { computed } from 'vue'

/**
 * 通用危险操作确认弹窗。
 *
 * 只负责展示与交互，请求、加载与错误状态由父组件控制：
 *  - 点击取消 / 遮罩 / ESC：emit('update:modelValue', false) 与 emit('cancel')
 *  - 点击确认：emit('confirm')；父组件请求失败时保持弹窗打开并传入 error
 */
const props = defineProps({
  modelValue: { type: Boolean, default: false },
  title: { type: String, default: '确认操作' },
  message: { type: String, default: '' },
  items: { type: Array, default: () => [] },
  warnings: { type: Array, default: () => [] },
  confirmText: { type: String, default: '确定' },
  cancelText: { type: String, default: '取消' },
  confirmColor: { type: String, default: 'error' },
  icon: { type: String, default: 'mdi-alert-outline' },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
  maxItems: { type: Number, default: 8 },
})

const emit = defineEmits(['update:modelValue', 'confirm', 'cancel'])

const normalizedItems = computed(() => (props.items || [])
  .map(item => String(item ?? '').trim())
  .filter(Boolean))
const visibleLimit = computed(() => Math.max(1, Number(props.maxItems) || 8))
const visibleItems = computed(() => normalizedItems.value.slice(0, visibleLimit.value))
const hiddenCount = computed(() => Math.max(0, normalizedItems.value.length - visibleItems.value.length))
const warningList = computed(() => (props.warnings || [])
  .map(item => String(item ?? '').trim())
  .filter(Boolean))

function requestCancel() {
  if (props.loading) return
  emit('update:modelValue', false)
  emit('cancel')
}

function requestConfirm() {
  if (props.loading) return
  emit('confirm')
}

// VDialog 被 ESC / 遮罩关闭时同步通知父组件
function onDialogModelValue(value) {
  if (value) return
  requestCancel()
}
</script>

<template>
  <VDialog
    :model-value="modelValue"
    max-width="560"
    scrollable
    :persistent="loading"
    @update:model-value="onDialogModelValue"
  >
    <VCard v-if="modelValue" class="vt-confirm-dialog" data-testid="confirm-dialog">
      <VCardItem>
        <template #prepend>
          <VIcon :icon="icon" :color="confirmColor" />
        </template>
        <VCardTitle class="text-subtitle-1 vt-confirm-title">{{ title }}</VCardTitle>
      </VCardItem>
      <VDivider />
      <VCardText>
        <div v-if="message" class="vt-confirm-message text-body-2">{{ message }}</div>
        <div v-if="normalizedItems.length" class="vt-confirm-items">
          <div class="vt-confirm-count text-caption text-medium-emphasis">
            涉及 {{ normalizedItems.length }} 个任务：
          </div>
          <ul class="vt-confirm-list">
            <li
              v-for="(item, index) in visibleItems"
              :key="`${index}-${item}`"
              class="vt-confirm-item text-body-2"
            >
              {{ item }}
            </li>
          </ul>
          <div v-if="hiddenCount" class="vt-confirm-more text-caption text-medium-emphasis">
            … 以及另外 {{ hiddenCount }} 个任务
          </div>
        </div>
        <VAlert
          v-for="(warning, index) in warningList"
          :key="`warning-${index}`"
          type="warning"
          variant="tonal"
          density="compact"
          class="mt-2 vt-confirm-warning"
          :text="warning"
        />
        <VAlert
          v-if="error"
          type="error"
          variant="tonal"
          density="compact"
          class="mt-3 vt-confirm-error"
          data-testid="confirm-error"
          :text="error"
        />
      </VCardText>
      <VDivider />
      <VCardActions class="vt-confirm-actions">
        <VSpacer />
        <VBtn
          variant="text"
          class="vt-confirm-cancel"
          data-testid="confirm-cancel"
          :disabled="loading"
          @click="requestCancel"
        >
          {{ cancelText }}
        </VBtn>
        <VBtn
          :color="confirmColor"
          variant="flat"
          class="vt-confirm-confirm"
          data-testid="confirm-confirm"
          :loading="loading"
          :disabled="loading"
          @click="requestConfirm"
        >
          {{ confirmText }}
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>

<style scoped>
.vt-confirm-message {
  white-space: pre-line;
}

.vt-confirm-items {
  margin-top: 12px;
}

.vt-confirm-list {
  margin: 6px 0 0;
  max-height: 180px;
  overflow-y: auto;
  padding-left: 20px;
}

.vt-confirm-item {
  word-break: break-all;
}

.vt-confirm-more {
  margin-top: 4px;
}
</style>
