import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createVuetify } from 'vuetify'
import { VSelect } from 'vuetify/components'
import * as components from 'vuetify/components'
import * as directives from 'vuetify/directives'
import Config from '../../src/components/Config.vue'
import FilePickerDialog from '../../src/components/FilePickerDialog.vue'
import Page from '../../src/components/Page.vue'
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

describe('VideoTranscoder Page.vue copy video mode', () => {
  it('hides video encode options when copying the video stream', async () => {
    const api = createPageApi()
    const view = mountComponent(Page, { api })
    await flushPromises()
    await flushPromises()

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
  it('renders hardware capabilities and the job queue', async () => {
    const api = createPageApi()
    const view = mountComponent(Page, { api })
    await flushPromises()
    await flushPromises()

    expect(view.text()).toContain('视频转码')
    expect(view.text()).toContain('GTX 1080 Ti')
    expect(view.text()).toContain('测试警告')
    expect(view.text()).toContain('示例 (2024) - 1080p.mkv')
    expect(view.text()).toContain('H.265 NVENC（GPU）')
    expect(view.text()).toContain('42.5%')
    expect(api.get).toHaveBeenCalledWith('plugin/VideoTranscoder/capabilities')
    expect(api.get).toHaveBeenCalledWith('plugin/VideoTranscoder/jobs')

    const buttons = Array.from(view.element.querySelectorAll('button'))
      .map(node => node.textContent || '')
    expect(buttons.some(text => text.includes('加入转码队列'))).toBe(true)
  })
})
