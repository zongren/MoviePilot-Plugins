import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createVuetify } from 'vuetify'
import { VSelect } from 'vuetify/components'
import * as components from 'vuetify/components'
import * as directives from 'vuetify/directives'
import Config from '../../src/components/Config.vue'
import FilePickerDialog from '../../src/components/FilePickerDialog.vue'
import Page from '../../src/components/Page.vue'
import ScanDialog from '../../src/components/ScanDialog.vue'
import {
  baseName,
  errorMessage,
  formatDuration,
  formatEta,
  formatPercent,
  formatSize,
  isVideoFile,
  parentPath,
  splitPathLines,
  statusColor,
  unwrapResponse,
} from '../../src/provider.js'

const vuetify = createVuetify({ components, directives })

let wrapper = null

afterEach(() => {
  if (wrapper) {
    wrapper.unmount()
    wrapper = null
  }
  document.body.innerHTML = ''
  vi.restoreAllMocks()
})

function mountComponent(component, props) {
  wrapper = mount(component, {
    props,
    global: { plugins: [vuetify] },
    attachTo: document.body,
  })
  return wrapper
}

// 通过按钮文字查找 teleport 到 body 里的 Vuetify 按钮
function findButton(label) {
  return Array.from(document.body.querySelectorAll('button'))
    .find(node => (node.textContent || '').includes(label))
}

// 切换管理页标签页：VWindowItem 未激活时默认不渲染，断言前必须先切到对应标签
async function switchTab(view, label) {
  const tab = Array.from(view.element.querySelectorAll('.v-tab'))
    .find(node => (node.textContent || '').includes(label))
  expect(tab).toBeTruthy()
  tab.click()
  await flushPromises()
  await flushPromises()
}

// 点击 VPagination 中指定的页码按钮
async function clickPage(view, page) {
  const button = Array.from(view.element.querySelectorAll('.v-pagination button'))
    .find(node => (node.textContent || '').trim() === String(page))
  expect(button).toBeTruthy()
  button.click()
  await flushPromises()
}

// 当前任务队列表格实际渲染的行数
function jobRowCount(view) {
  return view.findAll('.vt-jobs-table tbody tr').length
}

const DEFAULTS = {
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
  filename_suffix: '.transcoded',
  remove_source: false,
  overwrite_existing: false,
}

const CAPABILITIES = {
  success: true,
  enabled: true,
  concurrency: 1,
  allowed_roots: ['/medias'],
  defaults: DEFAULTS,
  capabilities: {
    ffmpeg: { path: 'ffmpeg', available: true, version: '8.1.1', error: '' },
    ffprobe: { path: 'ffprobe', available: true, version: '8.1.1' },
    gpu: {
      visible: true,
      devices: [{ index: '0', name: 'NVIDIA GeForce GTX 1080 Ti', memory: '11264 MB', driver: '550.163.01' }],
      family_hints: ['Pascal 架构提示'],
    },
    nvenc: {
      h264: { name: 'h264_nvenc', available: true, reason: '', ten_bit: false, ten_bit_reason: 'H.264 不支持 10-bit' },
      hevc: { name: 'hevc_nvenc', available: true, reason: '', ten_bit: false, ten_bit_reason: '显卡不支持 10-bit' },
      av1: { name: 'av1_nvenc', available: false, reason: '当前 ffmpeg 构建未包含 av1_nvenc', ten_bit: false, ten_bit_reason: '' },
    },
    available_nvenc_codecs: ['h264', 'hevc'],
    cpu: {
      h264: { encoder: 'libx264', available: true },
      hevc: { encoder: 'libx265', available: true },
      av1: { encoder: 'libsvtav1', available: true },
      vp9: { encoder: 'libvpx-vp9', available: true },
    },
    hwaccels: ['cuda'],
    filters: ['fps', 'scale', 'tonemap', 'zscale'],
    warnings: ['测试警告：显卡不支持 AV1 编码'],
    notes: ['Pascal 架构提示'],
    detected_at: 1763510000,
    elapsed_ms: 1200,
  },
}

function createPageApi() {
  const job = {
    id: 'abc123',
    source: '/medias/Movies/示例 (2024)/示例 (2024) - 1080p.mkv',
    dest: '/medias/Movies/示例 (2024)/示例 (2024) - 1080p.transcoded.mkv',
    status: 'running',
    status_text: '转码中',
    progress: 42.5,
    encoder: 'hevc_nvenc',
    encoder_label: 'H.265 NVENC（GPU）',
    encoder_kind: 'nvenc',
    hw_decode: true,
    hw_decode_label: 'NVDEC（GPU 解码）',
    bit_depth: 8,
    attempt: 1,
    source_size_text: '2.1 GB',
    output_size: 0,
    created_at: 1763510000,
    elapsed: 125,
    speed: 2.35,
    fps: 55.1,
    eta_seconds: 360,
    warnings: ['示例警告'],
    error: '',
    attempt_history: [],
    source_removed: false,
  }
  return {
    get: vi.fn(async url => {
      if (url === 'plugin/VideoTranscoder/capabilities') return CAPABILITIES
      if (url === 'plugin/VideoTranscoder/jobs') {
        return {
          success: true,
          jobs: [job],
          summary: { total: 1, queued: 0, running: 1, completed: 0, failed: 0, cancelled: 0 },
          active: 1,
          concurrency: 1,
          running: true,
          enabled: true,
        }
      }
      throw new Error(`unexpected GET ${url}`)
    }),
    post: vi.fn(async url => {
      throw new Error(`unexpected POST ${url}`)
    }),
  }
}

// 分页测试用 API：可动态调整任务总数，用于验证刷新后页码收敛
function createPagedPageApi(initialCount = 25) {
  const state = { jobCount: initialCount }
  const buildJob = index => ({
    id: `job-${index + 1}`,
    source: `/medias/Movies/分页示例 ${String(index + 1).padStart(2, '0')}.mkv`,
    dest: '',
    status: 'completed',
    status_text: '已完成',
    progress: 100,
    encoder: 'hevc_nvenc',
    encoder_label: 'H.265 NVENC（GPU）',
    encoder_kind: 'nvenc',
    hw_decode: true,
    hw_decode_label: 'NVDEC（GPU 解码）',
    bit_depth: 8,
    attempt: 1,
    source_size: 1073741824,
    source_size_text: '1.0 GB',
    output_size: 0,
    created_at: 1763510000 + index,
    elapsed: 60,
    warnings: [],
    error: '',
    attempt_history: [],
    source_removed: false,
  })
  return {
    state,
    get: vi.fn(async url => {
      if (url === 'plugin/VideoTranscoder/capabilities') return CAPABILITIES
      if (url === 'plugin/VideoTranscoder/jobs') {
        const jobs = Array.from({ length: state.jobCount }, (_, index) => buildJob(index))
        return {
          success: true,
          jobs,
          summary: {
            total: jobs.length,
            queued: 0,
            running: 0,
            completed: jobs.length,
            failed: 0,
            cancelled: 0,
          },
          active: 0,
          concurrency: 1,
          running: false,
          enabled: true,
        }
      }
      throw new Error(`unexpected GET ${url}`)
    }),
    post: vi.fn(async url => {
      throw new Error(`unexpected POST ${url}`)
    }),
  }
}

describe('provider helpers', () => {
  it('handles response unwrapping and path helpers', () => {
    expect(unwrapResponse({ data: { data: { a: 1 } } })).toEqual({ a: 1 })
    expect(unwrapResponse({ data: { a: 1 } })).toEqual({ a: 1 })
    expect(isVideoFile('a.MKV')).toBe(true)
    expect(isVideoFile('a.txt')).toBe(false)
    expect(splitPathLines(' /a.mkv \n\n/b.mp4 ')).toEqual(['/a.mkv', '/b.mp4'])
    expect(baseName('/a/b.mkv')).toBe('b.mkv')
    expect(parentPath('/a/b.mkv')).toBe('/a')
    expect(errorMessage({ message: 'boom' })).toBe('boom')
    expect(statusColor('failed')).toBe('error')
  })

  it('formats sizes, durations and percentages', () => {
    expect(formatSize(0)).toBe('-')
    expect(formatSize(1536)).toContain('KB')
    expect(formatDuration(3661)).toBe('1:01:01')
    expect(formatEta(3660)).toContain('时')
    expect(formatPercent(42.5)).toBe('42.5%')
  })
})

describe('VideoTranscoder FilePickerDialog.vue', () => {
  it('lists folders with checkboxes and can add the current folder', async () => {
    const api = {
      get: vi.fn(async url => {
        if (url === 'system/setting/public/Storages') return { data: [] }
        throw new Error(`unexpected GET ${url}`)
      }),
      post: vi.fn(async (url, body) => {
        if (url !== 'storage/list') throw new Error(`unexpected POST ${url}`)
        expect(body.path).toBe('/medias')
        return {
          data: [
            { type: 'dir', name: 'TV', path: '/medias/TV' },
            { type: 'file', name: 'movie.mkv', path: '/medias/movie.mkv', size: 1024, modify_time: 0 },
          ],
        }
      }),
    }
    const view = mountComponent(FilePickerDialog, { api, modelValue: false, initialPath: '/medias' })
    await view.setProps({ modelValue: true })
    await flushPromises()
    await flushPromises()

    expect(document.body.textContent).toContain('选择视频文件或文件夹')
    expect(document.body.textContent).toContain('TV')
    expect(document.body.textContent).toContain('递归')
    // 文件夹与视频文件都提供勾选框
    expect(document.body.querySelectorAll('.v-checkbox').length).toBeGreaterThanOrEqual(2)

    const folderButton = Array.from(document.body.querySelectorAll('button'))
      .find(node => (node.textContent || '').includes('添加当前文件夹'))
    expect(folderButton).toBeTruthy()
    folderButton.click()
    await flushPromises()
    expect(wrapper.emitted('confirm')[0][0]).toEqual(['/medias'])
  })
})

describe('VideoTranscoder ScanDialog.vue', () => {
  const SCAN_ROOTS = {
    success: true,
    roots: [
      {
        path: '/medias/Movies',
        name: '电影',
        media_type: 'movie',
        storage: 'local',
        source: 'library',
        allowed: true,
        exists: true,
      },
      {
        path: '/media2/TV',
        name: '',
        media_type: 'tv',
        storage: 'local',
        source: 'library',
        allowed: false,
        exists: true,
      },
    ],
    configured: [],
    allowed_roots: ['/medias'],
    warnings: ['自动检测媒体库失败，已回退到“允许的根目录”'],
    limits: { max_files: 20000, max_results: 2000, workers: 4 },
  }

  const ROWS = [
    {
      path: '/medias/Movies/4K电影 (2024)/4K电影 (2024).mkv',
      name: '4K电影 (2024).mkv',
      directory: '/medias/Movies/4K电影 (2024)',
      width: 3840,
      height: 2160,
      resolution: '3840x2160',
      resolution_class: '2160p',
      resolution_label: '4K',
      fps: 59.94,
      fps_text: '59.94',
      bit_rate: 20000000,
      bit_rate_text: '20.0 Mbps',
      size: 21474836480,
      size_text: '20.0 GB',
      duration: 7200,
      duration_text: '2:00:00',
      codec: 'hevc',
      codec_label: 'H.265 / HEVC',
      bit_depth: 10,
      hdr: true,
      container: 'mkv',
    },
    {
      path: '/medias/Movies/1080p电影/1080p电影.mp4',
      name: '1080p电影.mp4',
      directory: '/medias/Movies/1080p电影',
      width: 1920,
      height: 1080,
      resolution: '1920x1080',
      resolution_class: '1080p',
      resolution_label: '1080p',
      fps: 23.976,
      fps_text: '23.976',
      bit_rate: 8000000,
      bit_rate_text: '8.0 Mbps',
      size: 4294967296,
      size_text: '4.0 GB',
      duration: 6900,
      duration_text: '1:55:00',
      codec: 'h264',
      codec_label: 'H.264 / AVC',
      bit_depth: 8,
      hdr: false,
      container: 'mp4',
    },
  ]

  const FILTERS = {
    min_resolution: '2160p',
    max_resolution: 'any',
    min_fps: null,
    max_fps: null,
    min_bitrate: 10,
    max_bitrate: null,
    codecs: [],
    hdr_only: false,
    keyword: '',
  }

  function completedScan() {
    return {
      id: 'scan-1',
      status: 'completed',
      status_text: '已完成',
      phase: 'done',
      message: '扫描完成',
      roots: ['/medias/Movies'],
      filters: { ...FILTERS },
      filters_text: '分辨率≥2160p；码率≥10Mbps',
      total: 12,
      scanned: 12,
      matched: 2,
      failed: 1,
      progress: 100,
      truncated: false,
      results_truncated: false,
      cancel_requested: false,
      started_at: 1763510000,
      finished_at: 1763510010,
      elapsed: 9.8,
      current_path: '',
      warnings: ['示例扫描警告'],
      errors: [{ path: '/medias/Movies/bad.mkv', message: 'ffprobe 超时' }],
      rows: ROWS,
    }
  }

  function runningScan() {
    return {
      id: 'scan-1',
      status: 'running',
      status_text: '扫描中',
      phase: 'probing',
      message: '扫描中',
      roots: ['/medias/Movies'],
      filters: { ...FILTERS },
      filters_text: '分辨率≥2160p；码率≥10Mbps',
      total: 100,
      scanned: 40,
      matched: 1,
      failed: 0,
      progress: 40,
      truncated: false,
      results_truncated: false,
      cancel_requested: false,
      started_at: 1763510000,
      finished_at: 0,
      elapsed: 12.3,
      current_path: '/medias/Movies/正在探测.mkv',
      warnings: [],
      errors: [],
      rows: [],
    }
  }

  function createScanApi({
    startResponse = { success: true, scan_id: 'scan-1', message: '扫描已开始', scan: null },
    statusResponse = null,
  } = {}) {
    const state = { started: false }
    return {
      get: vi.fn(async url => {
        if (url === 'plugin/VideoTranscoder/scan/roots') return SCAN_ROOTS
        throw new Error(`unexpected GET ${url}`)
      }),
      post: vi.fn(async (url, body) => {
        if (url === 'plugin/VideoTranscoder/scan/status') {
          if (!state.started) return { success: true, scan: null, message: '尚未开始扫描' }
          return { success: true, scan: statusResponse || startResponse?.scan || null }
        }
        if (url === 'plugin/VideoTranscoder/scan/start') {
          state.started = true
          return startResponse
        }
        if (url === 'plugin/VideoTranscoder/scan/cancel') {
          return { success: true, message: '正在停止扫描' }
        }
        throw new Error(`unexpected POST ${url}`)
      }),
    }
  }

  it('loads auto-detected roots, warns about disallowed folders and toggles directory chips', async () => {
    const api = createScanApi()
    const view = mountComponent(ScanDialog, { api, modelValue: false })
    await view.setProps({ modelValue: true })
    await flushPromises()
    await flushPromises()

    expect(api.get).toHaveBeenCalledWith('plugin/VideoTranscoder/scan/roots')
    expect(document.body.textContent).toContain('电影')
    expect(document.body.textContent).toContain('自动检测媒体库失败')
    // 默认全选检测到的目录（含不在允许根目录内的目录，仍允许扫描但给出警示）
    expect(document.body.textContent).toContain('不在“允许的根目录”内')
    expect(findButton('开始扫描').disabled).toBe(false)

    // 点击目录 chip 可切换勾选状态
    const movieChip = Array.from(document.body.querySelectorAll('.vt-root-chip'))
      .find(node => (node.textContent || '').includes('电影'))
    expect(movieChip).toBeTruthy()
    movieChip.click()
    await flushPromises()
    findButton('开始扫描').click()
    await flushPromises()
    const startCall = api.post.mock.calls.find(([url]) => url === 'plugin/VideoTranscoder/scan/start')
    expect(startCall).toBeTruthy()
    expect(startCall[1].roots).toEqual(['/media2/TV'])

    findButton('清空目录').click()
    await flushPromises()
    expect(findButton('开始扫描').disabled).toBe(true)

    findButton('全选媒体库').click()
    await flushPromises()
    expect(findButton('开始扫描').disabled).toBe(false)
  })

  it('keeps unselected root chips visible after restoring a scan (VChip model-value regression)', async () => {
    // 回归：Vuetify 3.7 的 VChip modelValue=false 会让整个 chip 渲染为注释节点而不可见，
    // 因此目录 chip 的选中态不能用 :model-value 表达，否则恢复扫描后未选目录会全部消失。
    const completed = completedScan()
    const api = {
      get: vi.fn(async url => {
        if (url === 'plugin/VideoTranscoder/scan/roots') return SCAN_ROOTS
        throw new Error(`unexpected GET ${url}`)
      }),
      post: vi.fn(async url => {
        if (url === 'plugin/VideoTranscoder/scan/status') return { success: true, scan: completed }
        throw new Error(`unexpected POST ${url}`)
      }),
    }
    const view = mountComponent(ScanDialog, { api, modelValue: false })
    await view.setProps({ modelValue: true })
    await flushPromises()
    await flushPromises()

    const chips = Array.from(document.body.querySelectorAll('.vt-root-chip'))
    expect(chips).toHaveLength(2)
    expect(chips.filter(node => node.classList.contains('vt-root-chip--selected'))).toHaveLength(1)
    expect(chips.filter(node => node.classList.contains('vt-root-chip--idle'))).toHaveLength(1)
    expect(document.body.textContent).toContain('已选 1')

    // 点击未选中的目录后：仍然可见、变为选中，且已选计数增加
    const tvChip = chips.find(node => (node.textContent || '').includes('TV'))
    expect(tvChip).toBeTruthy()
    tvChip.click()
    await flushPromises()
    const chipsAfter = Array.from(document.body.querySelectorAll('.vt-root-chip'))
    expect(chipsAfter).toHaveLength(2)
    expect(chipsAfter.filter(node => node.classList.contains('vt-root-chip--selected'))).toHaveLength(2)
    expect(document.body.textContent).toContain('已选 2')
  })

  it('applies the 4K high-bitrate preset and posts the contract request body', async () => {
    const running = runningScan()
    const api = createScanApi({
      startResponse: { success: true, scan_id: 'scan-1', message: '扫描已开始：2 个目录', scan: running },
      statusResponse: running,
    })
    const view = mountComponent(ScanDialog, { api, modelValue: false })
    await view.setProps({ modelValue: true })
    await flushPromises()
    await flushPromises()

    findButton('4K 高码率（≥10Mbps）').click()
    await flushPromises()
    findButton('开始扫描').click()
    await flushPromises()
    await flushPromises()

    const startCall = api.post.mock.calls.find(([url]) => url === 'plugin/VideoTranscoder/scan/start')
    expect(startCall).toBeTruthy()
    expect(startCall[1].roots).toEqual(['/medias/Movies', '/media2/TV'])
    expect(startCall[1].filters).toEqual({
      min_resolution: '2160p',
      max_resolution: 'any',
      min_fps: null,
      max_fps: null,
      min_bitrate: 10,
      max_bitrate: null,
      codecs: [],
      hdr_only: false,
      keyword: '',
    })

    // 运行中显示取消按钮，点击后按 scan_id 请求取消
    expect(findButton('取消扫描')).toBeTruthy()
    expect(document.body.textContent).toContain('扫描中')
    findButton('取消扫描').click()
    await flushPromises()
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('plugin/VideoTranscoder/scan/cancel', { scan_id: 'scan-1' })
  })

  it('restores an existing scan, renders rows, selects all and emits the selected paths', async () => {
    const completed = completedScan()
    const api = {
      get: vi.fn(async url => {
        if (url === 'plugin/VideoTranscoder/scan/roots') return SCAN_ROOTS
        throw new Error(`unexpected GET ${url}`)
      }),
      post: vi.fn(async (url, body) => {
        if (url === 'plugin/VideoTranscoder/scan/status') {
          return { success: true, scan: completed, include_rows: Boolean(body?.include_rows) }
        }
        throw new Error(`unexpected POST ${url}`)
      }),
    }
    const view = mountComponent(ScanDialog, { api, modelValue: false })
    await view.setProps({ modelValue: true })
    await flushPromises()
    await flushPromises()

    // 打开弹窗即恢复上次扫描结果（include_rows=true 时返回完整 rows）
    expect(api.post).toHaveBeenCalledWith(
      'plugin/VideoTranscoder/scan/status',
      expect.objectContaining({ include_rows: false }),
    )
    expect(api.post).toHaveBeenCalledWith(
      'plugin/VideoTranscoder/scan/status',
      expect.objectContaining({ include_rows: true }),
    )
    expect(api.post).toHaveBeenCalledWith(
      'plugin/VideoTranscoder/scan/status',
      expect.objectContaining({ scan_id: 'scan-1', include_rows: true }),
    )
    expect(document.body.textContent).toContain('4K电影 (2024).mkv')
    expect(document.body.textContent).toContain('3840x2160')
    expect(document.body.textContent).toContain('H.265 / HEVC')
    expect(document.body.textContent).toContain('20.0 Mbps')
    expect(document.body.textContent).toContain('共扫描 12 个视频，匹配 2 个，探测失败 1 个')
    expect(document.body.textContent).toContain('查看无法读取的文件（1）')

    // 全选 → 清空 → 再全选，添加按钮计数与禁用态随之变化
    findButton('全选（2）').click()
    await flushPromises()
    findButton('清空选择').click()
    await flushPromises()
    expect(findButton('添加所选（0）到转码列表').disabled).toBe(true)

    findButton('全选（2）').click()
    await flushPromises()
    const addButton = findButton('添加所选（2）到转码列表')
    expect(addButton.disabled).toBe(false)
    addButton.click()
    await flushPromises()

    const emittedAdd = view.emitted('add')
    expect(emittedAdd).toBeTruthy()
    expect(emittedAdd[0][0]).toEqual(ROWS.map(row => row.path))
    // 添加后关闭弹窗
    const updates = view.emitted('update:modelValue')
    expect(updates[updates.length - 1][0]).toBe(false)
  })

  it('shows the failed-probe panel even when nothing matched', async () => {
    const failedScan = {
      ...completedScan(),
      status: 'completed',
      matched: 0,
      failed: 3,
      rows: [],
      errors: [{ path: '/medias/Movies/bad.mkv', message: 'ffprobe 超时' }],
    }
    const api = {
      get: vi.fn(async url => {
        if (url === 'plugin/VideoTranscoder/scan/roots') return SCAN_ROOTS
        throw new Error(`unexpected GET ${url}`)
      }),
      post: vi.fn(async url => {
        if (url === 'plugin/VideoTranscoder/scan/status') return { success: true, scan: failedScan }
        throw new Error(`unexpected POST ${url}`)
      }),
    }
    const view = mountComponent(ScanDialog, { api, modelValue: false })
    await view.setProps({ modelValue: true })
    await flushPromises()
    await flushPromises()

    expect(document.body.textContent).toContain('没有匹配的影视文件')
    expect(document.body.textContent).toContain('查看无法读取的文件（3）')
  })

  it('starts a scan with default filters that match all videos', async () => {
    const api = createScanApi({
      startResponse: { success: true, scan_id: 'scan-default', message: '扫描已开始：2 个目录', scan: null },
    })
    const view = mountComponent(ScanDialog, { api, modelValue: false })
    await view.setProps({ modelValue: true })
    await flushPromises()
    await flushPromises()

    findButton('重置').click()
    await flushPromises()
    findButton('开始扫描').click()
    await flushPromises()
    const startCall = api.post.mock.calls.find(([url]) => url === 'plugin/VideoTranscoder/scan/start')
    expect(startCall).toBeTruthy()
    expect(startCall[1].filters).toEqual({
      min_resolution: 'any',
      max_resolution: 'any',
      min_fps: null,
      max_fps: null,
      min_bitrate: null,
      max_bitrate: null,
      codecs: [],
      hdr_only: false,
      keyword: '',
    })
  })
})

describe('VideoTranscoder Page.vue copy video mode', () => {
  it('hides video encode options when copying the video stream', async () => {
    const api = createPageApi()
    const view = mountComponent(Page, { api })
    await flushPromises()
    await flushPromises()

    // 默认激活“运行环境与硬件加速”，需先切到“新建转码任务”
    expect(view.text()).toContain('运行环境与硬件加速')
    await switchTab(view, '新建转码任务')
    expect(view.text()).toContain('速度预设')

    const videoModeSelect = view.findAllComponents(VSelect)
      .find(node => node.props('label') === '视频处理')
    expect(videoModeSelect).toBeTruthy()
    expect(videoModeSelect.props('items').map(item => item.value)).toContain('copy')
    videoModeSelect.setValue('copy')
    await flushPromises()

    expect(view.text()).toContain('已选择复制原视频流')
    expect(view.text()).not.toContain('速度预设')
  })

  it('submits paths and video_mode to the add-jobs API', async () => {
    const api = createPageApi()
    api.post = vi.fn(async url => {
      if (url === 'plugin/VideoTranscoder/jobs/add') {
        return { success: true, created: [], skipped: [], message: '已加入 1 个任务' }
      }
      throw new Error(`unexpected POST ${url}`)
    })
    const view = mountComponent(Page, { api })
    await flushPromises()
    await flushPromises()
    await switchTab(view, '新建转码任务')

    const textarea = view.find('textarea')
    expect(textarea.exists()).toBe(true)
    await textarea.setValue('/medias/TV/Show/Season 01')
    await flushPromises()

    const addButton = Array.from(view.element.querySelectorAll('button'))
      .find(node => (node.textContent || '').includes('加入转码队列'))
    expect(addButton).toBeTruthy()
    expect(addButton.disabled).toBe(false)
    addButton.click()
    await flushPromises()

    expect(api.post).toHaveBeenCalledWith(
      'plugin/VideoTranscoder/jobs/add',
      expect.objectContaining({
        paths: ['/medias/TV/Show/Season 01'],
        options: expect.objectContaining({ video_mode: 'encode' }),
      }),
    )
  })
})

describe('VideoTranscoder Config.vue', () => {
  it('loads the JSON form and emits the whole model on save', async () => {
    const conf = [
      {
        component: 'VForm',
        content: [
          {
            component: 'VSwitch',
            props: { model: 'enabled', label: '启用插件' },
          },
        ],
      },
    ]
    const api = {
      get: vi.fn(async url => {
        expect(url).toBe('plugin/form/VideoTranscoder')
        return { data: { data: { conf, model: { ...DEFAULTS, enabled: true } } } }
      }),
    }
    const view = mountComponent(Config, { api })
    await flushPromises()
    expect(view.text()).toContain('视频转码配置')
    expect(view.text()).toContain('启用插件')

    const save = Array.from(view.element.querySelectorAll('button'))
      .find(node => (node.textContent || '').includes('保存'))
    expect(save).toBeTruthy()
    save.click()
    await flushPromises()
    const emitted = view.emitted('save')
    expect(emitted).toBeTruthy()
    expect(emitted[0][0]).toMatchObject({ enabled: true, codec: 'hevc' })
  })
})

describe('VideoTranscoder Page.vue', () => {
  it('renders three tabs, defaults to the environment tab and switches pages', async () => {
    const api = createPageApi()
    const view = mountComponent(Page, { api })
    await flushPromises()
    await flushPromises()

    const tabTexts = Array.from(view.element.querySelectorAll('.v-tab'))
      .map(node => node.textContent || '')
    expect(tabTexts.some(text => text.includes('运行环境与硬件加速'))).toBe(true)
    expect(tabTexts.some(text => text.includes('新建转码任务'))).toBe(true)
    expect(tabTexts.some(text => text.includes('任务队列'))).toBe(true)

    // 默认激活“运行环境与硬件加速”
    expect(view.text()).toContain('视频转码')
    expect(view.text()).toContain('GTX 1080 Ti')
    expect(view.text()).toContain('测试警告')
    // VWindowItem 非激活页默认不渲染：未切换前“新建转码任务”的路径输入框不存在
    expect(view.find('textarea').exists()).toBe(false)
    expect(api.get).toHaveBeenCalledWith('plugin/VideoTranscoder/capabilities')
    expect(api.get).toHaveBeenCalledWith('plugin/VideoTranscoder/jobs')

    // “新建转码任务”标签页：加入队列按钮
    await switchTab(view, '新建转码任务')
    const buttons = Array.from(view.element.querySelectorAll('button'))
      .map(node => node.textContent || '')
    expect(buttons.some(text => text.includes('加入转码队列'))).toBe(true)

    // “任务队列”标签页：任务行与统计
    await switchTab(view, '任务队列')
    expect(view.text()).toContain('示例 (2024) - 1080p.mkv')
    expect(view.text()).toContain('H.265 NVENC（GPU）')
    expect(view.text()).toContain('42.5%')
  })
})

describe('VideoTranscoder Page.vue job queue pagination', () => {
  it('paginates 20 rows by default, shows page 2 and supports 50 rows per page', async () => {
    const api = createPagedPageApi(25)
    const view = mountComponent(Page, { api })
    await flushPromises()
    await flushPromises()
    await switchTab(view, '任务队列')

    expect(view.text()).toContain('第 1-20 条 / 共 25 条')
    expect(jobRowCount(view)).toBe(20)
    expect(view.findAll('.vt-jobs-table tbody tr')[0].text()).toContain('分页示例 01.mkv')
    expect(view.text()).toContain('共 25 条记录')
    // 标签页头部计数基于全部任务，而非当前页
    const jobsTab = Array.from(view.element.querySelectorAll('.v-tab'))
      .find(node => (node.textContent || '').includes('任务队列'))
    expect(jobsTab).toBeTruthy()
    expect(jobsTab.textContent).toContain('25')

    await clickPage(view, 2)
    expect(view.text()).toContain('第 21-25 条 / 共 25 条')
    expect(jobRowCount(view)).toBe(5)
    expect(view.findAll('.vt-jobs-table tbody tr')[0].text()).toContain('分页示例 21.mkv')

    const perPageSelect = view.findAllComponents(VSelect)
      .find(node => node.props('label') === '每页条数')
    expect(perPageSelect).toBeTruthy()
    expect(perPageSelect.props('items')).toEqual([10, 20, 50, 100])
    perPageSelect.setValue(50)
    await flushPromises()
    expect(view.text()).toContain('第 1-25 条 / 共 25 条')
    expect(jobRowCount(view)).toBe(25)
  })

  it('clamps the current page when the job count shrinks after a refresh', async () => {
    const api = createPagedPageApi(25)
    const view = mountComponent(Page, { api })
    await flushPromises()
    await flushPromises()
    await switchTab(view, '任务队列')

    await clickPage(view, 2)
    expect(view.text()).toContain('第 21-25 条 / 共 25 条')

    // 模拟自动刷新/清理历史后任务数减少：当前页 2 越界，应收敛到第 1 页
    api.state.jobCount = 5
    const refreshButton = Array.from(view.element.querySelectorAll('button'))
      .find(node => (node.textContent || '').trim() === '刷新')
    expect(refreshButton).toBeTruthy()
    refreshButton.click()
    await flushPromises()
    await flushPromises()

    expect(view.text()).toContain('第 1-5 条 / 共 5 条')
    expect(jobRowCount(view)).toBe(5)
  })

  it('keeps the empty state and hides the pager when the queue is empty', async () => {
    const api = createPagedPageApi(0)
    const view = mountComponent(Page, { api })
    await flushPromises()
    await flushPromises()
    await switchTab(view, '任务队列')

    expect(view.text()).toContain('暂无转码任务')
    expect(view.find('.vt-jobs-table').exists()).toBe(false)
    expect(view.find('.vt-queue-pager').exists()).toBe(false)
  })
})

describe('VideoTranscoder Page.vue media scan integration', () => {
  it('opens the scan dialog and appends scanned paths to the target path list', async () => {
    const baseApi = createPageApi()
    const baseGet = baseApi.get
    const scanRoots = {
      success: true,
      roots: [
        {
          path: '/medias/Movies',
          name: '电影',
          media_type: 'movie',
          storage: 'local',
          source: 'library',
          allowed: true,
          exists: true,
        },
      ],
      configured: [],
      allowed_roots: ['/medias'],
      warnings: [],
      limits: { max_files: 20000, max_results: 2000, workers: 4 },
    }
    const api = {
      get: vi.fn(async url => {
        if (url === 'plugin/VideoTranscoder/scan/roots') return scanRoots
        return baseGet(url)
      }),
      post: vi.fn(async url => {
        if (url === 'plugin/VideoTranscoder/scan/status') return { success: true, scan: null }
        throw new Error(`unexpected POST ${url}`)
      }),
    }
    const view = mountComponent(Page, { api })
    await flushPromises()
    await flushPromises()
    // “媒体库筛选”入口在“新建转码任务”标签页
    await switchTab(view, '新建转码任务')

    const openButton = Array.from(view.element.querySelectorAll('button'))
      .find(node => (node.textContent || '').includes('媒体库筛选'))
    expect(openButton).toBeTruthy()
    openButton.click()
    await flushPromises()
    await flushPromises()

    expect(api.get).toHaveBeenCalledWith('plugin/VideoTranscoder/scan/roots')
    expect(document.body.textContent).toContain('扫描目录')

    const dialog = view.findComponent(ScanDialog)
    expect(dialog.exists()).toBe(true)
    dialog.vm.$emit('add', ['/medias/Movies/A.mkv', '/medias/Movies/B.mkv'])
    await flushPromises()

    const textarea = view.find('textarea')
    expect(textarea.element.value.split('\n')).toEqual(['/medias/Movies/A.mkv', '/medias/Movies/B.mkv'])
    expect(view.text()).toContain('已从媒体库筛选结果添加 2 个视频到转码列表（当前共 2 条）')

    // 重复添加相同文件时只提示，不产生重复路径
    dialog.vm.$emit('add', ['/medias/Movies/A.mkv'])
    await flushPromises()
    expect(view.text()).toContain('所选文件已在转码列表中')
    expect(view.find('textarea').element.value.split('\n')).toHaveLength(2)

    // 切页后全局 notice 与已填写的路径都不丢失
    await switchTab(view, '运行环境与硬件加速')
    expect(view.text()).toContain('所选文件已在转码列表中')
    await switchTab(view, '新建转码任务')
    expect(view.find('textarea').element.value).toContain('/medias/Movies/A.mkv')
  })
})
