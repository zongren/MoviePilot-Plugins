<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import FilePickerDialog from './FilePickerDialog.vue'
import {
  asArray,
  asNumber,
  asObject,
  baseName,
  errorMessage,
  formatDuration,
  formatSize,
  formatTime,
  isVideoFile,
  parentPath,
  statusColor,
  unwrapResponse,
} from '../provider'

/**
 * 媒体库筛选弹窗。
 *
 * 接口（plugin/{pluginId}）：
 *  - GET  /scan/roots    自动检测媒体库目录 / 允许的根目录 / 手动选择目录
 *  - POST /scan/start    按分辨率、帧率、码率、编码、HDR、关键词开始后台扫描
 *  - POST /scan/status   轮询进度；结束后配合 include_rows=true 拿完整结果
 *  - POST /scan/cancel   取消运行中的扫描
 *
 * 扫描完成后勾选结果，emit('add', paths) 由管理页追加到转码目标路径列表。
 * 弹窗关闭/卸载只清理前端定时器，后端扫描继续进行。
 */
const props = defineProps({
  modelValue: { type: Boolean, default: false },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'VideoTranscoder' },
})

const emit = defineEmits(['update:modelValue', 'add'])

const POLL_INTERVAL = 1200
const RESOLUTION_RANKS = { any: 0, '480p': 1, '720p': 2, '1080p': 3, '1440p': 4, '2160p': 5 }

const basePath = computed(() => `plugin/${props.pluginId}`)

// ---------------------------------------------------------------- 目录
const scanRoots = ref([])
const manualRoots = ref([])
const selectedRoots = ref([])
const allowedRoots = ref([])
const limits = ref({})
const rootWarnings = ref([])
const rootsLoading = ref(false)
const rootsError = ref('')
const rootsInitialized = ref(false)
// 用户是否手动改过扫描目录：异步恢复历史扫描/加载目录较慢时，避免把用户刚勾选的目录覆盖掉
const rootsTouched = ref(false)
const pickerOpen = ref(false)
const isSmall = ref(false)

// ---------------------------------------------------------------- 筛选条件
function defaultFilters() {
  return {
    min_resolution: 'any',
    max_resolution: 'any',
    min_fps: '',
    max_fps: '',
    min_bitrate: '',
    max_bitrate: '',
    codecs: [],
    hdr_only: false,
    keyword: '',
  }
}

const filters = reactive(defaultFilters())

const RESOLUTION_OPTIONS = [
  { title: '不限', value: 'any' },
  { title: '480p', value: '480p' },
  { title: '720p', value: '720p' },
  { title: '1080p', value: '1080p' },
  { title: '1440p（2K）', value: '1440p' },
  { title: '2160p（4K）', value: '2160p' },
]

const CODEC_OPTIONS = [
  { title: 'H.264 / AVC', value: 'h264' },
  { title: 'H.265 / HEVC', value: 'hevc' },
  { title: 'AV1', value: 'av1' },
  { title: 'VP9', value: 'vp9' },
  { title: '其他', value: 'other' },
]

const PRESETS = [
  { key: '4k', title: '4K 及以上', filters: { min_resolution: '2160p' } },
  { key: '4k-high-bitrate', title: '4K 高码率（≥10Mbps）', filters: { min_resolution: '2160p', min_bitrate: 10 } },
  { key: '1080p', title: '1080p 及以上', filters: { min_resolution: '1080p' } },
  { key: 'high-fps', title: '高帧率（≥50fps）', filters: { min_fps: 50 } },
  { key: 'reset', title: '重置', filters: {} },
]

// ---------------------------------------------------------------- 扫描状态与结果
const scan = ref(null)
const starting = ref(false)
const cancelling = ref(false)
const statusLoading = ref(false)
const rowsLoading = ref(false)
const polling = ref(false)
const scanError = ref('')
const scanNotice = ref(null)
const selected = ref([])
const sortKey = ref('')
const sortDir = ref('asc')

let pollTimer = null

// 目录唯一标识：同一 path 可能对应多个媒体库（shared/aliases），必须用后端 root.key 区分
function makeRootKey(path, name) {
  const text = String(path || '').trim()
  const label = String(name || '').trim()
  return label ? `${text}::${label}` : text
}

function uniqueValues(values) {
  const seen = new Set()
  const list = []
  for (const value of values) {
    if (!value || seen.has(value)) continue
    seen.add(value)
    list.push(value)
  }
  return list
}

const rootsList = computed(() => {
  const seen = new Set()
  const list = []
  for (const root of [...scanRoots.value, ...manualRoots.value]) {
    if (!root || !root.path || !root.key) continue
    if (seen.has(root.key)) continue
    seen.add(root.key)
    list.push(root)
  }
  return list
})

const selectedRootSet = computed(() => new Set(selectedRoots.value))
const selectedSet = computed(() => new Set(selected.value))
const isRunning = computed(() => scan.value?.status === 'running')
const scanStatusColor = computed(() => statusColor(scan.value?.status))
const resultRows = computed(() => asArray(scan.value?.rows))
const scanErrors = computed(() => asArray(scan.value?.errors).filter(item => item && item.path))
const failedCount = computed(() => asNumber(scan.value?.failed, scanErrors.value.length))
const progressValue = computed(() => Math.min(100, Math.max(0, asNumber(scan.value?.progress, 0))))
const showResults = computed(() => Boolean(scan.value) && (!isRunning.value || resultRows.value.length > 0))
const allSelected = computed(() => resultRows.value.length > 0 && selected.value.length === resultRows.value.length)
const someSelected = computed(() => selected.value.length > 0)

// 结果分组：按 rows 顺序分组，不重排行；旧快照无 group_* 字段时退回单表展示
const hasGroupData = computed(() => resultRows.value.some(
  row => row && (row.group_key || row.group_path || row.group_label),
))

const resultGroups = computed(() => {
  const groups = []
  const index = new Map()
  for (const row of resultRows.value) {
    if (!row || !row.path) continue
    const key = String(row.group_key || row.group_path || '__ungrouped__')
    let group = index.get(key)
    if (!group) {
      group = {
        key,
        label: String(row.group_label || '') || (row.group_path ? baseName(row.group_path) : '未分组'),
        path: String(row.group_path || ''),
        media_type: String(row.group_media_type || ''),
        rows: [],
      }
      index.set(key, group)
      groups.push(group)
    }
    group.rows.push(row)
  }
  return groups
})

// 结果排序：默认保持后端顺序；排序只发生在每个媒体库分组内部，分组顺序不变
const SORTABLE_COLUMNS = ['name', 'size', 'modify_time']

function compareRows(left, right, key) {
  if (key === 'name') {
    return String(left?.name || baseName(left?.path || '')).localeCompare(
      String(right?.name || baseName(right?.path || '')),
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

// 稳定排序：比较结果相同的行保持后端原始顺序（旧快照缺 modify_time 时按 0 处理）
function sortGroupRows(rows) {
  const key = sortKey.value
  if (!key) return rows
  const factor = sortDir.value === 'desc' ? -1 : 1
  return rows
    .map((row, index) => ({ row, index }))
    .sort((left, right) => {
      const result = compareRows(left.row, right.row, key)
      return result !== 0 ? result * factor : left.index - right.index
    })
    .map(entry => entry.row)
}

// 修改时间首次点击按最新优先（降序），文件/大小首次点击升序；再次点击当前列切换方向
function toggleSort(key) {
  if (!SORTABLE_COLUMNS.includes(key)) return
  if (sortKey.value === key) {
    sortDir.value = sortDir.value === 'asc' ? 'desc' : 'asc'
    return
  }
  sortKey.value = key
  sortDir.value = key === 'modify_time' ? 'desc' : 'asc'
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

const displayGroups = computed(() => {
  if (!resultRows.value.length) return []
  if (!hasGroupData.value) {
    // 旧扫描快照：没有分组字段时保持原来的单表展示
    return [{
      key: '__legacy__',
      label: '',
      path: '',
      media_type: '',
      rows: sortGroupRows(resultRows.value),
    }]
  }
  // 只在每个媒体库分组内部排序，分组顺序始终与后端返回一致
  return resultGroups.value.map(group => ({ ...group, rows: sortGroupRows(group.rows) }))
})

const disallowedSelected = computed(() => rootsList.value
  .filter(root => selectedRootSet.value.has(root.key) && root.allowed === false))

const limitsText = computed(() => {
  const info = asObject(limits.value)
  const maxFiles = asNumber(info.max_files, 0)
  const maxResults = asNumber(info.max_results, 0)
  if (!maxFiles && !maxResults) return ''
  const parts = []
  if (maxFiles) parts.push(`最多探测 ${maxFiles} 个文件`)
  if (maxResults) parts.push(`最多返回 ${maxResults} 个匹配`)
  const workers = asNumber(info.workers, 0)
  if (workers) parts.push(`探测并发 ${workers}`)
  return `单次扫描${parts.join('、')}。`
})

const resultSummary = computed(() => {
  const snapshot = asObject(scan.value)
  if (!snapshot.id && !snapshot.status) return ''
  return `共扫描 ${asNumber(snapshot.total)} 个视频，匹配 ${asNumber(snapshot.matched)} 个，探测失败 ${asNumber(snapshot.failed)} 个`
})

const progressText = computed(() => {
  const snapshot = asObject(scan.value)
  const total = asNumber(snapshot.total, 0)
  const scanned = asNumber(snapshot.scanned, 0)
  return `已探测 ${scanned} / ${total || '?'} · 匹配 ${asNumber(snapshot.matched)} · 失败 ${asNumber(snapshot.failed)}`
})

const phaseText = computed(() => {
  const snapshot = asObject(scan.value)
  return {
    collecting: '正在收集视频文件…',
    probing: '正在探测视频信息…',
    done: '扫描结束',
  }[snapshot.phase] || ''
})

const pickerInitialPath = computed(() => {
  const first = rootsList.value.find(root => selectedRootSet.value.has(root.key))
  const path = first?.path || ''
  if (!path) return ''
  return isVideoFile(baseName(path)) ? parentPath(path) : path
})

// ---------------------------------------------------------------- 请求封装
async function apiGet(path) {
  const response = await props.api.get(path)
  return unwrapResponse(response)
}

async function apiPost(path, payload) {
  const response = await props.api.post(path, payload)
  return unwrapResponse(response)
}

// ---------------------------------------------------------------- 目录处理
function rootAllowed(path, allowedList = allowedRoots.value) {
  const text = String(path || '')
  if (!text || !allowedList.length) return null
  return allowedList.some(root => {
    const base = String(root || '').replace(/\/+$/, '')
    return Boolean(base) && (text === base || text.startsWith(`${base}/`))
  })
}

function normalizeRoot(raw) {
  const path = String(raw?.path || '').trim().replace(/\/+$/, '') || String(raw?.path || '').trim()
  const name = String(raw?.name || '')
  return {
    path,
    name,
    key: String(raw?.key || makeRootKey(path, name)),
    media_type: String(raw?.media_type || ''),
    media_category: String(raw?.media_category || ''),
    storage: String(raw?.storage || ''),
    source: String(raw?.source || 'library'),
    priority: asNumber(raw?.priority, 999),
    allowed: raw?.allowed === undefined || raw?.allowed === null ? null : Boolean(raw.allowed),
    exists: raw?.exists === undefined ? true : Boolean(raw.exists),
    shared: Boolean(raw?.shared),
    aliases: asArray(raw?.aliases).map(item => String(item || '')).filter(Boolean),
    manual: false,
  }
}

// 恢复历史扫描/旧快照时补齐目录 chip：新接口 roots 为对象数组；旧快照的 path 字符串
// 不做立即补 chip，等 /scan/roots 加载完成后由 reconcileSelectedRoots 映射成真实 key
function ensureRootChips(items) {
  for (const item of asArray(items)) {
    const isObject = Boolean(item) && typeof item === 'object'
    if (!isObject) continue
    const path = String(item?.path || '').trim().replace(/\/+$/, '')
    if (!path) continue
    const name = String(item?.name || '')
    const key = String(item?.key || makeRootKey(path, name))
    if (rootsList.value.some(root => root.key === key)) continue
    manualRoots.value.push({
      path,
      name,
      key,
      media_type: String(item?.media_type || ''),
      media_category: String(item?.media_category || ''),
      storage: 'local',
      source: 'manual',
      priority: 999,
      allowed: rootAllowed(path),
      exists: true,
      shared: false,
      aliases: [],
      manual: true,
    })
  }
}

// 把 snapshot.roots（新：对象数组，旧：path 字符串数组）映射为选中的 key 列表
function rootsToKeys(items) {
  const keys = []
  for (const item of asArray(items)) {
    if (item === null || item === undefined) continue
    if (typeof item !== 'object') {
      const path = String(item || '').trim()
      if (!path) continue
      const matches = rootsList.value.filter(root => root.path === path)
      if (matches.length) keys.push(...matches.map(root => root.key))
      else keys.push(path) // 旧快照：先按 path 兜底，目录加载完成后再重映射
      continue
    }
    const path = String(item.path || '').trim()
    if (!path) continue
    keys.push(String(item.key || makeRootKey(path, item.name || '')))
  }
  return uniqueValues(keys)
}

// 旧快照的 path 选中态在目录加载完成后转换成真实 key
function reconcileSelectedRoots() {
  if (!selectedRoots.value.length || !rootsList.value.length) return
  const known = new Set(rootsList.value.map(root => root.key))
  const pathMap = new Map()
  for (const root of rootsList.value) {
    if (!pathMap.has(root.path)) pathMap.set(root.path, [])
    pathMap.get(root.path).push(root.key)
  }
  const next = []
  for (const key of selectedRoots.value) {
    if (known.has(key)) {
      next.push(key)
      continue
    }
    const matches = pathMap.get(key)
    if (matches) next.push(...matches)
    else next.push(key)
  }
  selectedRoots.value = uniqueValues(next)
}

// 清理与后端目录重复的手动/兜底 chip（包括旧快照按 path 造的临时 chip）
function pruneManualRootDuplicates() {
  if (!scanRoots.value.length || !manualRoots.value.length) return
  manualRoots.value = manualRoots.value.filter(root => {
    if (scanRoots.value.some(item => item.key === root.key)) return false
    const legacyPathKey = !String(root.key || '').includes('::')
    if (legacyPathKey && scanRoots.value.some(item => item.path === root.path)) return false
    return true
  })
}

// 旧快照的 roots 只给了 path 且该目录不在后端目录列表里时，补一个手动 chip 便于取消选中
function ensureLegacySelectedChips() {
  for (const key of selectedRoots.value) {
    const path = String(key || '')
    if (!path || !path.startsWith('/') || path.includes('::')) continue
    if (rootsList.value.some(root => root.key === path || root.path === path)) continue
    manualRoots.value.push({
      path,
      name: baseName(path),
      key: path,
      media_type: '',
      media_category: '',
      storage: 'local',
      source: 'manual',
      priority: 999,
      allowed: rootAllowed(path),
      exists: true,
      shared: false,
      aliases: [],
      manual: true,
    })
  }
}

function addSelectedRoot(key) {
  if (key && !selectedRootSet.value.has(key)) selectedRoots.value.push(key)
}

async function loadRoots() {
  rootsLoading.value = true
  rootsError.value = ''
  try {
    const body = await apiGet(`${basePath.value}/scan/roots`)
    if (!body || body.success === false) throw new Error(body?.message || '扫描目录读取失败')
    scanRoots.value = asArray(body.roots).map(normalizeRoot).filter(root => root.path)
    allowedRoots.value = asArray(body.allowed_roots).map(item => String(item || '').trim()).filter(Boolean)
    limits.value = asObject(body.limits)
    rootWarnings.value = asArray(body.warnings).filter(Boolean)
    if (!rootsInitialized.value && !rootsTouched.value) {
      // 默认全选所有自动检测目录（同一 path 的不同媒体库也要分别选中）
      selectedRoots.value = scanRoots.value.filter(root => root.exists !== false).map(root => root.key)
      rootsInitialized.value = true
    }
    // 先清理旧快照按 path 造的临时 chip，再做 path→key 映射，避免 path key 被临时 chip 认成有效 key
    pruneManualRootDuplicates()
    reconcileSelectedRoots()
    ensureLegacySelectedChips()
  } catch (error) {
    rootsError.value = errorMessage(error, '扫描目录读取失败，请点击重试')
  } finally {
    rootsLoading.value = false
  }
}

function isRootSelected(key) {
  return selectedRootSet.value.has(key)
}

function toggleRoot(rootKey) {
  rootsTouched.value = true
  const index = selectedRoots.value.indexOf(rootKey)
  if (index >= 0) selectedRoots.value.splice(index, 1)
  else selectedRoots.value.push(rootKey)
}

function selectAllRoots() {
  rootsTouched.value = true
  selectedRoots.value = rootsList.value
    .filter(root => root.exists !== false)
    .map(root => root.key)
}

function clearRoots() {
  rootsTouched.value = true
  selectedRoots.value = []
}

function removeManualRoot(rootKey) {
  rootsTouched.value = true
  manualRoots.value = manualRoots.value.filter(root => root.key !== rootKey)
  selectedRoots.value = selectedRoots.value.filter(item => item !== rootKey)
}

function rootLabel(root) {
  return root?.name || baseName(root?.path) || root?.path || ''
}

function rootIcon(root) {
  if (root?.source === 'config') return 'mdi-folder-cog-outline'
  if (root?.source === 'allowed_roots') return 'mdi-folder-key-outline'
  if (root?.manual) return 'mdi-folder-plus-outline'
  return 'mdi-folder-multiple-outline'
}

// shared 目录：同一 path 还被哪些媒体库使用（后端 aliases 给出其它 name）
function rootSharedNames(root) {
  return uniqueValues([
    root?.name || baseName(root?.path),
    ...asArray(root?.aliases).map(item => String(item || '')),
  ])
}

function rootTooltip(root) {
  const lines = [root?.path || '']
  if (root?.media_type) lines.push(`类型：${root.media_type}`)
  if (root?.media_category) lines.push(`媒体分类：${root.media_category}`)
  if (root?.source) lines.push(`来源：${root.source}`)
  if (root?.exists === false) lines.push('目录不存在')
  if (root?.allowed === false) lines.push('不在允许的根目录内，加入队列前需调整配置')
  if (root?.manual) lines.push('手动添加')
  if (root?.shared) {
    lines.push(`同一目录同时被 ${rootSharedNames(root).join(' / ')} 媒体库使用`)
  }
  return lines.filter(Boolean).join('\n')
}

function onPickerConfirm(picked) {
  rootsTouched.value = true
  let added = 0
  for (const item of asArray(picked)) {
    const path = String(item || '').trim()
    if (!path) continue
    const existing = rootsList.value.filter(root => root.path === path)
    if (existing.length) {
      for (const root of existing) addSelectedRoot(root.key)
      continue
    }
    // 手动目录/文件用 path 作为 key
    const key = path
    if (!rootsList.value.some(root => root.key === key)) {
      manualRoots.value.push({
        path,
        name: baseName(path),
        key,
        media_type: '',
        media_category: '',
        storage: 'local',
        source: 'manual',
        priority: 999,
        allowed: rootAllowed(path),
        exists: true,
        shared: false,
        aliases: [],
        manual: true,
      })
      added += 1
    }
    addSelectedRoot(key)
  }
  if (added) scanNotice.value = { type: 'success', text: `已添加 ${added} 个手动目录/文件` }
}

// ---------------------------------------------------------------- 筛选条件
function numberOrNull(value) {
  const text = String(value ?? '').trim()
  if (!text) return null
  const number = Number(text)
  return Number.isFinite(number) ? number : null
}

function currentFilters() {
  return {
    min_resolution: filters.min_resolution || 'any',
    max_resolution: filters.max_resolution || 'any',
    min_fps: numberOrNull(filters.min_fps),
    max_fps: numberOrNull(filters.max_fps),
    min_bitrate: numberOrNull(filters.min_bitrate),
    max_bitrate: numberOrNull(filters.max_bitrate),
    codecs: asArray(filters.codecs).map(item => String(item)),
    hdr_only: Boolean(filters.hdr_only),
    keyword: String(filters.keyword || '').trim(),
  }
}

function applyPreset(preset) {
  Object.assign(filters, defaultFilters(), preset?.filters || {})
  scanError.value = ''
}

function resetFilters() {
  applyPreset({ filters: {} })
}

function validateFilters() {
  const payload = currentFilters()
  for (const key of ['min_fps', 'max_fps']) {
    const value = payload[key]
    if (value !== null && (value <= 0 || value > 240)) return '帧率需大于 0 且不超过 240'
  }
  for (const key of ['min_bitrate', 'max_bitrate']) {
    const value = payload[key]
    if (value !== null && value < 0) return '码率不能为负数'
  }
  if (payload.min_fps !== null && payload.max_fps !== null && payload.min_fps > payload.max_fps) {
    return '最小帧率不能大于最大帧率'
  }
  if (payload.min_bitrate !== null && payload.max_bitrate !== null
    && payload.min_bitrate > payload.max_bitrate) {
    return '最小码率不能大于最大码率'
  }
  if (payload.min_resolution !== 'any' && payload.max_resolution !== 'any'
    && RESOLUTION_RANKS[payload.min_resolution] > RESOLUTION_RANKS[payload.max_resolution]) {
    return '最小分辨率不能大于最大分辨率'
  }
  return ''
}

// ---------------------------------------------------------------- 扫描控制
function snapshotFilters(snapshot) {
  const data = asObject(snapshot?.filters)
  if (!Object.keys(data).length) return
  filters.min_resolution = data.min_resolution || 'any'
  filters.max_resolution = data.max_resolution || 'any'
  filters.min_fps = data.min_fps === null || data.min_fps === undefined ? '' : String(data.min_fps)
  filters.max_fps = data.max_fps === null || data.max_fps === undefined ? '' : String(data.max_fps)
  filters.min_bitrate = data.min_bitrate === null || data.min_bitrate === undefined ? '' : String(data.min_bitrate)
  filters.max_bitrate = data.max_bitrate === null || data.max_bitrate === undefined ? '' : String(data.max_bitrate)
  filters.codecs = asArray(data.codecs).map(item => String(item))
  filters.hdr_only = Boolean(data.hdr_only)
  filters.keyword = String(data.keyword || '')
}

function applySnapshot(snapshot) {
  const data = asObject(snapshot)
  if (!data.id && !data.status) return
  const previousId = scan.value?.id
  scan.value = data
  snapshotFilters(data)
  const roots = asArray(data.roots)
  ensureRootChips(roots)
  if (roots.length && !rootsTouched.value) {
    selectedRoots.value = rootsToKeys(roots)
  }
  if (previousId && previousId !== data.id) selected.value = []
  if (previousId !== data.id) {
    // 切换到新的扫描结果时回到后端默认顺序
    sortKey.value = ''
    sortDir.value = 'asc'
  }
  rootsInitialized.value = true
  reconcileSelectedRoots()
  ensureLegacySelectedChips()
}

// 目录对象 → start 请求的 roots 项；手动目录的 name 用 basename、媒体类型留空
function rootPayload(rootKey) {
  const root = rootsList.value.find(item => item.key === rootKey)
  if (!root) {
    const path = String(rootKey || '').trim()
    return { path, name: baseName(path), media_type: '', media_category: '' }
  }
  return {
    path: root.path,
    name: root.name || baseName(root.path),
    media_type: root.media_type || '',
    media_category: root.media_category || '',
  }
}

async function startScan() {
  if (!selectedRoots.value.length) {
    scanError.value = '请至少选择一个扫描目录'
    return
  }
  const validation = validateFilters()
  if (validation) {
    scanError.value = validation
    return
  }
  starting.value = true
  scanError.value = ''
  scanNotice.value = null
  try {
    const body = await apiPost(`${basePath.value}/scan/start`, {
      // 契约 C2：roots 传对象数组，保留媒体库名称/类型用于分组标签
      roots: selectedRoots.value.map(rootPayload),
      filters: currentFilters(),
    })
    if (!body || body.success === false) throw new Error(body?.message || '扫描启动失败')
    selected.value = []
    // 新扫描默认回到后端顺序，避免沿用上一次结果的排序状态
    sortKey.value = ''
    sortDir.value = 'asc'
    if (body.scan) applySnapshot(body.scan)
    scanNotice.value = { type: 'info', text: body.message || '扫描已开始' }
    if (isRunning.value) startPolling()
    else await fetchRows()
  } catch (error) {
    scanError.value = errorMessage(error, '扫描启动失败')
  } finally {
    starting.value = false
  }
}

function normalizeRemoteError(body) {
  return body?.message || body?.detail || ''
}

async function fetchRows() {
  const scanId = scan.value?.id
  if (!scanId || rowsLoading.value) return
  rowsLoading.value = true
  try {
    const body = await apiPost(`${basePath.value}/scan/status`, { scan_id: scanId, include_rows: true })
    if (!body || body.success === false) {
      const message = normalizeRemoteError(body)
      if (message && message !== '扫描任务不存在') scanError.value = message
      return
    }
    if (body.scan) {
      scan.value = asObject(body.scan)
      const available = new Set(resultRows.value.map(row => row.path))
      selected.value = selected.value.filter(path => available.has(path))
    }
  } catch (error) {
    scanError.value = errorMessage(error, '扫描结果读取失败')
  } finally {
    rowsLoading.value = false
  }
}

async function pollStatus() {
  const scanId = scan.value?.id
  if (!scanId || polling.value) return
  polling.value = true
  try {
    const body = await apiPost(`${basePath.value}/scan/status`, { scan_id: scanId, include_rows: false })
    if (!body || body.success === false) {
      stopPolling()
      const message = normalizeRemoteError(body)
      if (message && message !== '扫描任务不存在') scanError.value = message
      return
    }
    if (!body.scan) {
      stopPolling()
      return
    }
    scan.value = asObject(body.scan)
    if (!isRunning.value) {
      stopPolling()
      await fetchRows()
    }
  } catch (error) {
    // 单次轮询失败不打断界面，等待下一次轮询
    scanError.value = errorMessage(error, '扫描状态读取失败')
  } finally {
    polling.value = false
  }
}

function startPolling() {
  stopPolling()
  pollTimer = setInterval(pollStatus, POLL_INTERVAL)
}

function stopPolling() {
  if (pollTimer) clearInterval(pollTimer)
  pollTimer = null
}

async function cancelScan() {
  const scanId = scan.value?.id
  if (!scanId || cancelling.value) return
  cancelling.value = true
  scanError.value = ''
  try {
    const body = await apiPost(`${basePath.value}/scan/cancel`, { scan_id: scanId })
    if (!body || body.success === false) throw new Error(body?.message || '取消扫描失败')
    scanNotice.value = { type: 'warning', text: body.message || '正在停止扫描' }
    await pollStatus()
  } catch (error) {
    scanError.value = errorMessage(error, '取消扫描失败')
  } finally {
    cancelling.value = false
  }
}

async function restoreStatus() {
  if (statusLoading.value) return
  statusLoading.value = true
  try {
    const body = await apiPost(`${basePath.value}/scan/status`, { include_rows: false })
    // 从未扫描/旧任务已失效时静默忽略，不打扰用户
    if (!body || body.success === false) return
    if (!body.scan) return
    applySnapshot(body.scan)
    if (isRunning.value) startPolling()
    else await fetchRows()
  } catch (error) {
    // 恢复历史状态失败时不打断目录选择
  } finally {
    statusLoading.value = false
  }
}

// ---------------------------------------------------------------- 结果选择
function toggleRow(path, value) {
  if (!path) return
  if (value) {
    if (!selectedSet.value.has(path)) selected.value.push(path)
  } else {
    selected.value = selected.value.filter(item => item !== path)
  }
}

function selectAllRows(value) {
  if (value) selected.value = resultRows.value.map(row => row.path).filter(Boolean)
  else selected.value = []
}

// 分组选择：组头/组表头的全选只影响本组，全局全选仍跨所有组
function groupSelected(group) {
  const rows = asArray(group?.rows).filter(row => row?.path)
  return rows.length > 0 && rows.every(row => selectedSet.value.has(row.path))
}

function groupIndeterminate(group) {
  const rows = asArray(group?.rows).filter(row => row?.path)
  return rows.some(row => selectedSet.value.has(row.path)) && !groupSelected(group)
}

function groupSelectedCount(group) {
  return asArray(group?.rows).filter(row => row?.path && selectedSet.value.has(row.path)).length
}

function toggleGroup(group, value) {
  const paths = asArray(group?.rows).map(row => row?.path).filter(Boolean)
  if (value) {
    for (const path of paths) {
      if (!selectedSet.value.has(path)) selected.value.push(path)
    }
  } else {
    const remove = new Set(paths)
    selected.value = selected.value.filter(path => !remove.has(path))
  }
}

function addSelected() {
  if (!selected.value.length) return
  emit('add', selected.value.slice())
  close()
}

// ---------------------------------------------------------------- 展示辅助
function bitrateText(row) {
  const text = String(row?.bit_rate_text || '').trim()
  if (text) return text
  const bitRate = asNumber(row?.bit_rate, 0)
  if (bitRate <= 0) return '-'
  const mbps = bitRate / 1e6
  return `${mbps.toFixed(mbps >= 10 ? 1 : 2)} Mbps`
}

function fpsText(row) {
  const text = String(row?.fps_text || '').trim()
  if (text) return text
  const value = Number(row?.fps)
  return Number.isFinite(value) && value > 0 ? String(value) : '-'
}

function resolutionChip(row) {
  return ['2160p', '1440p'].includes(row?.resolution_class) ? String(row?.resolution_label || '') : ''
}

function sizeText(row) {
  return row?.size_text || formatSize(row?.size)
}

function durationText(row) {
  return row?.duration_text || formatDuration(row?.duration)
}

// ---------------------------------------------------------------- 弹窗生命周期
function updateSmallScreen() {
  isSmall.value = window.innerWidth < 720
}

function openDialog() {
  updateSmallScreen()
  scanError.value = ''
  rootsTouched.value = false
  sortKey.value = ''
  sortDir.value = 'asc'
  loadRoots()
  restoreStatus()
}

function close() {
  stopPolling()
  emit('update:modelValue', false)
}

function onDialogToggle(value) {
  if (!value) stopPolling()
  emit('update:modelValue', value)
}

watch(() => props.modelValue, opened => {
  if (opened) openDialog()
  else stopPolling()
})

onMounted(() => {
  if (props.modelValue) openDialog()
})

onBeforeUnmount(stopPolling)
</script>

<template>
  <VDialog
    :model-value="modelValue"
    :fullscreen="isSmall"
    max-width="86rem"
    scrollable
    @update:model-value="onDialogToggle"
  >
    <VCard class="vt-scan-dialog">
      <VToolbar color="primary" density="comfortable">
        <VToolbarTitle>媒体库筛选</VToolbarTitle>
        <VSpacer />
        <VBtn icon="mdi-close" variant="text" aria-label="关闭" @click="close" />
      </VToolbar>

      <VCardText class="vt-scan-body">
        <!-- 扫描目录 -->
        <div class="vt-scan-section">
          <div class="vt-section-head">
            <VIcon icon="mdi-folder-multiple-outline" size="18" class="me-1" />
            <span class="vt-section-title">扫描目录</span>
            <VChip size="x-small" variant="tonal" color="info">已选 {{ selectedRoots.length }}</VChip>
            <VSpacer />
            <VBtn size="small" variant="text" prepend-icon="mdi-select-all" @click="selectAllRoots">
              全选媒体库
            </VBtn>
            <VBtn
              size="small"
              variant="text"
              prepend-icon="mdi-eraser"
              :disabled="!selectedRoots.length"
              @click="clearRoots"
            >
              清空目录
            </VBtn>
            <VBtn
              size="small"
              variant="tonal"
              prepend-icon="mdi-folder-search-outline"
              @click="pickerOpen = true"
            >
              选择其他文件夹
            </VBtn>
          </div>

          <VAlert v-if="rootsError" type="warning" variant="tonal" density="compact" class="mt-2">
            {{ rootsError }}
            <template #append>
              <VBtn size="small" variant="text" @click="loadRoots">重试</VBtn>
            </template>
          </VAlert>
          <VProgressLinear v-if="rootsLoading" indeterminate color="primary" class="mt-2" />

          <div v-if="rootsList.length" class="vt-scan-roots">
            <!--
              注意：不要用 VChip 的 :model-value 表达“选中”——Vuetify 3.7 的 VChip
              modelValue 默认 true 且为 false 时整个 chip 渲染成注释节点（不可见）。
              这里用 variant/class + 勾选图标表达选中状态。
            -->
            <VChip
              v-for="root in rootsList"
              :key="root.key"
              :color="root.allowed === false ? 'warning' : 'primary'"
              :variant="isRootSelected(root.key) ? 'flat' : 'tonal'"
              :closable="root.manual"
              class="vt-root-chip"
              :class="{
                'vt-root-chip--selected': isRootSelected(root.key),
                'vt-root-chip--idle': !isRootSelected(root.key),
              }"
              :title="rootTooltip(root)"
              @click="toggleRoot(root.key)"
              @click:close="removeManualRoot(root.key)"
            >
              <VIcon start size="16" :icon="rootIcon(root)" />
              {{ rootLabel(root) }}
              <VIcon v-if="root.shared" end size="14" icon="mdi-link-variant" class="ms-1" />
              <VIcon v-if="isRootSelected(root.key)" end size="16" icon="mdi-check" class="ms-1" />
              <VIcon v-if="root.allowed === false" end size="14" icon="mdi-alert-outline" class="ms-1" />
            </VChip>
          </div>
          <div v-else-if="!rootsLoading && !rootsError" class="text-caption text-medium-emphasis mt-2">
            未检测到可用的媒体库目录；可点击“选择其他文件夹”手动添加扫描目录或视频文件。
          </div>

          <VAlert
            v-for="(warning, index) in rootWarnings"
            :key="`root-warning-${index}`"
            type="warning"
            variant="tonal"
            density="compact"
            class="mt-2"
            :text="warning"
          />
          <VAlert
            v-if="disallowedSelected.length"
            type="warning"
            variant="tonal"
            density="compact"
            class="mt-2"
          >
            所选目录中有 {{ disallowedSelected.length }} 个不在“允许的根目录”内（仍可扫描）：
            {{ disallowedSelected.map(root => root.path).join('、') }}。加入转码队列前需要在配置页的“允许的根目录”中添加这些目录。
          </VAlert>
          <div v-if="limitsText" class="text-caption text-medium-emphasis mt-2">{{ limitsText }}</div>
        </div>

        <VDivider class="my-4" />

        <!-- 筛选条件 -->
        <div class="vt-scan-section">
          <div class="vt-section-head">
            <VIcon icon="mdi-filter-variant" size="18" class="me-1" />
            <span class="vt-section-title">筛选条件</span>
            <span class="text-caption text-medium-emphasis">默认不做限制，扫描后匹配全部视频</span>
            <VSpacer />
            <VBtn
              v-for="preset in PRESETS"
              :key="preset.key"
              size="small"
              variant="tonal"
              class="vt-preset-btn"
              @click="applyPreset(preset)"
            >
              {{ preset.title }}
            </VBtn>
          </div>

          <VRow dense class="mt-1">
            <VCol cols="6" sm="3" md="2">
              <VSelect
                v-model="filters.min_resolution"
                :items="RESOLUTION_OPTIONS"
                label="最小分辨率"
                density="compact"
                hide-details
              />
            </VCol>
            <VCol cols="6" sm="3" md="2">
              <VSelect
                v-model="filters.max_resolution"
                :items="RESOLUTION_OPTIONS"
                label="最大分辨率"
                density="compact"
                hide-details
              />
            </VCol>
            <VCol cols="6" sm="3" md="2">
              <VTextField
                v-model.number="filters.min_bitrate"
                label="最小码率（Mbps）"
                type="number"
                min="0"
                step="0.1"
                density="compact"
                hide-details
              />
            </VCol>
            <VCol cols="6" sm="3" md="2">
              <VTextField
                v-model.number="filters.max_bitrate"
                label="最大码率（Mbps）"
                type="number"
                min="0"
                step="0.1"
                density="compact"
                hide-details
              />
            </VCol>
            <VCol cols="6" sm="3" md="2">
              <VTextField
                v-model.number="filters.min_fps"
                label="最小帧率（fps）"
                type="number"
                min="0"
                step="0.001"
                density="compact"
                hide-details
              />
            </VCol>
            <VCol cols="6" sm="3" md="2">
              <VTextField
                v-model.number="filters.max_fps"
                label="最大帧率（fps）"
                type="number"
                min="0"
                step="0.001"
                density="compact"
                hide-details
              />
            </VCol>
          </VRow>
          <div class="text-caption text-medium-emphasis mt-1">
            码率指整体平均码率（format bit_rate，缺失时回退视频流码率）；分辨率按 4K / 2K / 1080p 等级比较。
          </div>

          <VRow dense class="mt-2">
            <VCol cols="12" sm="6" md="4">
              <VSelect
                v-model="filters.codecs"
                :items="CODEC_OPTIONS"
                label="视频编码（可多选，不选=不限）"
                multiple
                chips
                closable-chips
                density="compact"
                hide-details
              />
            </VCol>
            <VCol cols="12" sm="6" md="4">
              <VTextField
                v-model="filters.keyword"
                label="文件名/路径关键词"
                placeholder="例如：HDR、2024、Season 01"
                clearable
                density="compact"
                hide-details
                prepend-inner-icon="mdi-magnify"
              />
            </VCol>
            <VCol cols="12" sm="6" md="2">
              <VSwitch v-model="filters.hdr_only" label="仅 HDR" density="compact" hide-details color="warning" />
            </VCol>
            <VCol cols="12" sm="6" md="2" class="d-flex align-center">
              <VBtn variant="text" size="small" prepend-icon="mdi-restore" @click="resetFilters">重置筛选</VBtn>
            </VCol>
          </VRow>
        </div>

        <VDivider class="my-4" />

        <!-- 扫描控制 -->
        <div class="vt-scan-section">
          <div class="vt-section-head">
            <VIcon icon="mdi-magnify-scan" size="18" class="me-1" />
            <span class="vt-section-title">扫描控制</span>
            <VChip v-if="scan" size="x-small" variant="tonal" :color="scanStatusColor">
              {{ scan.status_text || scan.status }}
            </VChip>
            <VSpacer />
            <VBtn
              color="primary"
              prepend-icon="mdi-magnify-scan"
              :loading="starting"
              :disabled="!selectedRoots.length || isRunning"
              @click="startScan"
            >
              开始扫描
            </VBtn>
            <VBtn
              v-if="isRunning"
              color="warning"
              variant="tonal"
              prepend-icon="mdi-stop"
              :loading="cancelling"
              @click="cancelScan"
            >
              取消扫描
            </VBtn>
          </div>
          <div v-if="!selectedRoots.length" class="text-caption text-warning mt-1">
            请先在上方选择至少一个扫描目录
          </div>

          <VAlert v-if="scanError" type="error" variant="tonal" density="compact" closable class="mt-2" @click:close="scanError = ''">
            {{ scanError }}
          </VAlert>
          <VAlert v-if="scanNotice" :type="scanNotice.type" variant="tonal" density="compact" closable class="mt-2" @click:close="scanNotice = null">
            {{ scanNotice.text }}
          </VAlert>

          <div v-if="isRunning" class="vt-scan-progress mt-3">
            <VProgressLinear :model-value="progressValue" color="primary" height="8" rounded striped />
            <div class="text-caption mt-2">{{ progressValue }}% · {{ phaseText }} · {{ progressText }}</div>
            <div v-if="scan.current_path" class="vt-path text-caption text-medium-emphasis mt-1">
              当前：{{ scan.current_path }}
            </div>
          </div>
        </div>

        <!-- 扫描结果 -->
        <template v-if="showResults">
          <VDivider class="my-4" />
          <div class="vt-scan-section">
            <div class="vt-section-head">
              <VIcon icon="mdi-format-list-checks" size="18" class="me-1" />
              <span class="vt-section-title">筛选结果</span>
              <VChip v-if="scan?.status_text" size="x-small" variant="tonal" :color="scanStatusColor">
                {{ scan.status_text }}
              </VChip>
              <VSpacer />
              <VChip size="small" variant="tonal" color="primary">已选 {{ selected.length }}</VChip>
            </div>

            <div class="vt-scan-summary mt-1">
              <span class="text-body-2">{{ resultSummary }}</span>
              <VChip v-if="scan?.truncated" size="x-small" color="warning" variant="tonal">
                文件数已达上限，部分文件未扫描
              </VChip>
              <VChip v-if="scan?.results_truncated" size="x-small" color="warning" variant="tonal">
                匹配数已达上限
              </VChip>
              <VChip v-if="scan?.cancel_requested" size="x-small" color="warning" variant="tonal">取消中</VChip>
              <span v-if="scan?.elapsed" class="text-caption text-medium-emphasis">耗时 {{ scan.elapsed }} 秒</span>
            </div>
            <div v-if="scan?.filters_text" class="text-caption text-medium-emphasis mt-1">
              筛选条件：{{ scan.filters_text }}
            </div>
            <div v-for="(warning, index) in asArray(scan?.warnings)" :key="`scan-warning-${index}`" class="text-caption text-warning mt-1">
              • {{ warning }}
            </div>
            <VAlert
              v-if="scan?.status === 'failed'"
              type="error"
              variant="tonal"
              density="compact"
              class="mt-2"
              :text="scan?.message || '扫描失败'"
            />
            <VAlert
              v-else-if="scan?.status === 'cancelled' && scan?.message"
              type="warning"
              variant="tonal"
              density="compact"
              class="mt-2"
              :text="scan.message"
            />

            <VAlert
              v-if="!resultRows.length"
              type="info"
              variant="tonal"
              density="compact"
              class="mt-2"
              text="没有匹配的影视文件；可放宽筛选条件后重新扫描。"
            />

            <template v-else>
              <div class="vt-result-head mt-2">
                <VCheckbox
                  :model-value="allSelected"
                  :indeterminate="someSelected && !allSelected"
                  density="compact"
                  hide-details
                  label="全选"
                  @update:model-value="selectAllRows"
                />
                <VBtn size="small" variant="tonal" prepend-icon="mdi-check-all" @click="selectAllRows(true)">
                  全选（{{ resultRows.length }}）
                </VBtn>
                <VBtn
                  size="small"
                  variant="text"
                  prepend-icon="mdi-close-box-multiple-outline"
                  :disabled="!selected.length"
                  @click="selectAllRows(false)"
                >
                  清空选择
                </VBtn>
                <span class="text-caption text-medium-emphasis">
                  已选 {{ selected.length }} / 共 {{ resultRows.length }}
                </span>
                <VSpacer />
                <VProgressLinear v-if="rowsLoading" indeterminate color="primary" class="vt-rows-loading" />
              </div>

              <div
                v-for="group in displayGroups"
                :key="group.key"
                class="vt-result-group"
                :data-group-key="group.key"
              >
                <!-- 分组头：单组也显示，便于确认文件归属的媒体库/目录 -->
                <div v-if="hasGroupData" class="vt-group-head">
                  <VCheckbox
                    :model-value="groupSelected(group)"
                    :indeterminate="groupIndeterminate(group)"
                    density="compact"
                    hide-details
                    :aria-label="`全选 ${group.label}`"
                    @update:model-value="value => toggleGroup(group, value)"
                  />
                  <span class="vt-group-label">{{ group.label }}</span>
                  <VChip size="x-small" variant="tonal" color="primary">
                    {{ group.rows.length }} 个视频
                  </VChip>
                  <span v-if="group.path" class="vt-path text-caption text-medium-emphasis">
                    {{ group.path }}
                  </span>
                  <VChip v-if="group.media_type" size="x-small" variant="tonal" color="info">
                    {{ group.media_type }}
                  </VChip>
                  <VSpacer />
                  <span class="text-caption text-medium-emphasis">
                    已选 {{ groupSelectedCount(group) }} / {{ group.rows.length }}
                  </span>
                </div>

                <div class="vt-table-wrap" :class="hasGroupData ? 'mt-1' : 'mt-2'">
                  <VTable density="compact" hover class="vt-scan-table">
                    <thead>
                      <tr>
                        <th class="text-center" style="width: 48px;" scope="col">
                          <VCheckbox
                            v-if="hasGroupData"
                            :model-value="groupSelected(group)"
                            :indeterminate="groupIndeterminate(group)"
                            density="compact"
                            hide-details
                            :aria-label="`全选 ${group.label}`"
                            @update:model-value="value => toggleGroup(group, value)"
                          />
                          <VCheckbox
                            v-else
                            :model-value="allSelected"
                            :indeterminate="someSelected && !allSelected"
                            density="compact"
                            hide-details
                            @update:model-value="selectAllRows"
                          />
                        </th>
                        <th class="text-start" scope="col" :aria-sort="ariaSort('name')">
                          <button
                            type="button"
                            class="vt-sort-btn"
                            data-sort-key="name"
                            :data-sort-icon="sortIcon('name')"
                            :title="sortTitle('name', '文件')"
                            :aria-label="sortTitle('name', '文件')"
                            @click="toggleSort('name')"
                          >
                            <span>文件</span>
                            <VIcon size="14" class="vt-sort-icon" :icon="sortIcon('name')" />
                          </button>
                        </th>
                        <th class="text-start" style="width: 150px;" scope="col">分辨率</th>
                        <th class="text-start" style="width: 100px;" scope="col">帧率</th>
                        <th class="text-start" style="width: 120px;" scope="col">码率</th>
                        <th class="text-start" style="width: 100px;" scope="col" :aria-sort="ariaSort('size')">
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
                            <VIcon size="14" class="vt-sort-icon" :icon="sortIcon('size')" />
                          </button>
                        </th>
                        <th class="text-start" style="width: 100px;" scope="col">时长</th>
                        <th class="text-start" style="width: 160px;" scope="col" :aria-sort="ariaSort('modify_time')">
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
                            <VIcon size="14" class="vt-sort-icon" :icon="sortIcon('modify_time')" />
                          </button>
                        </th>
                        <th class="text-start" style="width: 170px;" scope="col">编码</th>
                      </tr>
                    </thead>
                    <tbody>
                    <tr
                      v-for="row in group.rows"
                      :key="row.path"
                      :data-row-path="row.path"
                      :data-row-name="row.name || baseName(row.path)"
                    >
                      <td class="text-center">
                        <VCheckbox
                          :model-value="selectedSet.has(row.path)"
                          density="compact"
                          hide-details
                          @update:model-value="value => toggleRow(row.path, value)"
                        />
                      </td>
                      <td class="vt-path-cell">
                        <div class="text-body-2">{{ row.name || baseName(row.path) }}</div>
                        <div class="vt-path text-caption text-medium-emphasis">
                          {{ row.directory || parentPath(row.path) }}
                        </div>
                      </td>
                      <td>
                        <div class="text-body-2">{{ row.resolution || '-' }}</div>
                        <VChip
                          v-if="resolutionChip(row)"
                          size="x-small"
                          variant="tonal"
                          color="warning"
                          class="mt-1"
                        >
                          {{ resolutionChip(row) }}
                        </VChip>
                      </td>
                      <td class="text-body-2">{{ fpsText(row) }}</td>
                      <td class="text-body-2">{{ bitrateText(row) }}</td>
                      <td class="text-body-2">{{ sizeText(row) }}</td>
                      <td class="text-body-2">{{ durationText(row) }}</td>
                      <td class="text-body-2 vt-cell-modify-time">{{ formatTime(row.modify_time) }}</td>
                      <td>
                        <VChip size="x-small" variant="tonal" color="info">{{ row.codec_label || row.codec || '-' }}</VChip>
                        <VChip v-if="row.hdr" size="x-small" variant="tonal" color="warning" class="ms-1">HDR</VChip>
                        <div v-if="row.bit_depth && row.bit_depth !== 8" class="text-caption text-medium-emphasis mt-1">
                          {{ row.bit_depth }}-bit
                        </div>
                      </td>
                    </tr>
                  </tbody>
                  </VTable>
                </div>
              </div>

            </template>

            <VExpansionPanels v-if="scanErrors.length" variant="accordion" class="mt-3">
              <VExpansionPanel>
                <VExpansionPanelTitle>
                  <VIcon icon="mdi-alert-circle-outline" size="18" class="me-2" />
                  查看无法读取的文件（{{ failedCount }}）
                </VExpansionPanelTitle>
                <VExpansionPanelText>
                  <div v-for="(item, index) in scanErrors" :key="`${item.path}-${index}`" class="vt-scan-error">
                    <div class="vt-path text-body-2">{{ item.path }}</div>
                    <div class="text-caption text-error">{{ item.message || '-' }}</div>
                  </div>
                  <div v-if="failedCount > scanErrors.length" class="text-caption text-medium-emphasis mt-2">
                    仅显示前 {{ scanErrors.length }} 条，共 {{ failedCount }} 个文件无法读取。
                  </div>
                </VExpansionPanelText>
              </VExpansionPanel>
            </VExpansionPanels>
          </div>
        </template>
      </VCardText>

      <VDivider />
      <VCardActions class="vt-scan-actions">
        <span class="text-caption text-medium-emphasis">
          已选 {{ selected.length }} / {{ resultRows.length }} 个视频
          <template v-if="isRunning"> · 扫描仍在进行，可先关闭弹窗</template>
        </span>
        <VSpacer />
        <VBtn variant="text" @click="close">取消</VBtn>
        <VBtn
          color="primary"
          prepend-icon="mdi-playlist-plus"
          :disabled="!selected.length"
          @click="addSelected"
        >
          添加所选（{{ selected.length }}）到转码列表
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>

  <FilePickerDialog
    v-model="pickerOpen"
    :api="api"
    :initial-path="pickerInitialPath"
    @confirm="onPickerConfirm"
  />
</template>

<style scoped>
.vt-scan-dialog {
  display: flex;
  flex-direction: column;
  max-height: 100%;
}

.vt-scan-body {
  max-height: 68vh;
  overflow-y: auto;
}

.vt-scan-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.vt-section-head {
  align-items: center;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.vt-section-title {
  font-size: 0.95rem;
  font-weight: 600;
}

.vt-scan-roots {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.vt-root-chip {
  cursor: pointer;
  max-width: 100%;
}

/* 未选中的目录降低视觉权重，但仍可点击选中（不能用 VChip 的 model-value，那会隐藏 chip） */
.vt-root-chip--idle {
  opacity: 0.72;
}

.vt-root-chip--selected {
  font-weight: 600;
}

.vt-preset-btn {
  text-transform: none;
}

.vt-scan-summary {
  align-items: center;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.vt-scan-progress {
  width: 100%;
}

.vt-result-head {
  align-items: center;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.vt-result-group {
  display: flex;
  flex-direction: column;
  margin-top: 12px;
}

.vt-group-head {
  align-items: center;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 2px 2px 4px;
}

.vt-group-label {
  font-size: 0.92rem;
  font-weight: 600;
}

.vt-rows-loading {
  max-width: 220px;
}

.vt-table-wrap {
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  border-radius: 8px;
  overflow-x: auto;
}

.vt-scan-table th {
  font-size: 0.75rem;
  white-space: nowrap;
}

.vt-scan-table td {
  vertical-align: top;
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

.vt-path-cell {
  max-width: 520px;
}

.vt-path {
  word-break: break-all;
}

.vt-scan-error {
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  padding: 6px 0;
}

.vt-scan-error:last-child {
  border-bottom: none;
}

.vt-scan-actions {
  gap: 8px;
}
</style>
