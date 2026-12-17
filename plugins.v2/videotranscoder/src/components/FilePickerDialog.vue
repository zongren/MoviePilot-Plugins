<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import {
  asNumber,
  baseName,
  errorMessage,
  formatSize,
  formatTime,
  isVideoFile,
  joinPath,
  parentPath,
  unwrapResponse,
} from '../provider'

/**
 * 文件管理器风格的选择弹窗：
 * 通过 /storage/list 浏览服务端目录，可勾选视频文件或整个文件夹后回填到任务路径。
 * 选择文件夹时由后端递归展开其中的视频文件；也可以直接添加当前文件夹。
 */
const props = defineProps({
  modelValue: { type: Boolean, default: false },
  api: { type: Object, default: () => ({}) },
  initialPath: { type: String, default: '' },
  storage: { type: String, default: 'local' },
})

const emit = defineEmits(['update:modelValue', 'confirm'])

const storages = ref([{ title: '本地存储', value: 'local', icon: 'mdi-harddisk' }])
const activeStorage = ref(props.storage || 'local')
const cwd = ref('/')
const cwdInput = ref('/')
const entries = ref([])
const loading = ref(false)
const error = ref('')
const selected = ref([])
const keyword = ref('')
const videoOnly = ref(true)
const isSmall = ref(false)
const sortKey = ref('name')
const sortDir = ref('asc')

const SORT_KEYS = ['name', 'size', 'modify_time']

function compareEntries(left, right, key) {
  if (key === 'name') {
    return String(left?.name || '').localeCompare(
      String(right?.name || ''),
      undefined,
      { numeric: true, sensitivity: 'base' },
    )
  }
  const field = key === 'size' ? 'size' : 'modify_time'
  const a = asNumber(left?.[field], 0)
  const b = asNumber(right?.[field], 0)
  if (a === b) return 0
  return a < b ? -1 : 1
}

// 稳定排序：比较结果相同的条目保持后端原始顺序
function sortEntries(list) {
  const factor = sortDir.value === 'desc' ? -1 : 1
  const key = sortKey.value
  return list
    .map((item, index) => ({ item, index }))
    .sort((left, right) => {
      const result = compareEntries(left.item, right.item, key)
      return result !== 0 ? result * factor : left.index - right.index
    })
    .map(entry => entry.item)
}

function sortIcon(key) {
  if (sortKey.value !== key) return 'mdi-unfold-more-horizontal'
  return sortDir.value === 'desc' ? 'mdi-arrow-down' : 'mdi-arrow-up'
}

function ariaSort(key) {
  if (sortKey.value !== key) return 'none'
  return sortDir.value === 'desc' ? 'descending' : 'ascending'
}

function sortTitle(key, label) {
  if (sortKey.value === key) {
    return sortDir.value === 'desc' ? `按${label}升序排序` : `按${label}降序排序`
  }
  const direction = key === 'modify_time' ? '降序' : '升序'
  return `按${label}${direction}排序`
}

// 切换排序列：修改时间首次点击按最新优先（降序），其余列首次点击升序；
// 再次点击当前列在升序/降序之间切换。
function toggleSort(key) {
  if (!SORT_KEYS.includes(key)) return
  if (sortKey.value === key) {
    sortDir.value = sortDir.value === 'asc' ? 'desc' : 'asc'
    return
  }
  sortKey.value = key
  sortDir.value = key === 'modify_time' ? 'desc' : 'asc'
}

const visibleEntries = computed(() => {
  const text = keyword.value.trim().toLowerCase()
  const filtered = entries.value.filter(item => {
    if (!item || !item.name) return false
    const isDir = item.type === 'dir'
    if (!isDir && videoOnly.value && !isVideoFile(item.name)) return false
    if (text && !item.name.toLowerCase().includes(text)) return false
    return true
  })
  // 目录始终排在文件之前，两个分组各自按当前列排序
  const directories = filtered.filter(item => item.type === 'dir')
  const files = filtered.filter(item => item.type !== 'dir')
  return [...sortEntries(directories), ...sortEntries(files)]
})

const crumbs = computed(() => {
  const segments = String(cwd.value || '/').split('/').filter(Boolean)
  const list = [{ title: '根目录', path: '/' }]
  let current = ''
  for (const segment of segments) {
    current += `/${segment}`
    list.push({ title: segment, path: current })
  }
  return list
})

const selectedCount = computed(() => selected.value.length)

function close() {
  emit('update:modelValue', false)
}

function itemPath(item) {
  return item?.path || joinPath(cwd.value, item?.name || '')
}

async function listDirectory(path) {
  const target = path || '/'
  const body = {
    storage: activeStorage.value,
    path: target,
    type: 'dir',
    name: baseName(target) || '/',
    basename: baseName(target) || '/',
    children: [],
  }
  const response = await props.api.post('storage/list', body, { params: { sort: 'name' } })
  const data = unwrapResponse(response)
  return Array.isArray(data) ? data : []
}

// 依次尝试目标路径、其父目录和根目录，保证弹窗总能打开一个可用目录
async function openAt(path) {
  loading.value = true
  error.value = ''
  const target = String(path || '').trim()
  const candidates = target ? [target, parentPath(target), '/'] : ['/']
  for (const candidate of candidates) {
    try {
      const list = await listDirectory(candidate)
      entries.value = list
      cwd.value = candidate
      cwdInput.value = candidate
      loading.value = false
      return
    } catch (err) {
      error.value = errorMessage(err, '目录读取失败')
    }
  }
  entries.value = []
  loading.value = false
  if (!error.value) error.value = '目录读取失败'
}

async function loadStorages() {
  try {
    const response = await props.api.get('system/setting/public/Storages')
    const data = unwrapResponse(response)
    const list = Array.isArray(data) ? data : (Array.isArray(data?.value) ? data.value : [])
    const normalized = list
      .map(item => ({
        title: item?.title || item?.name || item?.value || String(item?.type || ''),
        value: item?.value || item?.name || item?.type || '',
        icon: item?.icon || 'mdi-harddisk',
      }))
      .filter(item => item.value)
    if (normalized.length) storages.value = normalized
  } catch (err) {
    // 读取存储列表失败时保持本地存储兜底，不影响浏览
  }
}

function enterEntry(item) {
  if (item?.type !== 'dir') return
  openAt(itemPath(item))
}

function toggleEntry(item) {
  const path = itemPath(item)
  if (!path) return
  const index = selected.value.indexOf(path)
  if (index >= 0) selected.value.splice(index, 1)
  else selected.value.push(path)
}

function isSelected(item) {
  return selected.value.includes(itemPath(item))
}

function selectVisible() {
  for (const item of visibleEntries.value) {
    const path = itemPath(item)
    if (path && !selected.value.includes(path)) selected.value.push(path)
  }
}

function clearSelection() {
  selected.value = []
}

function confirmSelection() {
  if (!selected.value.length) return
  emit('confirm', selected.value.slice())
  close()
}

function addCurrentFolder() {
  const path = String(cwd.value || '').trim()
  if (!path) return
  emit('confirm', [path])
  close()
}

function onStorageChanged(value) {
  activeStorage.value = value
  selected.value = []
  openAt('/')
}

function updateSmallScreen() {
  isSmall.value = window.innerWidth < 720
}

watch(() => props.modelValue, opened => {
  if (!opened) return
  selected.value = []
  keyword.value = ''
  sortKey.value = 'name'
  sortDir.value = 'asc'
  updateSmallScreen()
  activeStorage.value = props.storage || 'local'
  loadStorages()
  openAt(props.initialPath)
})

onMounted(updateSmallScreen)
</script>

<template>
  <VDialog
    :model-value="modelValue"
    :fullscreen="isSmall"
    max-width="72rem"
    scrollable
    @update:model-value="value => emit('update:modelValue', value)"
  >
    <VCard class="vt-file-picker">
      <VToolbar color="primary" density="comfortable">
        <VToolbarTitle>选择视频文件或文件夹</VToolbarTitle>
        <VSpacer />
        <VBtn icon="mdi-close" variant="text" @click="close" />
      </VToolbar>

      <VCardText class="vt-picker-toolbar">
        <div class="vt-picker-nav">
          <VSelect
            :model-value="activeStorage"
            :items="storages"
            item-title="title"
            item-value="value"
            density="compact"
            hide-details
            class="vt-storage-select"
            label="存储"
            @update:model-value="onStorageChanged"
          />
          <VBtn icon="mdi-arrow-up" variant="text" title="上级目录" @click="openAt(parentPath(cwd))" />
          <VBtn icon="mdi-refresh" variant="text" title="刷新" @click="openAt(cwd)" />
        </div>

        <div class="vt-picker-crumbs">
          <template v-for="(crumb, index) in crumbs" :key="crumb.path">
            <VBtn
              variant="text"
              size="small"
              class="text-none"
              :disabled="index === crumbs.length - 1"
              @click="openAt(crumb.path)"
            >
              {{ crumb.title }}
            </VBtn>
            <VIcon v-if="index < crumbs.length - 1" size="14" icon="mdi-chevron-right" />
          </template>
        </div>

        <VTextField
          v-model="cwdInput"
          density="compact"
          hide-details
          label="当前目录（可直接输入绝对路径）"
          prepend-inner-icon="mdi-folder-outline"
          @keyup.enter="openAt(cwdInput)"
        >
          <template #append>
            <VBtn icon="mdi-arrow-right" variant="text" size="small" @click="openAt(cwdInput)" />
          </template>
        </VTextField>

        <div class="vt-picker-filters">
          <VTextField
            v-model="keyword"
            density="compact"
            hide-details
            clearable
            label="按名称过滤"
            prepend-inner-icon="mdi-magnify"
            class="vt-keyword"
          />
          <VSwitch v-model="videoOnly" label="仅显示视频文件" density="compact" hide-details color="primary" />
          <span class="text-caption text-medium-emphasis">文件夹会递归扫描其中的视频</span>
        </div>

        <VAlert v-if="error" type="warning" variant="tonal" density="compact" class="mt-2" :text="error" />
      </VCardText>

      <VDivider />

      <VCardText class="vt-picker-list pa-0">
        <VProgressLinear v-if="loading" indeterminate color="primary" />
        <div v-if="!loading && !visibleEntries.length" class="vt-picker-empty text-medium-emphasis">
          当前目录没有可选项
        </div>
        <VTable v-else density="compact" hover class="vt-picker-table">
          <thead>
            <tr>
              <th class="text-start" style="width: 56px;" scope="col">选择</th>
              <th class="text-start" scope="col" :aria-sort="ariaSort('name')">
                <button
                  type="button"
                  class="vt-sort-btn"
                  data-sort-key="name"
                  :data-sort-icon="sortIcon('name')"
                  :title="sortTitle('name', '名称')"
                  :aria-label="sortTitle('name', '名称')"
                  @click="toggleSort('name')"
                >
                  <span>名称</span>
                  <VIcon size="16" class="vt-sort-icon" :icon="sortIcon('name')" />
                </button>
              </th>
              <th class="text-start" style="width: 110px;" scope="col" :aria-sort="ariaSort('size')">
                <button
                  type="button"
                  class="vt-sort-btn"
                  data-sort-key="size"
                  :data-sort-icon="sortIcon('size')"
                  :title="sortTitle('size', '大小')"
                  :aria-label="sortTitle('size', '大小')"
                  @click="toggleSort('size')"
                >
                  <span>大小</span>
                  <VIcon size="16" class="vt-sort-icon" :icon="sortIcon('size')" />
                </button>
              </th>
              <th class="text-start" style="width: 180px;" scope="col" :aria-sort="ariaSort('modify_time')">
                <button
                  type="button"
                  class="vt-sort-btn"
                  data-sort-key="modify_time"
                  :data-sort-icon="sortIcon('modify_time')"
                  :title="sortTitle('modify_time', '修改时间')"
                  :aria-label="sortTitle('modify_time', '修改时间')"
                  @click="toggleSort('modify_time')"
                >
                  <span>修改时间</span>
                  <VIcon size="16" class="vt-sort-icon" :icon="sortIcon('modify_time')" />
                </button>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="item in visibleEntries"
              :key="itemPath(item)"
              class="vt-picker-row"
              :data-entry-name="item.name"
              :data-entry-type="item.type || 'file'"
            >
              <td>
                <VCheckbox
                  :model-value="isSelected(item)"
                  density="compact"
                  hide-details
                  @update:model-value="toggleEntry(item)"
                />
              </td>
              <td>
                <div class="vt-entry-name" @click="item.type === 'dir' ? enterEntry(item) : toggleEntry(item)">
                  <VIcon
                    size="18"
                    :icon="item.type === 'dir' ? 'mdi-folder' : 'mdi-file-video-outline'"
                    :color="item.type === 'dir' ? 'warning' : 'primary'"
                  />
                  <span class="text-body-2">{{ item.name }}</span>
                  <VChip v-if="item.type === 'dir'" size="x-small" variant="tonal" color="warning">
                    递归
                  </VChip>
                  <VBtn
                    v-if="item.type === 'dir'"
                    size="x-small"
                    variant="text"
                    icon="mdi-arrow-right"
                    @click.stop="enterEntry(item)"
                  />
                </div>
              </td>
              <td class="text-body-2">{{ item.type === 'dir' ? '-' : formatSize(item.size) }}</td>
              <td class="text-body-2">{{ formatTime(item.modify_time) }}</td>
            </tr>
          </tbody>
        </VTable>
      </VCardText>

      <VDivider />

      <VCardActions class="vt-picker-actions">
        <span class="text-body-2">已选 {{ selectedCount }} 项</span>
        <VBtn variant="text" size="small" @click="selectVisible">全选本页</VBtn>
        <VBtn variant="text" size="small" :disabled="!selectedCount" @click="clearSelection">清空</VBtn>
        <VSpacer />
        <VBtn variant="text" prepend-icon="mdi-folder-plus-outline" @click="addCurrentFolder">
          添加当前文件夹
        </VBtn>
        <VBtn variant="text" @click="close">取消</VBtn>
        <VBtn color="primary" prepend-icon="mdi-check" :disabled="!selectedCount" @click="confirmSelection">
          添加所选
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>

<style scoped>
.vt-picker-toolbar {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.vt-picker-nav {
  align-items: center;
  display: flex;
  gap: 8px;
}

.vt-storage-select {
  max-width: 220px;
}

.vt-picker-crumbs {
  align-items: center;
  display: flex;
  flex-wrap: wrap;
  gap: 2px;
}

.vt-picker-filters {
  align-items: center;
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.vt-keyword {
  max-width: 320px;
}

.vt-picker-list {
  max-height: 55vh;
  min-height: 180px;
  overflow: auto;
}

.vt-picker-empty {
  padding: 40px 16px;
  text-align: center;
}

.vt-entry-name {
  align-items: center;
  cursor: pointer;
  display: flex;
  gap: 6px;
}

.vt-sort-btn {
  align-items: center;
  background: transparent;
  border: 0;
  color: inherit;
  cursor: pointer;
  display: inline-flex;
  font: inherit;
  gap: 4px;
  justify-content: flex-start;
  padding: 0;
  text-transform: none;
  width: 100%;
}

.vt-sort-btn:hover,
.vt-sort-btn:focus-visible {
  color: rgb(var(--v-theme-primary));
}

.vt-sort-btn:focus-visible {
  outline: 2px solid rgb(var(--v-theme-primary));
  outline-offset: 2px;
}

.vt-picker-actions {
  gap: 8px;
}
</style>
