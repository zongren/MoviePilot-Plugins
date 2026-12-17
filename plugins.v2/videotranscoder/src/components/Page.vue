<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import ConfirmDialog from './ConfirmDialog.vue'
import FilePickerDialog from './FilePickerDialog.vue'
import ScanDialog from './ScanDialog.vue'
import {
  asArray,
  asNumber,
  asObject,
  baseName,
  errorMessage,
  formatDuration,
  formatEta,
  formatPercent,
  formatSize,
  formatTime,
  isVideoFile,
  parentPath,
  splitPathLines,
  statusColor,
  unwrapResponse,
} from '../provider'

/**
 * 视频转码管理页。
 *
 * 数据全部来自插件 API：
 *  - GET  plugin/{id}/capabilities          ffmpeg/GPU/NVENC 能力
 *  - POST plugin/{id}/capabilities/refresh  强制重新检测
 *  - POST plugin/{id}/probe                 读取视频信息、预览方案
 *  - GET  plugin/{id}/jobs                  队列与进度
 *  - POST plugin/{id}/jobs/add              添加任务
 *  - POST plugin/{id}/job/cancel|retry|remove
 *  - POST plugin/{id}/jobs/cancel|remove    批量/全部取消或移除任务
 *  - POST plugin/{id}/jobs/clear
 */
const props = defineProps({
  api: { type: Object, default: () => ({}) },
  initialConfig: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'VideoTranscoder' },
  nativeSubscribe: { type: Function, default: null },
  showSwitch: { type: Boolean, default: true },
})

const emit = defineEmits(['close', 'switch'])

const INITIAL_OPTIONS = {
  container: 'mkv',
  codec: 'hevc',
  video_mode: 'encode',
  quality_mode: 'crf',
  quality: 23,
  preset: 'medium',
  resolution: 'keep',
  custom_width: 0,
  fps: 'keep',
  fps_custom: '',
  audio_codec: 'copy',
  audio_bitrate: 192,
  audio_streams: 'all',
  subtitle_mode: 'copy',
  pixel_format: 'auto',
  hdr: 'keep',
  acceleration: 'auto',
  hw_decode: 'auto',
  output_mode: 'sibling',
  output_dir: '',
  // 默认：文件名后缀留空 + 成功后删除源文件 = 同目录原地替换（校验通过后原子替换）
  filename_suffix: '',
  remove_source: true,
  overwrite_existing: false,
}

const CONTAINER_OPTIONS = [
  { title: 'MKV（推荐，字幕/多音轨兼容好）', value: 'mkv' },
  { title: 'MP4（移动端/网页兼容好）', value: 'mp4' },
]
const QUALITY_MODE_OPTIONS = [
  { title: '恒定质量（CRF / CQ）', value: 'crf' },
  { title: '平均码率', value: 'bitrate' },
]
const PRESET_OPTIONS = [
  { title: '很快（体积优先）', value: 'veryfast' },
  { title: '快', value: 'fast' },
  { title: '中等（推荐）', value: 'medium' },
  { title: '慢（质量优先）', value: 'slow' },
  { title: '很慢（最慢，质量最好）', value: 'veryslow' },
]
const RESOLUTION_OPTIONS = [
  { title: '保持源分辨率', value: 'keep' },
  { title: '2160p（4K）', value: '2160p' },
  { title: '1440p（2K）', value: '1440p' },
  { title: '1080p', value: '1080p' },
  { title: '720p', value: '720p' },
  { title: '480p', value: '480p' },
  { title: '自定义宽度', value: 'custom' },
]
const FPS_OPTIONS = [
  { title: '保持源帧率', value: 'keep' },
  { title: '60 fps', value: '60' },
  { title: '59.94 fps', value: '59.94' },
  { title: '50 fps', value: '50' },
  { title: '30 fps', value: '30' },
  { title: '29.97 fps', value: '29.97' },
  { title: '25 fps', value: '25' },
  { title: '24 fps', value: '24' },
  { title: '23.976 fps', value: '23.976' },
  { title: '自定义', value: 'custom' },
]
const PIXEL_FORMAT_OPTIONS = [
  { title: '自动（保持源位深）', value: 'auto' },
  { title: '8-bit', value: '8bit' },
  { title: '10-bit（HEVC/AV1）', value: '10bit' },
]
const HDR_OPTIONS = [
  { title: '保留 HDR（尽量原样传递）', value: 'keep' },
  { title: 'HDR → SDR 色调映射（CPU，较慢）', value: 'tonemap' },
]
const AUDIO_CODEC_OPTIONS = [
  { title: '复制原音频', value: 'copy' },
  { title: 'AAC', value: 'aac' },
  { title: 'AC3', value: 'ac3' },
  { title: 'EAC3', value: 'eac3' },
  { title: 'Opus', value: 'opus' },
  { title: 'FLAC（仅 MKV）', value: 'flac' },
]
const AUDIO_STREAM_OPTIONS = [
  { title: '全部音轨', value: 'all' },
  { title: '仅第一条', value: 'first' },
]
const SUBTITLE_OPTIONS = [
  { title: '复制字幕（MP4 自动转文本字幕）', value: 'copy' },
  { title: '不保留字幕', value: 'drop' },
]
const ACCELERATION_OPTIONS = [
  { title: '自动（GPU 优先，失败回退 CPU）', value: 'auto' },
  { title: '仅 NVENC（失败即报错）', value: 'nvenc' },
  { title: '仅 CPU', value: 'cpu' },
]
const HW_DECODE_OPTIONS = [
  { title: '自动（NVDEC 可用时）', value: 'auto' },
  { title: '仅 CPU 解码', value: 'cpu' },
]
const OUTPUT_MODE_OPTIONS = [
  { title: '源文件同目录', value: 'sibling' },
  { title: '指定目录', value: 'directory' },
]
const VIDEO_MODE_OPTIONS = [
  { title: '重新编码视频（默认）', value: 'encode' },
  { title: '复制原视频流（不重新编码，可只转音频）', value: 'copy' },
]

// 管理页标签页：默认第一个“运行环境与硬件加速”
const TABS = [
  { value: 'environment', title: '运行环境与硬件加速', icon: 'mdi-expansion-card' },
  { value: 'create', title: '新建转码任务', icon: 'mdi-filmstrip-box-multiple' },
  { value: 'jobs', title: '任务队列', icon: 'mdi-progress-clock' },
]

// 任务队列每页条数可选项（纯前端分页）
const PAGE_SIZE_OPTIONS = [10, 20, 50, 100]

const basePath = computed(() => `plugin/${props.pluginId}`)
const options = reactive({ ...INITIAL_OPTIONS })
const defaults = reactive({ ...INITIAL_OPTIONS })

const caps = ref({})
const capsLoaded = ref(false)
const capsLoading = ref(false)
const optionsInitialized = ref(false)

const jobs = ref([])
const summary = reactive({ total: 0, queued: 0, running: 0, completed: 0, failed: 0, cancelled: 0 })
const queue = reactive({ active: 0, concurrency: 1, running: false, enabled: true })

const pathsText = ref('')
const probed = ref([])
const probeLoading = ref(false)
const submitting = ref(false)
const actionJobId = ref('')
const pickerOpen = ref(false)
const scanOpen = ref(false)
const activeTab = ref('environment')
const jobsPage = ref(1)
const jobsPerPage = ref(20)
const autoRefresh = ref(true)
const refreshing = ref(false)

const errors = reactive({ caps: '', jobs: '', probe: '', create: '', action: '' })
const notice = ref(null)

// 任务队列多选（仅保存 id；刷新后自动剔除已不存在的任务）
const selectedJobIds = ref([])

// 自定义确认弹窗状态（替换浏览器原生确认框）
const confirmDialog = reactive({
  open: false,
  title: '',
  message: '',
  items: [],
  warnings: [],
  confirmText: '确定',
  confirmColor: 'error',
  loading: false,
  error: '',
})
let pendingConfirmAction = null

const JOB_CANCELLABLE_STATUSES = ['queued', 'running']
const JOB_FINISHED_STATUSES = ['completed', 'failed', 'cancelled']

let refreshTimer = null

// ---------------------------------------------------------------- 派生状态
const gpu = computed(() => asObject(caps.value.gpu))
const ffmpegInfo = computed(() => asObject(caps.value.ffmpeg))
const ffprobeInfo = computed(() => asObject(caps.value.ffprobe))
const nvenc = computed(() => asObject(caps.value.nvenc))
const cpuEncoders = computed(() => asObject(caps.value.cpu))
const capWarnings = computed(() => asArray(caps.value.warnings).filter(Boolean))
const capNotes = computed(() => asArray(caps.value.notes).filter(Boolean))
const gpuDevices = computed(() => asArray(gpu.value.devices))
const gpuName = computed(() => gpuDevices.value[0]?.name || '未检测到 NVIDIA GPU')
const ffmpegVersion = computed(() => ffmpegInfo.value.version || '不可用')
const ffprobeVersion = computed(() => ffprobeInfo.value.version || '不可用')
const nvencCodecs = computed(() => asArray(caps.value.available_nvenc_codecs))
const nvidiaAvailable = computed(() => nvencCodecs.value.length > 0)
const detectedAt = computed(() => asNumber(caps.value.detected_at))

const paths = computed(() => splitPathLines(pathsText.value))
const pickerInitialPath = computed(() => {
  const first = paths.value[0] || ''
  if (!first) return ''
  const name = baseName(first)
  return isVideoFile(name) ? parentPath(first) : first
})

const providerEnabled = computed(() => queue.enabled !== false)
const copyVideo = computed(() => options.video_mode === 'copy')
const suffixEmpty = computed(() => !String(options.filename_suffix || '').trim())
// 文件名后缀为空 + 成功后删除源文件 + 同目录 = 原地替换源文件（同名）
const inplaceReplace = computed(() => (
  options.remove_source
  && options.output_mode === 'sibling'
  && suffixEmpty.value
))
const canSubmit = computed(() => providerEnabled.value && paths.value.length > 0 && !submitting.value)

// ---------------------------------------------------------------- 任务队列分页（纯前端）
// 后端 /jobs 一次返回全部记录（keep_history 上限 1000），这里只对渲染做分页。
const jobsPerPageSize = computed(() => Math.max(1, asNumber(jobsPerPage.value, 20)))
const jobsPageCount = computed(() => Math.max(1, Math.ceil(jobs.value.length / jobsPerPageSize.value)))
// 当前页经过收敛后的实际页码，避免数据刷新后越界出现空白页
const jobsCurrentPage = computed(() => Math.min(Math.max(1, asNumber(jobsPage.value, 1)), jobsPageCount.value))
const pagedJobs = computed(() => {
  const start = (jobsCurrentPage.value - 1) * jobsPerPageSize.value
  return jobs.value.slice(start, start + jobsPerPageSize.value)
})
const jobsPageStart = computed(() => (jobs.value.length
  ? (jobsCurrentPage.value - 1) * jobsPerPageSize.value + 1
  : 0))
const jobsPageEnd = computed(() => Math.min(
  jobs.value.length,
  jobsCurrentPage.value * jobsPerPageSize.value,
))

// ---------------------------------------------------------------- 任务队列多选与批量操作
function isCancellableJob(job) {
  return Boolean(job) && JOB_CANCELLABLE_STATUSES.includes(job.status)
}

function isRemovableJob(job) {
  return Boolean(job) && job.status !== 'running'
}

function jobDisplayName(job) {
  return baseName(job?.source) || String(job?.id || '')
}

const selectedSet = computed(() => new Set(selectedJobIds.value))
// 顺序跟随当前队列顺序，避免跨页勾选后 payload 顺序不稳定
const selectedJobs = computed(() => jobs.value.filter(job => selectedSet.value.has(job.id)))
const selectedCount = computed(() => selectedJobs.value.length)
const selectedCancellableJobs = computed(() => selectedJobs.value.filter(isCancellableJob))
const selectedRemovableJobs = computed(() => selectedJobs.value.filter(isRemovableJob))
const cancellableJobs = computed(() => jobs.value.filter(isCancellableJob))
const nonRunningJobs = computed(() => jobs.value.filter(isRemovableJob))
const finishedJobs = computed(() => jobs.value.filter(job => JOB_FINISHED_STATUSES.includes(job.status)))
const canCancelSelected = computed(() => selectedCancellableJobs.value.length > 0)
const canRemoveSelected = computed(() => selectedRemovableJobs.value.length > 0)
const canCancelAll = computed(() => (
  asNumber(summary.queued, 0) + asNumber(summary.running, 0) > 0
))
const canRemoveAll = computed(() => nonRunningJobs.value.length > 0)
const hasSelection = computed(() => selectedJobs.value.length > 0)
const pageSelectedCount = computed(() => (
  pagedJobs.value.filter(job => selectedSet.value.has(job.id)).length
))
const pageAllSelected = computed(() => (
  pagedJobs.value.length > 0 && pageSelectedCount.value === pagedJobs.value.length
))
const pageSomeSelected = computed(() => (
  pageSelectedCount.value > 0 && !pageAllSelected.value
))

const selectedResolutionNeedsWidth = computed(() => options.resolution === 'custom')
const selectedFpsNeedsCustom = computed(() => options.fps === 'custom')
const SHORT_CODEC = { h264: 'H.264', hevc: 'H.265', av1: 'AV1', vp9: 'VP9' }
const shortCodec = code => SHORT_CODEC[code] || String(code || '').toUpperCase()

const qualityHint = computed(() => options.quality_mode === 'bitrate'
  ? '单位 kbps；100–100000'
  : '数值越小质量越高、体积越大：x264/x265 为 0–51，AV1/VP9 为 0–63')
const qualityLabel = computed(() => options.quality_mode === 'bitrate' ? '平均码率（kbps）' : '质量值 CRF/CQ')

const codecItems = computed(() => [
  {
    title: `H.264 / AVC${nvenc.value.h264?.available ? ' · NVENC' : ' · CPU'}`,
    value: 'h264',
  },
  {
    title: `H.265 / HEVC${nvenc.value.hevc?.available ? ' · NVENC' : ' · CPU'}`,
    value: 'hevc',
  },
  {
    title: `AV1${nvenc.value.av1?.available ? ' · NVENC' : ' · CPU'}`,
    value: 'av1',
  },
  {
    title: 'VP9 · 仅 CPU',
    value: 'vp9',
  },
])

const nvencChips = computed(() => ['h264', 'hevc', 'av1'].map(codec => {
  const item = asObject(nvenc.value[codec])
  return {
    codec,
    label: shortCodec(codec),
    available: Boolean(item.available),
    tenBit: Boolean(item.ten_bit),
    reason: item.available
      ? (item.ten_bit ? '支持 8/10-bit' : '支持 8-bit')
      : (item.reason || '不可用'),
  }
}))

const cpuChips = computed(() => ['h264', 'hevc', 'av1', 'vp9'].map(codec => {
  const item = asObject(cpuEncoders.value[codec])
  return {
    codec: shortCodec(codec),
    available: Boolean(item.available),
    encoder: item.encoder || '不可用',
  }
}))

const planBitDepthLabel = computed(() => {
  if (options.hdr === 'tonemap') return '8-bit（HDR→SDR）'
  if (options.pixel_format === '10bit') return '10-bit'
  if (options.pixel_format === '8bit') return '8-bit'
  return '位深自动'
})

const planHint = computed(() => {
  if (copyVideo.value) {
    return '将复制原视频流（不重新编码），只按当前参数处理音频/字幕并重新封装，适合只转码音频或更换容器'
  }
  if (!capsLoaded.value) return '正在检测 ffmpeg 与 GPU 能力…'
  const codec = options.codec
  const cpuEncoder = asObject(cpuEncoders.value[codec]).encoder || 'CPU 编码器'
  if (options.acceleration === 'cpu') return `将使用 CPU 编码：${cpuEncoder}`
  if (codec === 'vp9') return 'VP9 没有 NVENC 硬件编码器，将使用 CPU 编码'
  const support = asObject(nvenc.value[codec])
  const needTenBit = options.pixel_format === '10bit'
  if (support.available && (!needTenBit || support.ten_bit)) {
    return `将优先使用 GPU 编码：${support.name}（${planBitDepthLabel.value}）`
  }
  if (options.acceleration === 'nvenc') {
    return `NVENC 不可用：${support.reason || support.ten_bit_reason || '请查看上方硬件提示'}`
  }
  if (support.available && needTenBit && !support.ten_bit) {
    return `显卡不支持 10-bit NVENC，将自动回退 CPU：${cpuEncoder}`
  }
  return `NVENC 不可用（${support.reason || support.ten_bit_reason || '当前编码器不可用'}），将自动回退 CPU：${cpuEncoder}`
})

const sourceCount = computed(() => paths.value.length)

// ---------------------------------------------------------------- 请求封装
async function apiGet(path) {
  const response = await props.api.get(path)
  return unwrapResponse(response)
}

async function apiPost(path, payload) {
  const response = await props.api.post(path, payload)
  return unwrapResponse(response)
}

// ---------------------------------------------------------------- 能力检测
function applyDefaults(defaultValues) {
  Object.assign(defaults, defaultValues || {})
  if (!optionsInitialized.value) {
    Object.assign(options, { ...INITIAL_OPTIONS, ...(defaultValues || {}) })
    optionsInitialized.value = true
  }
}

async function loadCapabilities(force = false) {
  capsLoading.value = true
  errors.caps = ''
  try {
    const body = force
      ? await apiPost(`${basePath.value}/capabilities/refresh`, {})
      : await apiGet(`${basePath.value}/capabilities`)
    if (!body || body.success === false) throw new Error(body?.message || '硬件能力检测失败')
    caps.value = asObject(body.capabilities)
    applyDefaults(asObject(body.defaults))
    queue.concurrency = asNumber(body.concurrency, queue.concurrency)
    queue.enabled = body.enabled !== false
    capsLoaded.value = true
  } catch (error) {
    errors.caps = errorMessage(error, '硬件能力检测失败，请点击重试')
  } finally {
    capsLoading.value = false
  }
}

// ---------------------------------------------------------------- 任务列表
async function loadJobs(silent = false) {
  if (refreshing.value) return
  refreshing.value = true
  if (!silent) errors.jobs = ''
  try {
    const body = await apiGet(`${basePath.value}/jobs`)
    if (!body || body.success === false) throw new Error(body?.message || '任务列表读取失败')
    jobs.value = asArray(body.jobs)
    pruneSelectedJobs(new Set(jobs.value.map(job => job.id).filter(Boolean)))
    const incoming = asObject(body.summary)
    summary.total = asNumber(incoming.total, jobs.value.length)
    for (const status of ['queued', 'running', 'completed', 'failed', 'cancelled']) {
      summary[status] = asNumber(incoming[status], 0)
    }
    queue.active = asNumber(body.active, queue.active)
    queue.concurrency = asNumber(body.concurrency, queue.concurrency)
    queue.running = Boolean(body.running)
    queue.enabled = body.enabled !== false
  } catch (error) {
    if (!silent) errors.jobs = errorMessage(error, '任务列表读取失败')
  } finally {
    refreshing.value = false
  }
}

async function refreshAll() {
  await Promise.all([loadCapabilities(false), loadJobs()])
}

// ---------------------------------------------------------------- 解析 / 添加
async function probePaths() {
  const list = splitPathLines(pathsText.value)
  if (!list.length) {
    errors.probe = '请先输入视频文件绝对路径，或点击“选择视频”'
    return
  }
  probeLoading.value = true
  errors.probe = ''
  notice.value = null
  try {
    const body = await apiPost(`${basePath.value}/probe`, {
      paths: list,
      options: { ...options },
    })
    if (!body || body.success === false) throw new Error(body?.message || '解析失败')
    probed.value = asArray(body.items)
    if (body.truncated) {
      notice.value = { type: 'warning', text: body.message || '视频文件过多，已截断' }
    }
    if (!probed.value.length) {
      errors.probe = '没有解析到视频文件'
    } else if (!probed.value.some(item => item.ok)) {
      errors.probe = '所有文件都无法解析，请查看下方提示'
    }
  } catch (error) {
    errors.probe = errorMessage(error, '解析失败，请点击重试')
  } finally {
    probeLoading.value = false
  }
}

function appendPickedPaths(picked) {
  const merged = splitPathLines(pathsText.value)
  for (const path of picked || []) {
    const value = String(path || '').trim()
    if (value && !merged.includes(value)) merged.push(value)
  }
  pathsText.value = merged.join('\n')
  // 文件夹需要后端递归展开，自动逐文件探测可能很慢，改为提示用户手动预览
  if (merged.every(path => isVideoFile(baseName(path)))) {
    probePaths()
  } else {
    probed.value = []
    errors.probe = ''
    notice.value = {
      type: 'info',
      text: '已添加文件夹路径，加入队列时会递归转码其中的视频；可点击“解析信息 / 预览方案”先查看展开结果。',
    }
  }
}

// 媒体库筛选弹窗勾选结果 → 去重追加到转码目标路径列表
function appendScannedPaths(picked) {
  const merged = splitPathLines(pathsText.value)
  const existing = new Set(merged)
  let added = 0
  for (const path of picked || []) {
    const value = String(path || '').trim()
    if (!value || existing.has(value)) continue
    existing.add(value)
    merged.push(value)
    added += 1
  }
  if (!added) {
    notice.value = { type: 'info', text: '所选文件已在转码列表中' }
    return
  }
  pathsText.value = merged.join('\n')
  probed.value = []
  errors.probe = ''
  notice.value = {
    type: 'success',
    text: `已从媒体库筛选结果添加 ${added} 个视频到转码列表（当前共 ${merged.length} 条）；`
      + '可点击“加入转码队列”开始转码。',
  }
}

function removeProbedPath(item) {
  const target = item?.path
  if (!target) return
  probed.value = probed.value.filter(entry => entry.path !== target)
  pathsText.value = splitPathLines(pathsText.value).filter(path => path !== target).join('\n')
}

function clearPaths() {
  pathsText.value = ''
  probed.value = []
  errors.probe = ''
}

async function addJobs() {
  const list = splitPathLines(pathsText.value)
  if (!list.length) {
    errors.create = '请先输入或选择视频文件'
    return
  }
  if (!providerEnabled.value) {
    errors.create = '插件尚未启用，请先到配置页启用插件'
    return
  }
  submitting.value = true
  errors.create = ''
  notice.value = null
  try {
    const body = await apiPost(`${basePath.value}/jobs/add`, {
      paths: list,
      options: { ...options },
    })
    if (!body) throw new Error('接口无返回')
    const skipped = asArray(body.skipped)
    if (body.success) {
      const skippedText = skipped.length
        ? `；跳过：${skipped.map(item => `${baseName(item.path)}（${item.message}）`).join('；')}`
        : ''
      notice.value = {
        type: skipped.length ? 'warning' : 'success',
        text: `${body.message || '已加入队列'}${skippedText}`,
      }
      pathsText.value = ''
      probed.value = []
      errors.create = ''
    } else {
      const details = [body.message, ...skipped.map(item => `${baseName(item.path)}：${item.message}`)]
        .filter(Boolean)
        .join('；')
      errors.create = details || '添加任务失败'
    }
    await loadJobs(true)
  } catch (error) {
    errors.create = errorMessage(error, '添加任务失败')
  } finally {
    submitting.value = false
  }
}

// ---------------------------------------------------------------- 队列多选 / 自定义确认弹窗
function pruneSelectedJobs(validIds) {
  if (!selectedJobIds.value.length) return
  const valid = validIds instanceof Set ? validIds : new Set(validIds)
  const next = selectedJobIds.value.filter(id => valid.has(id))
  if (next.length !== selectedJobIds.value.length) selectedJobIds.value = next
}

function toggleJobSelection(jobId, selected) {
  if (!jobId) return
  const has = selectedSet.value.has(jobId)
  if (selected && !has) selectedJobIds.value = [...selectedJobIds.value, jobId]
  else if (!selected && has) selectedJobIds.value = selectedJobIds.value.filter(id => id !== jobId)
}

function removeSelectedJobId(jobId) {
  if (!selectedSet.value.has(jobId)) return
  selectedJobIds.value = selectedJobIds.value.filter(id => id !== jobId)
}

// 当前页表头复选框：只增删当前页的选中状态，保留其它页已选项
function togglePageSelection(selected) {
  const pageIds = pagedJobs.value.map(job => job.id).filter(Boolean)
  if (!pageIds.length) return
  if (selected) {
    const existing = new Set(selectedJobIds.value)
    const additions = pageIds.filter(id => !existing.has(id))
    if (additions.length) selectedJobIds.value = [...selectedJobIds.value, ...additions]
  } else {
    const pageSet = new Set(pageIds)
    selectedJobIds.value = selectedJobIds.value.filter(id => !pageSet.has(id))
  }
}

function clearJobSelection() {
  selectedJobIds.value = []
}

function openConfirmDialog(config, action) {
  confirmDialog.title = config.title || '确认操作'
  confirmDialog.message = config.message || ''
  confirmDialog.items = asArray(config.items).filter(Boolean)
  confirmDialog.warnings = asArray(config.warnings).filter(Boolean)
  confirmDialog.confirmText = config.confirmText || '确定'
  confirmDialog.confirmColor = config.confirmColor || 'error'
  confirmDialog.loading = false
  confirmDialog.error = ''
  pendingConfirmAction = action || null
  confirmDialog.open = true
}

function closeConfirmDialog() {
  if (confirmDialog.loading) return
  confirmDialog.open = false
  confirmDialog.error = ''
  pendingConfirmAction = null
}

async function submitConfirmDialog() {
  if (!confirmDialog.open || confirmDialog.loading) return
  confirmDialog.loading = true
  confirmDialog.error = ''
  const action = pendingConfirmAction
  try {
    if (action) await action()
    confirmDialog.open = false
    pendingConfirmAction = null
  } catch (error) {
    // 失败时保持弹窗打开，并在弹窗内展示错误
    confirmDialog.error = errorMessage(error, '操作失败')
  } finally {
    confirmDialog.loading = false
  }
}

// ---------------------------------------------------------------- 行操作
async function performSingleJobAction(kind, job, fallbackMessage) {
  actionJobId.value = job.id
  notice.value = null
  errors.action = ''
  try {
    const body = await apiPost(`${basePath.value}/job/${kind}`, { job_id: job.id })
    if (!body || body.success === false) throw new Error(body?.message || fallbackMessage || '操作失败')
    notice.value = { type: 'success', text: body.message || fallbackMessage || '操作成功' }
    removeSelectedJobId(job.id)
    await loadJobs(true)
  } finally {
    actionJobId.value = ''
  }
}

async function retryJob(job) {
  actionJobId.value = job.id
  notice.value = null
  errors.action = ''
  try {
    const body = await apiPost(`${basePath.value}/job/retry`, { job_id: job.id })
    if (!body || body.success === false) throw new Error(body?.message || '操作失败')
    notice.value = { type: 'success', text: body.message || '操作成功' }
    await loadJobs(true)
  } catch (error) {
    errors.action = errorMessage(error, '操作失败')
  } finally {
    actionJobId.value = ''
  }
}

function jobAction(kind, job) {
  if (!job?.id || actionJobId.value || confirmDialog.loading) return
  const displayName = jobDisplayName(job)
  if (kind === 'cancel') {
    openConfirmDialog({
      title: '取消转码任务',
      message: `确定停止「${displayName}」的转码进程吗？`,
      items: [displayName],
      warnings: [
        '取消会停止该任务的 ffmpeg 进程（等待中的任务不再启动）；已生成的输出/临时文件不会自动删除。',
        '已取消的任务记录会保留在队列中，可稍后“重试”或“移除”。',
      ],
      confirmText: '确认取消',
      confirmColor: 'warning',
    }, () => performSingleJobAction('cancel', job, '已取消'))
    return
  }
  if (kind === 'remove') {
    openConfirmDialog({
      title: '移除任务记录',
      message: '确定移除该任务记录吗？',
      items: [displayName],
      warnings: [
        '只会删除队列中的该条任务记录，不会删除已生成的视频文件或源文件。',
      ],
      confirmText: '确认移除',
      confirmColor: 'error',
    }, () => performSingleJobAction('remove', job, '已移除任务记录'))
    return
  }
  // 重试为非破坏性操作，保持直接执行
  retryJob(job)
}

// ---------------------------------------------------------------- 批量 / 全部操作
async function performBatchJobAction(path, payload, fallbackMessage) {
  notice.value = null
  errors.action = ''
  const body = await apiPost(`${basePath.value}/${path}`, payload)
  if (!body || body.success === false) throw new Error(body?.message || fallbackMessage || '操作失败')
  notice.value = { type: 'success', text: body.message || fallbackMessage || '操作成功' }
  selectedJobIds.value = []
  await loadJobs(true)
}

function requestCancelSelected() {
  const targets = selectedJobs.value
  if (!targets.length || !selectedCancellableJobs.value.length) return
  const skippedCount = targets.length - selectedCancellableJobs.value.length
  openConfirmDialog({
    title: '取消所选任务',
    message: `确定取消所选的 ${targets.length} 个任务吗？`,
    items: targets.map(jobDisplayName),
    warnings: [
      '取消会停止运行中的 ffmpeg 进程，等待中的任务不再启动；已生成的文件不会自动删除。',
      skippedCount > 0
        ? `所选任务中有 ${skippedCount} 个已完成/失败/已取消的任务不可取消，将自动跳过。`
        : '仅等待中/运行中的任务会被取消，其余状态将自动跳过。',
    ],
    confirmText: '确认取消',
    confirmColor: 'warning',
  }, () => performBatchJobAction('jobs/cancel', {
    job_ids: targets.map(job => job.id),
  }, '已取消所选任务'))
}

function requestRemoveSelected() {
  const targets = selectedJobs.value
  if (!targets.length || !selectedRemovableJobs.value.length) return
  const skippedCount = targets.length - selectedRemovableJobs.value.length
  openConfirmDialog({
    title: '删除所选任务记录',
    message: `确定删除所选的 ${targets.length} 个任务记录吗？`,
    items: targets.map(jobDisplayName),
    warnings: [
      '只会删除队列中的任务记录，不会删除已生成的视频文件或源文件。',
      skippedCount > 0
        ? `所选任务中有 ${skippedCount} 个正在运行，暂时无法删除，将自动跳过。`
        : '正在运行的任务无法删除，请先取消后再删除。',
    ],
    confirmText: '确认删除',
    confirmColor: 'error',
  }, () => performBatchJobAction('jobs/remove', {
    job_ids: targets.map(job => job.id),
  }, '已删除所选任务记录'))
}

function requestCancelAll() {
  if (!canCancelAll.value) return
  const targets = cancellableJobs.value
  const cancellableCount = targets.length
    || (asNumber(summary.queued, 0) + asNumber(summary.running, 0))
  openConfirmDialog({
    title: '取消全部任务',
    message: `确定取消全部等待中和运行中的任务吗？（共 ${cancellableCount} 个）`,
    items: targets.map(jobDisplayName),
    warnings: [
      '会停止所有运行中的 ffmpeg 进程；已生成的输出/临时文件不会自动删除。',
      '已完成/失败/已取消的历史记录不受影响。',
    ],
    confirmText: '确认取消全部',
    confirmColor: 'warning',
  }, () => performBatchJobAction('jobs/cancel', { all: true }, '已取消全部任务'))
}

function requestRemoveAll() {
  if (!canRemoveAll.value) return
  const targets = nonRunningJobs.value
  const runningCount = jobs.value.filter(job => job.status === 'running').length
  openConfirmDialog({
    title: '删除全部任务记录',
    message: `确定删除全部 ${targets.length} 条非运行中的任务记录吗？`,
    items: targets.map(jobDisplayName),
    warnings: [
      '只会删除队列中的任务记录，不会删除已生成的视频文件或源文件。',
      runningCount > 0
        ? `运行中的 ${runningCount} 个任务不会被删除，将自动跳过。`
        : '运行中的任务不会被删除。',
    ],
    confirmText: '确认删除全部',
    confirmColor: 'error',
  }, () => performBatchJobAction('jobs/remove', { all: true }, '已删除全部任务记录'))
}

function requestClearFinished() {
  const targets = finishedJobs.value
  if (!targets.length) return
  openConfirmDialog({
    title: '清理历史任务',
    message: `确定清理所有已完成/失败/取消的任务记录吗？（共 ${targets.length} 条）`,
    items: targets.map(jobDisplayName),
    warnings: [
      '只会删除队列中的任务记录，不会删除已生成的视频文件或源文件。',
      '等待中/运行中的任务不受影响。',
    ],
    confirmText: '确认清理',
    confirmColor: 'warning',
  }, async () => {
    notice.value = null
    errors.action = ''
    const body = await apiPost(`${basePath.value}/jobs/clear`, {})
    if (!body || body.success === false) throw new Error(body?.message || '清理失败')
    notice.value = { type: 'success', text: body.message || '已清理历史任务' }
    await loadJobs(true)
  })
}

function resetOptions() {
  Object.assign(options, defaults)
  notice.value = { type: 'success', text: '已恢复插件默认参数' }
}

function jobWarnings(job) {
  return asArray(job?.warnings).filter(Boolean)
}

function jobAttempts(job) {
  return asArray(job?.attempt_history).filter(Boolean)
}

function jobStatusColor(job) {
  return statusColor(job?.status)
}

function closeNotice() {
  notice.value = null
}

// ---------------------------------------------------------------- 选项联动
watch(() => options.container, value => {
  if (value !== 'mp4') return
  if (options.codec === 'vp9') options.codec = 'hevc'
  if (options.audio_codec === 'flac') options.audio_codec = 'aac'
})

watch(() => options.codec, value => {
  if (value === 'vp9' && options.container === 'mp4') options.container = 'mkv'
  if (!['hevc', 'av1'].includes(value) && options.pixel_format === '10bit') {
    options.pixel_format = '8bit'
  }
  if (options.quality_mode === 'crf') {
    const limits = { h264: [0, 51], hevc: [0, 51], av1: [0, 63], vp9: [0, 63] }[value] || [0, 63]
    if (options.quality < limits[0] || options.quality > limits[1]) {
      options.quality = { h264: 21, hevc: 23, av1: 30, vp9: 32 }[value] || 23
    }
  }
})

watch(() => options.quality_mode, value => {
  if (value === 'crf' && options.quality > 63) options.quality = 23
  if (value === 'bitrate' && options.quality < 100) options.quality = 4000
})

watch(() => options.audio_codec, value => {
  if (value === 'flac' && options.container === 'mp4') options.audio_codec = 'aac'
})

watch(() => options.acceleration, value => {
  if (value === 'nvenc' && options.codec === 'vp9') options.codec = 'hevc'
})

watch(() => options.resolution, value => {
  if (value === 'custom' && !Number(options.custom_width)) options.custom_width = 1280
})

watch(() => options.fps, value => {
  if (value === 'custom' && !options.fps_custom) options.fps_custom = '23.976'
})

// 自动刷新/清理历史后任务数减少时，当前页码越界要自动收敛到最后一页
watch(jobsPageCount, count => {
  if (jobsPage.value > count) jobsPage.value = count
})

// 切换每页条数后回到第一页
watch(jobsPerPageSize, () => {
  jobsPage.value = 1
})

// ---------------------------------------------------------------- 生命周期
onMounted(() => {
  loadJobs()
  loadCapabilities()
  refreshTimer = setInterval(() => {
    if (autoRefresh.value) loadJobs(true)
  }, 2500)
})

onBeforeUnmount(() => {
  if (refreshTimer) clearInterval(refreshTimer)
  refreshTimer = null
})
</script>

<template>
  <div class="vt-page">
    <VToolbar density="comfortable" color="transparent" class="vt-toolbar">
      <VIcon icon="mdi-video-box" color="primary" size="28" class="ms-3" />
      <div class="text-h6 ms-3">视频转码</div>
      <VChip
        v-if="capsLoaded"
        size="small"
        variant="tonal"
        class="ms-3"
        :color="nvidiaAvailable ? 'success' : 'info'"
      >
        {{ nvidiaAvailable ? `GPU 编码：${nvencCodecs.map(code => shortCodec(code)).join(' / ')}` : 'CPU 编码' }}
      </VChip>
      <VChip size="small" variant="tonal" color="secondary" class="ms-2">
        ffmpeg {{ ffmpegVersion }}
      </VChip>
      <VSpacer />
      <VSwitch v-model="autoRefresh" label="自动刷新" density="compact" hide-details class="me-3" />
      <VBtn variant="text" prepend-icon="mdi-refresh" :loading="refreshing || capsLoading" @click="refreshAll">
        刷新
      </VBtn>
      <VBtn v-if="showSwitch" variant="text" prepend-icon="mdi-cog-outline" @click="emit('switch')">
        配置
      </VBtn>
      <VBtn icon="mdi-close" variant="text" aria-label="关闭" @click="emit('close')" />
    </VToolbar>
    <VDivider />

    <div class="vt-page-body">
      <VAlert
        v-if="notice"
        :type="notice.type"
        variant="tonal"
        density="compact"
        closable
        class="mb-3"
        @click:close="closeNotice"
      >
        {{ notice.text }}
      </VAlert>
      <VAlert v-if="errors.action" type="error" variant="tonal" density="compact" closable class="mb-3" @click:close="errors.action = ''">
        {{ errors.action }}
      </VAlert>
      <VAlert v-if="!providerEnabled" type="warning" variant="tonal" density="compact" class="mb-3">
        插件尚未启用：请到“配置”页启用并保存，然后刷新本页。
      </VAlert>

      <VTabs
        v-model="activeTab"
        color="primary"
        density="comfortable"
        show-arrows
        class="vt-tabs"
      >
        <VTab
          v-for="tab in TABS"
          :key="tab.value"
          :value="tab.value"
          class="text-none"
        >
          <VIcon :icon="tab.icon" size="18" class="me-2" />
          <span>{{ tab.title }}</span>
          <VChip
            v-if="tab.value === 'jobs' && summary.total"
            size="x-small"
            variant="tonal"
            color="primary"
            class="ms-2"
          >
            {{ summary.total }}
            <template v-if="summary.running"> · 运行 {{ summary.running }}</template>
          </VChip>
        </VTab>
      </VTabs>
      <VDivider class="mb-4" />

      <VWindow v-model="activeTab" class="vt-tab-window">
        <VWindowItem value="environment">
          <!-- 运行环境 / 硬件能力 -->
          <VCard variant="outlined" class="vt-cap-card">
            <VCardItem>
              <template #prepend>
                <VIcon icon="mdi-expansion-card" color="primary" />
              </template>
              <VCardTitle class="text-subtitle-1">运行环境与硬件加速</VCardTitle>
              <VCardSubtitle>
                ffmpeg / ffprobe 与 NVIDIA GPU 检测结果；插件以真实测试编码结果决定是否启用 NVENC。
              </VCardSubtitle>
              <template #append>
                <VBtn
                  variant="tonal"
                  size="small"
                  prepend-icon="mdi-radar"
                  :loading="capsLoading"
                  :disabled="capsLoading"
                  @click="loadCapabilities(true)"
                >
                  重新检测
                </VBtn>
              </template>
            </VCardItem>
            <VDivider />
            <VCardText>
              <VProgressLinear v-if="capsLoading" indeterminate color="primary" class="mb-3" />
              <VAlert v-if="errors.caps" type="warning" variant="tonal" density="compact" class="mb-3">
                {{ errors.caps }}
                <template #append>
                  <VBtn size="small" variant="text" @click="loadCapabilities(false)">重试</VBtn>
                </template>
              </VAlert>

              <VRow dense>
                <VCol cols="12" md="6">
                  <div class="vt-kv">
                    <span class="vt-kv-label">ffmpeg</span>
                    <span class="vt-kv-value">
                      <code>{{ ffmpegInfo.path || 'ffmpeg' }}</code>
                      <VChip size="x-small" variant="tonal" :color="ffmpegInfo.available ? 'success' : 'error'">
                        {{ ffmpegInfo.available ? ffmpegVersion : '不可用' }}
                      </VChip>
                    </span>
                  </div>
                  <div class="vt-kv">
                    <span class="vt-kv-label">ffprobe</span>
                    <span class="vt-kv-value">
                      <code>{{ ffprobeInfo.path || 'ffprobe' }}</code>
                      <VChip size="x-small" variant="tonal" :color="ffprobeInfo.available ? 'success' : 'error'">
                        {{ ffprobeInfo.available ? ffprobeVersion : '不可用' }}
                      </VChip>
                    </span>
                  </div>
                  <div class="vt-kv">
                    <span class="vt-kv-label">硬件解码</span>
                    <span class="vt-kv-value">
                      <VChip
                        size="x-small"
                        variant="tonal"
                        :color="(caps.hwaccels || []).includes('cuda') ? 'success' : 'info'"
                      >
                        {{ (caps.hwaccels || []).includes('cuda') ? 'NVDEC 可用' : 'CPU 解码' }}
                      </VChip>
                    </span>
                  </div>
                  <div class="vt-kv">
                    <span class="vt-kv-label">检测时间</span>
                    <span class="vt-kv-value">{{ detectedAt ? formatTime(detectedAt) : '-' }}</span>
                  </div>
                </VCol>
                <VCol cols="12" md="6">
                  <div class="vt-kv">
                    <span class="vt-kv-label">NVIDIA GPU</span>
                    <span class="vt-kv-value">
                      <template v-if="gpuDevices.length">
                        <strong>{{ gpuName }}</strong>
                        <span v-if="gpuDevices[0]?.driver" class="text-medium-emphasis">
                          · 驱动 {{ gpuDevices[0].driver }}
                        </span>
                        <span v-if="gpuDevices[0]?.memory" class="text-medium-emphasis">
                          · {{ gpuDevices[0].memory }}
                        </span>
                      </template>
                      <span v-else class="text-medium-emphasis">{{ gpuName }}</span>
                    </span>
                  </div>
                  <div class="vt-kv">
                    <span class="vt-kv-label">NVENC 编码</span>
                    <span class="vt-kv-value vt-chips">
                      <VTooltip v-for="item in nvencChips" :key="item.codec" location="top">
                        <template #activator="{ props: tooltipProps }">
                          <VChip
                            v-bind="tooltipProps"
                            size="x-small"
                            variant="tonal"
                            :color="item.available ? 'success' : 'default'"
                          >
                            {{ item.label }}{{ item.available ? (item.tenBit ? ' 8/10-bit' : ' 8-bit') : ' 不可用' }}
                          </VChip>
                        </template>
                        {{ item.reason }}
                      </VTooltip>
                    </span>
                  </div>
                  <div class="vt-kv">
                    <span class="vt-kv-label">CPU 编码</span>
                    <span class="vt-kv-value vt-chips">
                      <VChip
                        v-for="item in cpuChips"
                        :key="item.codec"
                        size="x-small"
                        variant="tonal"
                        :color="item.available ? 'info' : 'default'"
                      >
                        {{ item.codec }} · {{ item.encoder }}
                      </VChip>
                    </span>
                  </div>
                </VCol>
              </VRow>

              <VAlert
                v-for="(warning, index) in capWarnings"
                :key="`warn-${index}`"
                type="warning"
                variant="tonal"
                density="compact"
                class="mt-2"
                :text="warning"
              />
              <div v-if="capNotes.length" class="vt-notes mt-2">
                <VIcon icon="mdi-information-outline" size="16" class="me-1" />
                <span v-for="(note, index) in capNotes" :key="`note-${index}`" class="vt-note-item">{{ note }}</span>
              </div>
            </VCardText>
          </VCard>
        </VWindowItem>

        <VWindowItem value="create">
          <!-- 新建任务 -->
          <VCard variant="outlined">
            <VCardItem>
              <template #prepend>
                <VIcon icon="mdi-filmstrip-box-multiple" color="primary" />
              </template>
              <VCardTitle class="text-subtitle-1">新建转码任务</VCardTitle>
              <VCardSubtitle>
                选择视频文件或文件夹，设置目标编码/分辨率/帧率后加入后台队列。文件夹会递归展开其中的视频。
                也可从媒体库按分辨率/码率筛选后批量加入。当前已输入 {{ sourceCount }} 条路径。
              </VCardSubtitle>
            </VCardItem>
            <VDivider />
            <VCardText>
              <VTextarea
                v-model="pathsText"
                label="视频文件/文件夹绝对路径（每行一个）"
                placeholder="/medias/Movies/示例 (2024)&#10;/medias/TV/示例剧/Season 01"
                rows="3"
                auto-grow
                hide-details
                class="mb-2"
              />
              <div class="vt-action-row">
                <VBtn prepend-icon="mdi-folder-open-outline" variant="tonal" @click="pickerOpen = true">
                  选择视频/文件夹
                </VBtn>
                <VBtn prepend-icon="mdi-database-search-outline" variant="tonal" @click="scanOpen = true">
                  媒体库筛选
                </VBtn>
                <VBtn
                  prepend-icon="mdi-magnify-scan"
                  variant="tonal"
                  :loading="probeLoading"
                  :disabled="!paths.length || probeLoading"
                  @click="probePaths"
                >
                  解析信息 / 预览方案
                </VBtn>
                <VBtn
                  variant="text"
                  prepend-icon="mdi-eraser"
                  :disabled="!paths.length && !probed.length"
                  @click="clearPaths"
                >
                  清空
                </VBtn>
                <VSpacer />
                <span class="text-caption text-medium-emphasis">
                  支持视频文件或文件夹（递归处理其中的视频）；路径必须位于插件“允许的根目录”内
                </span>
              </div>
              <VAlert v-if="errors.probe" type="warning" variant="tonal" density="compact" class="mt-2">
                {{ errors.probe }}
              </VAlert>

              <div v-if="probed.length" class="vt-probe-wrap mt-3">
                <VTable density="compact" hover class="vt-probe-table">
                  <thead>
                    <tr>
                      <th class="text-start">文件</th>
                      <th class="text-start">源信息</th>
                      <th class="text-start">预计方案</th>
                      <th class="text-start">输出</th>
                      <th class="text-start" style="width: 64px;">操作</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="item in probed" :key="item.path">
                      <td class="vt-path-cell">
                        <div class="text-body-2">{{ baseName(item.path) }}</div>
                        <div class="vt-path text-caption">{{ item.path }}</div>
                      </td>
                      <td>
                        <template v-if="item.ok && item.media">
                          <div class="text-body-2">
                            {{ item.media.video?.resolution || '-' }}
                            · {{ item.media.video?.codec || '-' }}
                            · {{ item.media.video?.fps_text || '-' }} fps
                            · {{ item.media.video?.bit_depth || '-' }}-bit
                          </div>
                          <div class="text-caption text-medium-emphasis">
                            {{ item.media.duration_text }} · {{ item.media.size_text }}
                            <VChip v-if="item.media.hdr" size="x-small" color="warning" variant="tonal" class="ms-1">HDR</VChip>
                            <VChip v-if="item.media.dolby_vision" size="x-small" color="warning" variant="tonal" class="ms-1">DV</VChip>
                          </div>
                          <div v-if="item.media.warnings?.length" class="text-caption text-warning mt-1">
                            {{ item.media.warnings.join('；') }}
                          </div>
                        </template>
                        <span v-else class="text-error text-body-2">{{ item.message }}</span>
                      </td>
                      <td>
                        <template v-if="item.ok">
                          <div v-if="item.plan_error" class="text-error text-body-2">{{ item.plan_error }}</div>
                          <template v-else>
                            <div class="text-body-2">{{ item.plan?.summary || '-' }}</div>
                            <div v-if="item.plan?.fallback_reason" class="vt-path text-caption text-warning">
                              {{ item.plan.fallback_reason }}
                            </div>
                          </template>
                        </template>
                        <span v-else class="text-medium-emphasis">-</span>
                      </td>
                      <td class="vt-path-cell">
                        <div v-if="item.dest" class="vt-path text-caption">{{ item.dest }}</div>
                        <div v-if="item.dest_error" class="text-caption text-error">{{ item.dest_error }}</div>
                        <span v-if="!item.dest" class="text-medium-emphasis">-</span>
                      </td>
                      <td>
                        <VBtn icon="mdi-close" size="x-small" variant="text" title="移除" @click="removeProbedPath(item)" />
                      </td>
                    </tr>
                  </tbody>
                </VTable>
              </div>

              <VDivider class="my-4" />

              <div class="vt-section-title">输出参数</div>
              <VRow dense>
                <VCol cols="12" sm="6" md="2">
                  <VSelect v-model="options.container" :items="CONTAINER_OPTIONS" label="容器" density="compact" hide-details />
                </VCol>
                <VCol cols="12" sm="6" md="4">
                  <VSelect v-model="options.video_mode" :items="VIDEO_MODE_OPTIONS" label="视频处理" density="compact" hide-details />
                </VCol>
                <VCol v-if="!copyVideo" cols="12" sm="6" md="3">
                  <VSelect v-model="options.codec" :items="codecItems" label="视频编码" density="compact" hide-details />
                </VCol>
                <VCol v-if="!copyVideo" cols="12" sm="6" md="3">
                  <VSelect v-model="options.quality_mode" :items="QUALITY_MODE_OPTIONS" label="质量模式" density="compact" hide-details />
                </VCol>
              </VRow>
              <template v-if="!copyVideo">
                <VRow dense class="mt-1">
                  <VCol cols="6" sm="3" md="2">
                    <VTextField
                      v-model.number="options.quality"
                      :label="qualityLabel"
                      type="number"
                      density="compact"
                      hide-details
                      :hint="qualityHint"
                    />
                  </VCol>
                  <VCol cols="12" sm="6" md="2">
                    <VSelect v-model="options.preset" :items="PRESET_OPTIONS" label="速度预设" density="compact" hide-details />
                  </VCol>
                  <VCol cols="12" sm="6" md="3">
                    <VSelect v-model="options.resolution" :items="RESOLUTION_OPTIONS" label="分辨率" density="compact" hide-details />
                  </VCol>
                  <VCol v-if="selectedResolutionNeedsWidth" cols="12" sm="6" md="2">
                    <VTextField
                      v-model.number="options.custom_width"
                      label="自定义宽度（px）"
                      type="number"
                      density="compact"
                      hide-details
                      min="320"
                      max="7680"
                    />
                  </VCol>
                  <VCol cols="12" sm="6" md="3">
                    <VSelect v-model="options.fps" :items="FPS_OPTIONS" label="目标帧率" density="compact" hide-details />
                  </VCol>
                </VRow>
                <VRow dense class="mt-1">
                  <VCol v-if="selectedFpsNeedsCustom" cols="12" sm="6" md="2">
                    <VTextField
                      v-model="options.fps_custom"
                      label="自定义帧率"
                      placeholder="23.976 或 24000/1001"
                      density="compact"
                      hide-details
                    />
                  </VCol>
                  <VCol cols="12" sm="6" md="3">
                    <VSelect v-model="options.pixel_format" :items="PIXEL_FORMAT_OPTIONS" label="像素位深" density="compact" hide-details />
                  </VCol>
                  <VCol cols="12" sm="6" md="3">
                    <VSelect v-model="options.hdr" :items="HDR_OPTIONS" label="HDR 处理" density="compact" hide-details />
                  </VCol>
                </VRow>
              </template>
              <VAlert v-if="copyVideo" type="info" variant="tonal" density="compact" class="mt-3">
                <div class="vt-plan-hint">
                  <VIcon icon="mdi-content-copy" size="18" class="me-1" />
                  已选择复制原视频流：视频不重新编码，分辨率/帧率/位深/HDR/编码器等设置不会生效；音频、字幕与容器仍按下方设置处理。
                </div>
              </VAlert>
              <VRow dense class="mt-1">
                <VCol cols="12" sm="6" md="2">
                  <VSelect v-model="options.audio_codec" :items="AUDIO_CODEC_OPTIONS" label="音频编码" density="compact" hide-details />
                </VCol>
                <VCol cols="6" sm="3" md="2">
                  <VTextField
                    v-model.number="options.audio_bitrate"
                    label="音频码率（kbps）"
                    type="number"
                    density="compact"
                    hide-details
                    min="32"
                    max="640"
                  />
                </VCol>
                <VCol cols="6" sm="3" md="2">
                  <VSelect v-model="options.audio_streams" :items="AUDIO_STREAM_OPTIONS" label="音轨" density="compact" hide-details />
                </VCol>
                <VCol cols="12" sm="6" md="3">
                  <VSelect v-model="options.subtitle_mode" :items="SUBTITLE_OPTIONS" label="字幕" density="compact" hide-details />
                </VCol>
              </VRow>

              <VExpansionPanels variant="accordion" class="mt-3">
                <VExpansionPanel>
                  <VExpansionPanelTitle>
                    <VIcon icon="mdi-tune" size="18" class="me-2" />
                    高级选项：{{ copyVideo ? '输出位置 / 安全开关' : '加速策略 / 输出位置 / 安全开关' }}
                  </VExpansionPanelTitle>
                  <VExpansionPanelText>
                    <VRow dense>
                      <VCol v-if="!copyVideo" cols="12" sm="6" md="3">
                        <VSelect v-model="options.acceleration" :items="ACCELERATION_OPTIONS" label="加速策略" density="compact" hide-details />
                      </VCol>
                      <VCol v-if="!copyVideo" cols="12" sm="6" md="3">
                        <VSelect v-model="options.hw_decode" :items="HW_DECODE_OPTIONS" label="硬件解码" density="compact" hide-details />
                      </VCol>
                      <VCol cols="12" sm="6" md="3">
                        <VSelect v-model="options.output_mode" :items="OUTPUT_MODE_OPTIONS" label="输出位置" density="compact" hide-details />
                      </VCol>
                      <VCol cols="12" sm="6" md="3">
                        <VTextField
                          v-model="options.filename_suffix"
                          label="文件名后缀"
                          placeholder="留空（原地替换，不追加后缀）"
                          hint="默认留空：同目录输出并开启“成功后删除源文件”时原地替换源文件；需保留源文件可填写 .transcoded"
                          persistent-hint
                          density="compact"
                        />
                      </VCol>
                    </VRow>
                    <VRow dense class="mt-1">
                      <VCol v-if="options.output_mode === 'directory'" cols="12" md="6">
                        <VTextField
                          v-model="options.output_dir"
                          label="输出目录（绝对路径）"
                          placeholder="/medias/Transcoded"
                          density="compact"
                          hide-details
                        />
                      </VCol>
                      <VCol cols="12" sm="6" md="3">
                        <VSwitch v-model="options.overwrite_existing" label="覆盖同名输出" density="compact" hide-details color="warning" />
                      </VCol>
                      <VCol cols="12" sm="6" md="3">
                        <VSwitch v-model="options.remove_source" label="成功后删除源文件" density="compact" hide-details color="warning" />
                      </VCol>
                    </VRow>
                    <VAlert
                      v-if="options.remove_source"
                      type="warning"
                      variant="tonal"
                      density="compact"
                      class="mt-2"
                      :text="inplaceReplace
                        ? '当前为默认的原地替换模式（文件名后缀留空 + 成功后删除源文件）：输出先写入临时文件，ffprobe 校验通过后原地替换源文件（文件名不变）；失败或取消会保留原片。'
                        : '将在输出文件通过 ffprobe 校验后删除源文件；此操作不可恢复，请确认已备份原片。'"
                    />
                    <VAlert
                      v-if="suffixEmpty && !options.remove_source && options.output_mode === 'sibling'"
                      type="warning"
                      variant="tonal"
                      density="compact"
                      class="mt-2"
                      text="同目录输出时文件名后缀不能为空。如需保持文件名不变，请开启“成功后删除源文件”以原地替换源文件。"
                    />
                  </VExpansionPanelText>
                </VExpansionPanel>
              </VExpansionPanels>

              <VAlert type="info" variant="tonal" density="compact" class="mt-3">
                <div class="vt-plan-hint">
                  <VIcon icon="mdi-lightning-bolt-outline" size="18" class="me-1" />
                  {{ planHint }}
                </div>
                <div class="text-caption mt-1">
                  解析结果仅作预览；加入队列时插件会按当前参数重新校验并使用最新的硬件能力。
                </div>
              </VAlert>

              <VAlert
                v-if="inplaceReplace"
                type="warning"
                variant="tonal"
                density="compact"
                class="mt-3"
                data-testid="inplace-default-warning"
              >
                <div class="vt-plan-hint">
                  <VIcon icon="mdi-alert-outline" size="18" class="me-1" />
                  <span>
                    默认原地替换：任务成功后会用转码输出替换源文件（先写临时文件并通过 ffprobe 校验，失败或取消保留原片）；
                    如需保留原片，请在“高级选项”中填写文件名后缀或关闭“成功后删除源文件”。
                  </span>
                </div>
              </VAlert>

              <VAlert v-if="!providerEnabled" type="warning" variant="tonal" density="compact" class="mt-3">
                <div class="d-flex align-center flex-wrap" style="gap: 8px;">
                  <span>插件尚未启用，无法加入转码队列。请先到配置页打开“启用插件”并保存。</span>
                  <VBtn size="small" variant="text" prepend-icon="mdi-cog-outline" @click="emit('switch')">
                    去配置页
                  </VBtn>
                </div>
              </VAlert>

              <div class="vt-submit-row">
                <VBtn variant="text" prepend-icon="mdi-restore" @click="resetOptions">恢复默认参数</VBtn>
                <VSpacer />
                <VBtn
                  color="primary"
                  size="large"
                  prepend-icon="mdi-play"
                  :loading="submitting"
                  :disabled="!canSubmit"
                  @click="addJobs"
                >
                  {{ providerEnabled ? `加入转码队列（${sourceCount}）` : '插件未启用' }}
                </VBtn>
              </div>
              <VAlert v-if="errors.create" type="error" variant="tonal" density="compact" class="mt-2">
                {{ errors.create }}
              </VAlert>
            </VCardText>
          </VCard>
        </VWindowItem>

        <VWindowItem value="jobs">
          <!-- 任务队列 -->
          <VCard variant="outlined">
            <VCardItem>
              <template #prepend>
                <VIcon icon="mdi-progress-clock" color="primary" />
              </template>
              <VCardTitle class="text-subtitle-1">任务队列</VCardTitle>
              <VCardSubtitle>
                运行中 {{ queue.active }} / {{ queue.concurrency }}；共 {{ summary.total }} 条记录
              </VCardSubtitle>
              <template #append>
                <div class="vt-queue-chips">
                  <VChip size="small" color="info" variant="tonal">等待 {{ summary.queued }}</VChip>
                  <VChip size="small" color="primary" variant="tonal">运行 {{ summary.running }}</VChip>
                  <VChip size="small" color="success" variant="tonal">完成 {{ summary.completed }}</VChip>
                  <VChip size="small" color="error" variant="tonal">失败 {{ summary.failed }}</VChip>
                  <VBtn
                    variant="text"
                    size="small"
                    prepend-icon="mdi-broom"
                  class="vt-clear-history"
                  data-testid="clear-history"
                  :disabled="!finishedJobs.length"
                  @click="requestClearFinished"
                >
                    清理历史
                  </VBtn>
                </div>
              </template>
            </VCardItem>
            <VDivider />
            <VCardText class="pa-0">
              <!-- 批量 / 全部操作：取消仅作用于等待中/运行中，删除仅作用于非运行中 -->
              <div class="vt-queue-actions" data-testid="queue-actions">
                <VBtn
                  size="small"
                  variant="tonal"
                  color="warning"
                  prepend-icon="mdi-cancel"
                  class="vt-batch-cancel"
                  data-testid="batch-cancel"
                  :disabled="!canCancelSelected"
                  @click="requestCancelSelected"
                >
                  取消所选（{{ selectedCount }}）
                </VBtn>
                <VBtn
                  size="small"
                  variant="tonal"
                  color="error"
                  prepend-icon="mdi-delete-sweep-outline"
                  class="vt-batch-remove"
                  data-testid="batch-remove"
                  :disabled="!canRemoveSelected"
                  @click="requestRemoveSelected"
                >
                  删除所选（{{ selectedCount }}）
                </VBtn>
                <VDivider vertical class="vt-queue-actions-divider" />
                <VBtn
                  size="small"
                  variant="tonal"
                  color="warning"
                  prepend-icon="mdi-stop-circle-outline"
                  class="vt-cancel-all"
                  data-testid="cancel-all"
                  :disabled="!canCancelAll"
                  @click="requestCancelAll"
                >
                  取消全部
                </VBtn>
                <VBtn
                  size="small"
                  variant="tonal"
                  color="error"
                  prepend-icon="mdi-delete-alert-outline"
                  class="vt-remove-all"
                  data-testid="remove-all"
                  :disabled="!canRemoveAll"
                  @click="requestRemoveAll"
                >
                  删除全部
                </VBtn>
                <VBtn
                  size="small"
                  variant="text"
                  prepend-icon="mdi-close-box-multiple-outline"
                  class="vt-clear-selection"
                  data-testid="clear-selection"
                  :disabled="!hasSelection"
                  @click="clearJobSelection"
                >
                  清除选择
                </VBtn>
                <span class="text-caption text-medium-emphasis vt-selection-count" data-testid="selection-count">
                  {{ selectedCount ? `已选 ${selectedCount} 个任务` : '勾选任务后可批量操作' }}
                </span>
              </div>
              <VAlert v-if="errors.jobs" type="warning" variant="tonal" density="compact" class="ma-3">
                {{ errors.jobs }}
              </VAlert>
              <div v-if="!jobs.length" class="vt-empty">
                <VIcon icon="mdi-playlist-plus" size="36" class="text-medium-emphasis" />
                <div class="text-body-2 text-medium-emphasis mt-2">暂无转码任务。选择文件并加入队列后，进度会显示在这里。</div>
              </div>
              <div v-else class="vt-table-wrap">
                <VTable density="compact" hover class="vt-jobs-table">
                  <thead>
                    <tr>
                      <th class="text-center vt-select-cell" style="width: 48px;">
                        <VCheckbox
                          :model-value="pageAllSelected"
                          :indeterminate="pageSomeSelected"
                          density="compact"
                          hide-details
                          aria-label="选择当前页任务"
                          class="vt-select-page"
                          data-testid="select-page"
                          @update:model-value="togglePageSelection"
                        />
                      </th>
                      <th class="text-start">文件</th>
                      <th class="text-start" style="width: 200px;">状态 / 进度</th>
                      <th class="text-start" style="width: 180px;">编码方案</th>
                      <th class="text-start" style="width: 150px;">大小</th>
                      <th class="text-start" style="width: 150px;">时间</th>
                      <th class="text-start" style="width: 150px;">操作</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="job in pagedJobs" :key="job.id" class="vt-job-row" :data-job-id="job.id">
                      <td class="text-center vt-select-cell">
                        <VCheckbox
                          :model-value="selectedSet.has(job.id)"
                          density="compact"
                          hide-details
                          :aria-label="`选择 ${baseName(job.source)}`"
                          class="vt-job-select"
                          :data-job-id="job.id"
                          @update:model-value="value => toggleJobSelection(job.id, value)"
                        />
                      </td>
                      <td class="vt-path-cell">
                        <div class="text-body-2">{{ baseName(job.source) }}</div>
                        <div class="vt-path text-caption">{{ job.source }}</div>
                        <div v-if="job.dest" class="vt-path text-caption text-medium-emphasis">→ {{ job.dest }}</div>
                        <div v-if="job.error" class="text-caption text-error mt-1">{{ job.error }}</div>
                        <VTooltip v-if="jobWarnings(job).length" location="bottom">
                          <template #activator="{ props: tooltipProps }">
                            <VChip
                              v-bind="tooltipProps"
                              size="x-small"
                              variant="tonal"
                              color="warning"
                              class="mt-1"
                              prepend-icon="mdi-alert-outline"
                            >
                              {{ jobWarnings(job).length }} 条警告
                            </VChip>
                          </template>
                          <div class="vt-tooltip-list">
                            <div v-for="(warning, index) in jobWarnings(job)" :key="index">• {{ warning }}</div>
                          </div>
                        </VTooltip>
                      </td>
                      <td>
                        <VChip size="small" variant="tonal" :color="jobStatusColor(job)">
                          {{ job.status_text || job.status }}
                        </VChip>
                        <VProgressLinear
                          :model-value="job.progress || 0"
                          :color="jobStatusColor(job)"
                          height="6"
                          rounded
                          class="mt-2"
                        />
                        <div class="text-caption text-medium-emphasis mt-1">
                          {{ formatPercent(job.progress) }}
                          <span v-if="job.status === 'running'">
                            <span v-if="job.speed"> · {{ job.speed.toFixed(2) }}x</span>
                            <span v-if="job.fps"> · {{ job.fps.toFixed(1) }} fps</span>
                            <span v-if="job.eta_seconds"> · 剩余 {{ formatEta(job.eta_seconds) }}</span>
                          </span>
                        </div>
                      </td>
                      <td>
                        <div class="text-body-2">{{ job.encoder_label || job.encoder || '-' }}</div>
                        <div class="text-caption text-medium-emphasis">
                          {{ job.hw_decode_label || '-' }} · {{ job.bit_depth || '-' }}-bit
                        </div>
                        <div v-if="job.attempt > 1" class="text-caption text-warning">
                          第 {{ job.attempt }} 次尝试
                        </div>
                      </td>
                      <td class="text-body-2">
                        <div>{{ job.source_size_text || formatSize(job.source_size) }}</div>
                        <div v-if="job.output_size" class="text-caption text-success">
                          → {{ job.output_size_text || formatSize(job.output_size) }}
                        </div>
                      </td>
                      <td class="text-caption">
                        <div>{{ formatTime(job.created_at) }}</div>
                        <div v-if="job.elapsed" class="text-medium-emphasis">耗时 {{ formatDuration(job.elapsed) }}</div>
                      </td>
                      <td>
                        <div class="vt-row-actions">
                          <VBtn
                            v-if="['queued', 'running'].includes(job.status)"
                            size="x-small"
                            variant="tonal"
                            color="warning"
                            class="vt-row-cancel"
                            :data-job-id="job.id"
                            :loading="actionJobId === job.id"
                            @click="jobAction('cancel', job)"
                          >
                            取消
                          </VBtn>
                          <VBtn
                            v-if="['failed', 'cancelled', 'completed'].includes(job.status)"
                            size="x-small"
                            variant="tonal"
                            color="primary"
                            class="vt-row-retry"
                            :data-job-id="job.id"
                            :loading="actionJobId === job.id"
                            @click="jobAction('retry', job)"
                          >
                            重试
                          </VBtn>
                          <VBtn
                            v-if="job.status !== 'running'"
                            size="x-small"
                            variant="text"
                            color="error"
                            class="vt-row-remove"
                            :data-job-id="job.id"
                            :loading="actionJobId === job.id"
                            @click="jobAction('remove', job)"
                          >
                            移除
                          </VBtn>
                        </div>
                      </td>
                    </tr>
                  </tbody>
                </VTable>
              </div>
              <!-- 任务队列分页：仅对渲染做前端分页，统计仍基于全部任务 -->
              <div v-if="jobs.length" class="vt-queue-pager">
                <span class="text-caption text-medium-emphasis">
                  第 {{ jobsPageStart }}-{{ jobsPageEnd }} 条 / 共 {{ jobs.length }} 条
                </span>
                <VSpacer />
                <VSelect
                  v-model="jobsPerPage"
                  :items="PAGE_SIZE_OPTIONS"
                  label="每页条数"
                  density="compact"
                  hide-details
                  class="vt-page-size"
                />
                <VPagination
                  v-model="jobsPage"
                  :length="jobsPageCount"
                  :total-visible="7"
                  density="compact"
                  class="vt-queue-pagination"
                />
              </div>
            </VCardText>
          </VCard>
        </VWindowItem>
      </VWindow>

      <div class="text-caption text-medium-emphasis vt-footer">
        提示：NVENC 只负责“编码”，源编码不支持 NVDEC 时插件会自动用 CPU 解码；显卡不支持的编码会自动回退 CPU。
      </div>
    </div>

    <FilePickerDialog
      v-model="pickerOpen"
      :api="api"
      :initial-path="pickerInitialPath"
      @confirm="appendPickedPaths"
    />

    <ScanDialog
      v-model="scanOpen"
      :api="api"
      :plugin-id="pluginId"
      @add="appendScannedPaths"
    />

    <ConfirmDialog
      :model-value="confirmDialog.open"
      :title="confirmDialog.title"
      :message="confirmDialog.message"
      :items="confirmDialog.items"
      :warnings="confirmDialog.warnings"
      :confirm-text="confirmDialog.confirmText"
      :confirm-color="confirmDialog.confirmColor"
      :loading="confirmDialog.loading"
      :error="confirmDialog.error"
      @update:model-value="value => { if (!value) closeConfirmDialog() }"
      @cancel="closeConfirmDialog"
      @confirm="submitConfirmDialog"
    />
  </div>
</template>

<style scoped>
.vt-page {
  background: rgb(var(--v-theme-background));
  min-height: 100%;
}

.vt-toolbar {
  gap: 4px;
}

.vt-page-body {
  padding: 18px;
}

.vt-cap-card {
  overflow: hidden;
}

.vt-kv {
  align-items: flex-start;
  display: flex;
  gap: 10px;
  margin-bottom: 10px;
}

.vt-kv-label {
  color: rgba(var(--v-theme-on-surface), 0.6);
  flex: 0 0 88px;
  font-size: 0.8rem;
  line-height: 26px;
}

.vt-kv-value {
  align-items: center;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 0.85rem;
  line-height: 26px;
  min-width: 0;
}

.vt-kv-value code {
  background: rgba(var(--v-theme-on-surface), 0.06);
  border-radius: 4px;
  font-size: 0.78rem;
  padding: 1px 5px;
  word-break: break-all;
}

.vt-chips {
  gap: 4px;
}

.vt-notes {
  color: rgba(var(--v-theme-on-surface), 0.6);
  font-size: 0.78rem;
  line-height: 1.5;
}

.vt-note-item {
  margin-right: 12px;
}

.vt-action-row {
  align-items: center;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.vt-section-title {
  font-size: 0.95rem;
  font-weight: 600;
  margin-bottom: 10px;
}

.vt-submit-row {
  align-items: center;
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 16px;
}

.vt-plan-hint {
  align-items: center;
  display: flex;
  font-size: 0.85rem;
}

.vt-probe-wrap,
.vt-table-wrap {
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  border-radius: 8px;
  overflow-x: auto;
}

.vt-probe-table th,
.vt-jobs-table th {
  font-size: 0.75rem;
  white-space: nowrap;
}

.vt-probe-table td,
.vt-jobs-table td {
  vertical-align: top;
}

.vt-path-cell {
  max-width: 420px;
}

.vt-path {
  word-break: break-all;
}

.vt-queue-chips {
  align-items: center;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.vt-queue-actions {
  align-items: center;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 10px 12px;
}

.vt-queue-actions-divider {
  height: 20px;
  margin: 0 2px;
}

.vt-selection-count {
  margin-left: 4px;
}

.vt-select-cell {
  padding-bottom: 0 !important;
  padding-top: 0 !important;
  width: 48px;
}

.vt-queue-pager {
  align-items: center;
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  padding: 8px 12px;
}

.vt-page-size {
  max-width: 140px;
}

.vt-queue-pagination {
  margin-left: auto;
}

.vt-empty {
  align-items: center;
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 48px 16px;
  text-align: center;
}

.vt-row-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.vt-tooltip-list {
  max-width: 460px;
  white-space: normal;
}

.vt-footer {
  padding: 0 4px 8px;
}

@media (max-width: 960px) {
  .vt-page-body {
    padding: 10px;
  }

  .vt-kv-label {
    flex-basis: 72px;
  }
}
</style>
