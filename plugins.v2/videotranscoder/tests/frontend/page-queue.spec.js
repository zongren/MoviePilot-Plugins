import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createVuetify } from 'vuetify'
import { VSwitch, VTextField } from 'vuetify/components'
import * as components from 'vuetify/components'
import * as directives from 'vuetify/directives'
import Page from '../../src/components/Page.vue'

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
  filename_suffix: '',
  remove_source: true,
  overwrite_existing: false,
}

const CAPABILITIES = {
  success: true,
  enabled: true,
  concurrency: 1,
  allowed_roots: ['/medias'],
  defaults: DEFAULTS,
  capabilities: {
    ffmpeg: { path: 'ffmpeg', available: true, version: '8.1.1' },
    ffprobe: { path: 'ffprobe', available: true, version: '8.1.1' },
    gpu: {
      devices: [{ index: '0', name: 'NVIDIA GeForce GTX 1080 Ti', memory: '11264 MB', driver: '550.163.01' }],
    },
    nvenc: {
      h264: { name: 'h264_nvenc', available: true, reason: '', ten_bit: false },
      hevc: { name: 'hevc_nvenc', available: true, reason: '', ten_bit: false },
      av1: { name: 'av1_nvenc', available: false, reason: '不可用', ten_bit: false },
    },
    available_nvenc_codecs: ['h264', 'hevc'],
    cpu: {
      h264: { encoder: 'libx264', available: true },
      hevc: { encoder: 'libx265', available: true },
      av1: { encoder: 'libsvtav1', available: true },
      vp9: { encoder: 'libvpx-vp9', available: true },
    },
    hwaccels: ['cuda'],
    warnings: [],
    notes: [],
    detected_at: 1763510000,
  },
}

const STATUS_TEXT = {
  queued: '等待中',
  running: '转码中',
  completed: '已完成',
  failed: '失败',
  cancelled: '已取消',
}

function makeJob(index, overrides = {}) {
  const status = overrides.status || 'completed'
  return {
    id: `job-${index}`,
    source: `/medias/Movies/示例 ${String(index).padStart(2, '0')}.mkv`,
    dest: '',
    status,
    status_text: STATUS_TEXT[status] || status,
    progress: status === 'completed' ? 100 : 0,
    encoder: 'hevc_nvenc',
    encoder_label: 'H.265 NVENC（GPU）',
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
    ...overrides,
  }
}

function summarize(jobs) {
  const summary = { total: jobs.length, queued: 0, running: 0, completed: 0, failed: 0, cancelled: 0 }
  for (const job of jobs) {
    if (summary[job.status] !== undefined) summary[job.status] += 1
  }
  return summary
}

function createQueueApi(initialJobs = [], { onPost, capabilities = CAPABILITIES } = {}) {
  const state = { jobs: initialJobs.map(job => ({ ...job })) }
  const get = vi.fn(async url => {
    if (url === 'plugin/VideoTranscoder/capabilities') return capabilities
    if (url === 'plugin/VideoTranscoder/jobs') {
      const jobs = state.jobs.map(job => ({ ...job }))
      return {
        success: true,
        jobs,
        summary: summarize(jobs),
        active: jobs.filter(job => job.status === 'running').length,
        concurrency: 1,
        running: jobs.some(job => job.status === 'running'),
        enabled: true,
      }
    }
    throw new Error(`unexpected GET ${url}`)
  })
  const post = vi.fn(async (url, body) => {
    if (onPost) return onPost(url, body, state)
    if (url === 'plugin/VideoTranscoder/jobs/cancel') {
      return {
        success: true,
        message: body?.all ? '已取消全部可取消任务' : `已取消 ${body?.job_ids?.length || 0} 个任务`,
        cancelled: body?.all ? 1 : (body?.job_ids?.length || 0),
        stopping: 0,
        skipped: 0,
        not_found: 0,
      }
    }
    if (url === 'plugin/VideoTranscoder/jobs/remove') {
      return {
        success: true,
        message: body?.all ? '已删除全部非运行中任务记录' : `已删除 ${body?.job_ids?.length || 0} 条记录`,
        removed: body?.all ? 1 : (body?.job_ids?.length || 0),
        skipped: 0,
        not_found: 0,
      }
    }
    if (url === 'plugin/VideoTranscoder/jobs/clear') {
      return { success: true, removed: 0, message: '已清理 0 条历史记录' }
    }
    if (url === 'plugin/VideoTranscoder/jobs/add') {
      return { success: true, created: [], skipped: [], message: '已加入 1 个任务' }
    }
    if (url === 'plugin/VideoTranscoder/job/cancel') return { success: true, message: '正在停止转码进程' }
    if (url === 'plugin/VideoTranscoder/job/remove') return { success: true, message: '已移除任务记录' }
    if (url === 'plugin/VideoTranscoder/job/retry') return { success: true, message: '已重新加入队列' }
    throw new Error(`unexpected POST ${url}`)
  })
  return { state, get, post }
}

function mountPage(api, props = {}) {
  wrapper = mount(Page, {
    props: { api, ...props },
    global: { plugins: [vuetify] },
    attachTo: document.body,
  })
  return wrapper
}

async function flushUi() {
  await flushPromises()
  await flushPromises()
}

function byTestId(id) {
  return document.body.querySelector(`[data-testid="${id}"]`)
}

function findButton(label, root = document.body) {
  return Array.from(root.querySelectorAll('button'))
    .find(node => (node.textContent || '').includes(label))
}

async function clickButton(node) {
  expect(node).toBeTruthy()
  node.click()
  await flushUi()
}

async function switchTab(view, label) {
  const tab = Array.from(view.element.querySelectorAll('.v-tab'))
    .find(node => (node.textContent || '').includes(label))
  expect(tab).toBeTruthy()
  tab.click()
  await flushUi()
}

async function clickPage(view, page) {
  const button = Array.from(view.element.querySelectorAll('.v-pagination button'))
    .find(node => (node.textContent || '').trim() === String(page))
  expect(button).toBeTruthy()
  button.click()
  await flushUi()
}

function jobRows() {
  return Array.from(document.body.querySelectorAll('.vt-jobs-table tbody tr'))
}

function rowCheckbox(index) {
  return jobRows()[index]?.querySelector('input[type="checkbox"]')
}

function rowCheckboxByJobId(jobId) {
  return document.body.querySelector(`.vt-job-row[data-job-id="${jobId}"] input[type="checkbox"]`)
}

function pageCheckbox() {
  return document.body.querySelector('.vt-jobs-table thead input[type="checkbox"]')
}

async function clickCheckbox(input) {
  expect(input).toBeTruthy()
  input.click()
  await flushUi()
}

function modal() {
  return byTestId('confirm-dialog')
}

function modalButton(which) {
  return byTestId(`confirm-${which}`)
}

function modalPart(selector) {
  return modal()?.querySelector(selector)
}

function modalText() {
  return modal()?.textContent || ''
}

function selectionText() {
  return (byTestId('selection-count')?.textContent || '').trim()
}

function jobsGetCount(api) {
  return api.get.mock.calls.filter(([url]) => url === 'plugin/VideoTranscoder/jobs').length
}

async function expandAdvanced(view) {
  const title = view.element.querySelector('.v-expansion-panel-title')
  expect(title).toBeTruthy()
  title.click()
  await flushUi()
}

function fieldByLabel(view, label) {
  return view.findAllComponents(VTextField).find(node => node.props('label') === label)
}

function switchByLabel(view, label) {
  return view.findAllComponents(VSwitch).find(node => node.props('label') === label)
}

async function mountJobsPage(jobs, options = {}) {
  const api = createQueueApi(jobs, options)
  const view = mountPage(api)
  await flushUi()
  await switchTab(view, '任务队列')
  return { api, view }
}

// ---------------------------------------------------------------- 默认参数
describe('VideoTranscoder Page.vue new defaults', () => {
  it('submits filename_suffix="" and remove_source=true by default', async () => {
    const api = createQueueApi([])
    const view = mountPage(api)
    await flushUi()
    await switchTab(view, '新建转码任务')

    await view.find('textarea').setValue('/medias/Movies/示例 (2024).mkv')
    await flushUi()
    await clickButton(findButton('加入转码队列', view.element))

    const addCall = api.post.mock.calls.find(([url]) => url === 'plugin/VideoTranscoder/jobs/add')
    expect(addCall).toBeTruthy()
    expect(addCall[1].options).toMatchObject({
      container: 'mkv',
      output_mode: 'sibling',
      filename_suffix: '',
      remove_source: true,
    })
  })

  it('keeps INITIAL_OPTIONS new defaults when capabilities are unavailable', async () => {
    const api = createQueueApi([])
    const baseGet = api.get
    api.get = vi.fn(async url => {
      if (url === 'plugin/VideoTranscoder/capabilities') throw new Error('capabilities down')
      return baseGet(url)
    })
    const view = mountPage(api)
    await flushUi()
    await switchTab(view, '新建转码任务')

    await view.find('textarea').setValue('/medias/Movies/示例 (2024).mkv')
    await flushUi()
    await clickButton(findButton('加入转码队列', view.element))

    const addCall = api.post.mock.calls.find(([url]) => url === 'plugin/VideoTranscoder/jobs/add')
    expect(addCall).toBeTruthy()
    expect(addCall[1].options).toMatchObject({
      output_mode: 'sibling',
      filename_suffix: '',
      remove_source: true,
    })
  })

  it('shows in-place replacement hint/warning for defaults, keeps validation warning and resets to defaults', async () => {
    const api = createQueueApi([])
    const view = mountPage(api)
    await flushUi()
    await switchTab(view, '新建转码任务')
    // 不展开“高级选项”也能看到默认原地替换提示，避免误删原片
    expect(byTestId('inplace-default-warning')).toBeTruthy()
    expect(byTestId('inplace-default-warning').textContent).toContain('默认原地替换')
    await expandAdvanced(view)

    // 默认：空后缀 + 删除源文件 + 同目录 = 原地替换
    expect(view.text()).toContain('当前为默认的原地替换模式')
    const suffixField = fieldByLabel(view, '文件名后缀')
    expect(suffixField).toBeTruthy()
    expect(suffixField.props('placeholder')).toContain('留空')
    expect(suffixField.props('hint')).toContain('原地替换')
    const removeSourceSwitch = switchByLabel(view, '成功后删除源文件')
    expect(removeSourceSwitch).toBeTruthy()
    expect(removeSourceSwitch.props('modelValue')).toBe(true)

    // 改成非默认：填写后缀 + 关闭删除源文件
    await removeSourceSwitch.setValue(false)
    await suffixField.setValue('.bak')
    await flushUi()
    expect(view.text()).not.toContain('当前为默认的原地替换模式')
    expect(view.text()).not.toContain('同目录输出时文件名后缀不能为空')
    expect(byTestId('inplace-default-warning')).toBeNull()

    // 空后缀 + 关闭删除源文件：保留原有校验警告
    await suffixField.setValue('')
    await flushUi()
    expect(view.text()).not.toContain('当前为默认的原地替换模式')
    expect(view.text()).toContain('同目录输出时文件名后缀不能为空')

    // 恢复默认参数：回到新的默认组合
    await clickButton(findButton('恢复默认参数', view.element))
    expect(view.text()).toContain('当前为默认的原地替换模式')
    expect(fieldByLabel(view, '文件名后缀').props('modelValue')).toBe('')
    expect(switchByLabel(view, '成功后删除源文件').props('modelValue')).toBe(true)

    await view.find('textarea').setValue('/medias/Movies/示例 (2024).mkv')
    await flushUi()
    await clickButton(findButton('加入转码队列', view.element))
    const addCall = api.post.mock.calls.find(([url]) => url === 'plugin/VideoTranscoder/jobs/add')
    expect(addCall[1].options).toMatchObject({ filename_suffix: '', remove_source: true })
  })
})

// ---------------------------------------------------------------- 多选与批量操作
describe('VideoTranscoder Page.vue task queue selection', () => {
  it('selects rows across pages, toggles current page header, and prunes stale IDs after refresh', async () => {
    const jobs = Array.from({ length: 25 }, (_, index) => makeJob(index + 1, { status: 'queued' }))
    const { api, view } = await mountJobsPage(jobs)

    expect(selectionText()).toBe('勾选任务后可批量操作')
    expect(byTestId('batch-cancel').disabled).toBe(true)
    expect(byTestId('batch-remove').disabled).toBe(true)
    expect(byTestId('clear-selection').disabled).toBe(true)
    expect(pageCheckbox().checked).toBe(false)
    expect(pageCheckbox().getAttribute('aria-checked')).not.toBe('mixed')

    // 表头全选当前页（第 1 页 20 条）
    await clickCheckbox(pageCheckbox())
    expect(selectionText()).toBe('已选 20 个任务')
    expect(pageCheckbox().checked).toBe(true)
    expect(pageCheckbox().getAttribute('aria-checked')).not.toBe('mixed')
    expect(byTestId('batch-cancel').disabled).toBe(false)
    expect(byTestId('batch-cancel').textContent).toContain('取消所选（20）')

    // 第 2 页：表头未选中，可独立全选/取消本页，同时保留第 1 页选择
    await clickPage(view, 2)
    expect(jobRows()).toHaveLength(5)
    expect(pageCheckbox().checked).toBe(false)
    expect(pageCheckbox().getAttribute('aria-checked')).not.toBe('mixed')
    expect(selectionText()).toBe('已选 20 个任务')

    await clickCheckbox(pageCheckbox())
    expect(selectionText()).toBe('已选 25 个任务')
    expect(pageCheckbox().checked).toBe(true)
    expect(pageCheckbox().getAttribute('aria-checked')).not.toBe('mixed')

    await clickCheckbox(pageCheckbox())
    expect(selectionText()).toBe('已选 20 个任务')
    expect(pageCheckbox().checked).toBe(false)

    // 返回第 1 页：跨页选择仍然保留
    await clickPage(view, 1)
    expect(rowCheckbox(0).checked).toBe(true)
    expect(pageCheckbox().checked).toBe(true)
    expect(selectionText()).toBe('已选 20 个任务')

    await clickPage(view, 2)
    // 第 2 页仅勾选前 2 条：表头进入半选状态
    await clickCheckbox(rowCheckbox(0))
    await clickCheckbox(rowCheckbox(1))
    expect(selectionText()).toBe('已选 22 个任务')
    expect(pageCheckbox().checked).toBe(false)
    // Vuetify 3 的 VCheckbox 用 aria-checked="mixed" 表达半选
    expect(pageCheckbox().getAttribute('aria-checked')).toBe('mixed')

    // 刷新后剔除已不存在的任务 ID（job-1、job-21、job-22 消失）
    api.state.jobs = api.state.jobs.filter(job => !['job-1', 'job-21', 'job-22'].includes(job.id))
    const refreshButton = Array.from(view.element.querySelectorAll('button'))
      .find(node => (node.textContent || '').trim() === '刷新')
    expect(refreshButton).toBeTruthy()
    await clickButton(refreshButton)
    expect(selectionText()).toBe('已选 19 个任务')
    expect(jobRows()).toHaveLength(2) // 共 22 条，第 2 页剩 2 条

    // 再次刷新后所有已选 ID 都不存在：选择自动清空
    api.state.jobs = [makeJob(101, { status: 'completed' })]
    await clickButton(refreshButton)
    expect(selectionText()).toBe('勾选任务后可批量操作')
    expect(byTestId('batch-cancel').disabled).toBe(true)
    expect(byTestId('batch-remove').disabled).toBe(true)
    expect(byTestId('clear-selection').disabled).toBe(true)
    expect(jobRows()).toHaveLength(1)
  })

  it('batch cancel selected sends jobs/cancel {job_ids} across pages with truncated modal list', async () => {
    const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(true)
    const jobs = Array.from({ length: 25 }, (_, index) => makeJob(index + 1, {
      status: index < 22 ? 'queued' : 'completed',
    }))
    const { api, view } = await mountJobsPage(jobs)

    await clickCheckbox(pageCheckbox()) // 第 1 页 20 条
    await clickPage(view, 2)
    await clickCheckbox(rowCheckbox(0)) // job-21
    await clickCheckbox(rowCheckbox(1)) // job-22
    expect(selectionText()).toBe('已选 22 个任务')

    await clickButton(byTestId('batch-cancel'))
    expect(modal()).toBeTruthy()
    expect(modalText()).toContain('取消所选任务')
    expect(modalText()).toContain('确定取消所选的 22 个任务吗？')
    expect(modalText()).toContain('涉及 22 个任务')
    // 长列表截断：最多展示 8 个任务名，其余折叠为计数
    expect(modal().querySelectorAll('.vt-confirm-item')).toHaveLength(8)
    const firstItem = modal().querySelector('.vt-confirm-item')
    expect(firstItem.textContent).toContain('示例 01.mkv')
    expect(modalPart('.vt-confirm-more').textContent).toContain('以及另外 14 个任务')
    expect(modalText()).toContain('取消会停止运行中的 ffmpeg 进程')
    expect(confirmSpy).not.toHaveBeenCalled()
    expect(api.post).not.toHaveBeenCalled()

    await clickButton(modalButton('confirm'))
    const calls = api.post.mock.calls.filter(([url]) => url === 'plugin/VideoTranscoder/jobs/cancel')
    expect(calls).toHaveLength(1)
    expect(calls[0][1]).toEqual({
      job_ids: Array.from({ length: 22 }, (_, index) => `job-${index + 1}`),
    })
    // 成功：提示 body.message、关闭弹窗、清空选择并刷新任务
    expect(view.text()).toContain('已取消 22 个任务')
    expect(modal()).toBeNull()
    expect(selectionText()).toBe('勾选任务后可批量操作')
    expect(byTestId('batch-cancel').disabled).toBe(true)
    expect(pageCheckbox().checked).toBe(false)
    expect(jobsGetCount(api)).toBeGreaterThanOrEqual(2)
    expect(confirmSpy).not.toHaveBeenCalled()
  })

  it('batch remove selected sends jobs/remove {job_ids} and warns that running jobs are skipped', async () => {
    const jobs = [
      makeJob(1, { status: 'completed' }),
      makeJob(2, { status: 'failed' }),
      makeJob(3, { status: 'running' }),
      makeJob(4, { status: 'queued' }),
    ]
    const { api, view } = await mountJobsPage(jobs, {
      onPost: async (url, body) => {
        if (url === 'plugin/VideoTranscoder/jobs/remove') {
          return {
            success: true,
            removed: 2,
            skipped: 1,
            not_found: 0,
            message: `已移除 2 条任务记录，跳过 1 个运行中的任务`,
          }
        }
        throw new Error(`unexpected POST ${url}`)
      },
    })

    // 勾选已完成 / 失败 / 运行中（运行中会被后端跳过并在弹窗中提示）
    await clickCheckbox(rowCheckbox(0))
    await clickCheckbox(rowCheckbox(1))
    await clickCheckbox(rowCheckbox(2))
    expect(selectionText()).toBe('已选 3 个任务')
    expect(byTestId('batch-remove').disabled).toBe(false)

    await clickButton(byTestId('batch-remove'))
    expect(modalText()).toContain('删除所选任务记录')
    expect(modalText()).toContain('确定删除所选的 3 个任务记录吗？')
    expect(modalText()).toContain('不会删除已生成的视频文件或源文件')
    expect(modalText()).toContain('1 个正在运行')
    expect(modalText()).toContain('将自动跳过')
    const itemTexts = Array.from(modal().querySelectorAll('.vt-confirm-item'))
      .map(node => node.textContent.trim())
    expect(itemTexts).toEqual(['示例 01.mkv', '示例 02.mkv', '示例 03.mkv'])

    await clickButton(modalButton('confirm'))
    const calls = api.post.mock.calls.filter(([url]) => url === 'plugin/VideoTranscoder/jobs/remove')
    expect(calls).toHaveLength(1)
    expect(calls[0][1]).toEqual({ job_ids: ['job-1', 'job-2', 'job-3'] })
    expect(view.text()).toContain('已移除 2 条任务记录，跳过 1 个运行中的任务')
    expect(modal()).toBeNull()
    expect(selectionText()).toBe('勾选任务后可批量操作')
    expect(byTestId('batch-remove').disabled).toBe(true)
  })

  it('batch cancel selected warns about ineligible selected rows and keeps them in job_ids for the backend to skip', async () => {
    const jobs = [
      makeJob(1, { status: 'queued' }),
      makeJob(2, { status: 'completed' }),
      makeJob(3, { status: 'running' }),
    ]
    const { api, view } = await mountJobsPage(jobs, {
      onPost: async (url) => {
        if (url === 'plugin/VideoTranscoder/jobs/cancel') {
          return {
            success: true,
            cancelled: 1,
            stopping: 1,
            skipped: 1,
            not_found: 0,
            message: '已取消 1 个排队任务；正在停止 1 个运行中任务；跳过 1 个不可取消任务',
          }
        }
        throw new Error(`unexpected POST ${url}`)
      },
    })

    await clickCheckbox(rowCheckbox(0))
    await clickCheckbox(rowCheckbox(1))
    await clickCheckbox(rowCheckbox(2))
    expect(selectionText()).toBe('已选 3 个任务')
    expect(byTestId('batch-cancel').disabled).toBe(false)

    await clickButton(byTestId('batch-cancel'))
    expect(modalText()).toContain('所选任务中有 1 个已完成/失败/已取消的任务不可取消，将自动跳过。')
    await clickButton(modalButton('confirm'))

    expect(api.post).toHaveBeenCalledWith('plugin/VideoTranscoder/jobs/cancel', {
      job_ids: ['job-1', 'job-2', 'job-3'],
    })
    expect(view.text()).toContain('跳过 1 个不可取消任务')
    expect(modal()).toBeNull()
    expect(selectionText()).toBe('勾选任务后可批量操作')
  })

  it('cancel all sends jobs/cancel {all:true} and clears selection', async () => {
    const jobs = [
      makeJob(1, { status: 'queued' }),
      makeJob(2, { status: 'running' }),
      makeJob(3, { status: 'completed' }),
      makeJob(4, { status: 'failed' }),
    ]
    const { api, view } = await mountJobsPage(jobs, {
      onPost: async (url, body) => {
        if (url === 'plugin/VideoTranscoder/jobs/cancel') {
          expect(body).toEqual({ all: true })
          return {
            success: true,
            cancelled: 1,
            stopping: 1,
            skipped: 0,
            not_found: 0,
            message: '已取消 1 个任务，正在停止 1 个运行中任务',
          }
        }
        throw new Error(`unexpected POST ${url}`)
      },
    })

    await clickCheckbox(rowCheckbox(0))
    expect(selectionText()).toBe('已选 1 个任务')
    expect(byTestId('cancel-all').disabled).toBe(false)

    await clickButton(byTestId('cancel-all'))
    expect(modalText()).toContain('取消全部任务')
    expect(modalText()).toContain('共 2 个')
    expect(modalText()).toContain('已完成/失败/已取消的历史记录不受影响')
    const itemTexts = Array.from(modal().querySelectorAll('.vt-confirm-item'))
      .map(node => node.textContent.trim())
    expect(itemTexts).toEqual(['示例 01.mkv', '示例 02.mkv'])

    await clickButton(modalButton('confirm'))
    const calls = api.post.mock.calls.filter(([url]) => url === 'plugin/VideoTranscoder/jobs/cancel')
    expect(calls).toHaveLength(1)
    expect(view.text()).toContain('已取消 1 个任务，正在停止 1 个运行中任务')
    expect(modal()).toBeNull()
    expect(selectionText()).toBe('勾选任务后可批量操作')
    expect(byTestId('batch-cancel').disabled).toBe(true)
    expect(jobsGetCount(api)).toBeGreaterThanOrEqual(2)
  })

  it('remove all sends jobs/remove {all:true}, skips running jobs, and clears selection', async () => {
    const jobs = [
      makeJob(1, { status: 'queued' }),
      makeJob(2, { status: 'running' }),
      makeJob(3, { status: 'completed' }),
      makeJob(4, { status: 'failed' }),
    ]
    const { api, view } = await mountJobsPage(jobs, {
      onPost: async (url, body) => {
        if (url === 'plugin/VideoTranscoder/jobs/remove') {
          expect(body).toEqual({ all: true })
          return {
            success: true,
            removed: 3,
            skipped: 1,
            not_found: 0,
            message: '已移除 3 条非运行中任务记录，跳过 1 个运行中任务',
          }
        }
        throw new Error(`unexpected POST ${url}`)
      },
    })

    await clickCheckbox(rowCheckbox(2)) // 已完成的 job-3
    expect(selectionText()).toBe('已选 1 个任务')

    await clickButton(byTestId('remove-all'))
    expect(modalText()).toContain('删除全部任务记录')
    expect(modalText()).toContain('确定删除全部 3 条非运行中的任务记录吗？')
    expect(modalText()).toContain('运行中的 1 个任务不会被删除')
    expect(modalText()).toContain('不会删除已生成的视频文件或源文件')
    const itemTexts = Array.from(modal().querySelectorAll('.vt-confirm-item'))
      .map(node => node.textContent.trim())
    expect(itemTexts).toEqual(['示例 01.mkv', '示例 03.mkv', '示例 04.mkv'])

    await clickButton(modalButton('confirm'))
    const calls = api.post.mock.calls.filter(([url]) => url === 'plugin/VideoTranscoder/jobs/remove')
    expect(calls).toHaveLength(1)
    expect(view.text()).toContain('已移除 3 条非运行中任务记录，跳过 1 个运行中任务')
    expect(modal()).toBeNull()
    expect(selectionText()).toBe('勾选任务后可批量操作')
  })
})

// ---------------------------------------------------------------- 自定义确认弹窗
describe('VideoTranscoder Page.vue custom confirm modal', () => {
  it('single-row cancel opens the custom modal; cancel does nothing and confirm calls /job/cancel', async () => {
    const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(true)
    const jobs = [
      makeJob(1, { status: 'running' }),
      makeJob(2, { status: 'completed' }),
    ]
    const { api, view } = await mountJobsPage(jobs, {
      onPost: async url => {
        if (url === 'plugin/VideoTranscoder/job/cancel') return { success: true, message: '正在停止转码进程' }
        throw new Error(`unexpected POST ${url}`)
      },
    })

    await clickCheckbox(rowCheckbox(0))
    expect(selectionText()).toBe('已选 1 个任务')

    const rowCancel = document.body.querySelector('.vt-job-row[data-job-id="job-1"] .vt-row-cancel')
    await clickButton(rowCancel)
    // 弹窗出现，未调用 window.confirm，也未发请求
    expect(modal()).toBeTruthy()
    expect(modalText()).toContain('取消转码任务')
    expect(modalText()).toContain('确定停止「示例 01.mkv」的转码进程吗？')
    expect(modalText()).toContain('不会自动删除')
    expect(modalPart('.vt-confirm-item').textContent).toContain('示例 01.mkv')
    expect(confirmSpy).not.toHaveBeenCalled()
    expect(api.post).not.toHaveBeenCalled()

    // 取消：关闭弹窗，不发请求，保留选择
    await clickButton(modalButton('cancel'))
    expect(modal()).toBeNull()
    expect(api.post).not.toHaveBeenCalled()
    expect(selectionText()).toBe('已选 1 个任务')

    // 再次打开并确认：调用单条取消接口，成功后关闭弹窗、移出选择并刷新
    await clickButton(rowCancel)
    expect(modal()).toBeTruthy()
    await clickButton(modalButton('confirm'))
    expect(api.post).toHaveBeenCalledTimes(1)
    expect(api.post).toHaveBeenCalledWith('plugin/VideoTranscoder/job/cancel', { job_id: 'job-1' })
    expect(modal()).toBeNull()
    expect(view.text()).toContain('正在停止转码进程')
    expect(selectionText()).toBe('勾选任务后可批量操作')
    expect(rowCheckboxByJobId('job-1').checked).toBe(false)
    expect(jobsGetCount(api)).toBeGreaterThanOrEqual(2)
    expect(confirmSpy).not.toHaveBeenCalled()
  })

  it('single-row remove opens the custom modal and calls /job/remove only after confirm', async () => {
    const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(true)
    const jobs = [
      makeJob(1, { status: 'completed' }),
      makeJob(2, { status: 'running' }),
    ]
    const { api, view } = await mountJobsPage(jobs, {
      onPost: async url => {
        if (url === 'plugin/VideoTranscoder/job/remove') return { success: true, message: '已移除任务记录' }
        throw new Error(`unexpected POST ${url}`)
      },
    })

    await clickCheckbox(rowCheckbox(0))
    const rowRemove = document.body.querySelector('.vt-job-row[data-job-id="job-1"] .vt-row-remove')
    expect(rowRemove).toBeTruthy()

    await clickButton(rowRemove)
    expect(modal()).toBeTruthy()
    expect(modalText()).toContain('移除任务记录')
    expect(modalText()).toContain('确定移除该任务记录吗？')
    expect(modalText()).toContain('不会删除已生成的视频文件或源文件')
    expect(confirmSpy).not.toHaveBeenCalled()
    expect(api.post).not.toHaveBeenCalled()

    await clickButton(modalButton('cancel'))
    expect(modal()).toBeNull()
    expect(api.post).not.toHaveBeenCalled()

    await clickButton(rowRemove)
    await clickButton(modalButton('confirm'))
    expect(api.post).toHaveBeenCalledTimes(1)
    expect(api.post).toHaveBeenCalledWith('plugin/VideoTranscoder/job/remove', { job_id: 'job-1' })
    expect(modal()).toBeNull()
    expect(view.text()).toContain('已移除任务记录')
    expect(selectionText()).toBe('勾选任务后可批量操作')
    expect(confirmSpy).not.toHaveBeenCalled()
  })

  it('clear history uses the custom modal and calls /jobs/clear after confirm', async () => {
    const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(true)
    const jobs = [
      makeJob(1, { status: 'completed' }),
      makeJob(2, { status: 'failed' }),
      makeJob(3, { status: 'cancelled' }),
      makeJob(4, { status: 'running' }),
      makeJob(5, { status: 'queued' }),
    ]
    const { api, view } = await mountJobsPage(jobs, {
      onPost: async (url, body) => {
        if (url === 'plugin/VideoTranscoder/jobs/clear') {
          expect(body).toEqual({})
          return { success: true, removed: 3, message: '已清理 3 条历史记录' }
        }
        throw new Error(`unexpected POST ${url}`)
      },
    })

    await clickButton(byTestId('clear-history'))
    expect(modal()).toBeTruthy()
    expect(modalText()).toContain('清理历史任务')
    expect(modalText()).toContain('确定清理所有已完成/失败/取消的任务记录吗？（共 3 条）')
    expect(modalText()).toContain('不会删除已生成的视频文件或源文件')
    expect(modalText()).toContain('等待中/运行中的任务不受影响')
    const itemTexts = Array.from(modal().querySelectorAll('.vt-confirm-item'))
      .map(node => node.textContent.trim())
    expect(itemTexts).toEqual(['示例 01.mkv', '示例 02.mkv', '示例 03.mkv'])
    expect(confirmSpy).not.toHaveBeenCalled()

    await clickButton(modalButton('cancel'))
    expect(modal()).toBeNull()
    expect(api.post).not.toHaveBeenCalled()

    await clickButton(byTestId('clear-history'))
    await clickButton(modalButton('confirm'))
    expect(api.post).toHaveBeenCalledTimes(1)
    expect(api.post).toHaveBeenCalledWith('plugin/VideoTranscoder/jobs/clear', {})
    expect(modal()).toBeNull()
    expect(view.text()).toContain('已清理 3 条历史记录')
    expect(confirmSpy).not.toHaveBeenCalled()
  })

  it('shows loading state while confirming, keeps the modal open with error message on failure, and closes after retry succeeds', async () => {
    let resolveFirst
    const firstResponse = new Promise(resolve => {
      resolveFirst = resolve
    })
    let callCount = 0
    const jobs = [
      makeJob(1, { status: 'queued' }),
      makeJob(2, { status: 'queued' }),
    ]
    const { api, view } = await mountJobsPage(jobs, {
      onPost: async (url, body) => {
        if (url !== 'plugin/VideoTranscoder/jobs/cancel') throw new Error(`unexpected POST ${url}`)
        callCount += 1
        if (callCount === 1) return firstResponse
        return {
          success: true,
          cancelled: 2,
          stopping: 0,
          skipped: 0,
          not_found: 0,
          message: '重试后已取消 2 个任务',
        }
      },
    })

    await clickCheckbox(pageCheckbox())
    expect(selectionText()).toBe('已选 2 个任务')
    await clickButton(byTestId('batch-cancel'))
    await clickButton(modalButton('confirm'))

    // 请求进行中：确认按钮 loading，弹窗保持打开
    const confirmBtn = modalButton('confirm')
    expect(modal()).toBeTruthy()
    expect(confirmBtn.disabled).toBe(true)
    expect(confirmBtn.classList.contains('v-btn--loading')).toBe(true)
    expect(confirmBtn.getAttribute('aria-busy')).toBe('true')
    expect(modalButton('cancel').disabled).toBe(true)

    // 接口返回 success:false：错误显示在弹窗内部，弹窗保持打开，选择保留
    resolveFirst({ success: false, message: '任务不存在或已被清理' })
    await flushUi()
    expect(modal()).toBeTruthy()
    const errorAlert = modalPart('[data-testid="confirm-error"]')
    expect(errorAlert).toBeTruthy()
    expect(errorAlert.textContent).toContain('任务不存在或已被清理')
    expect(modalButton('confirm').disabled).toBe(false)
    expect(modalButton('confirm').classList.contains('v-btn--loading')).toBe(false)
    expect(selectionText()).toBe('已选 2 个任务')
    expect(view.text()).not.toContain('重试后已取消 2 个任务')

    // 再次确认成功：弹窗关闭，提示 body.message，选择清空并刷新
    await clickButton(modalButton('confirm'))
    expect(api.post).toHaveBeenCalledTimes(2)
    expect(api.post.mock.calls[0]).toEqual([
      'plugin/VideoTranscoder/jobs/cancel',
      { job_ids: ['job-1', 'job-2'] },
    ])
    expect(modal()).toBeNull()
    expect(view.text()).toContain('重试后已取消 2 个任务')
    expect(selectionText()).toBe('勾选任务后可批量操作')
    expect(jobsGetCount(api)).toBeGreaterThanOrEqual(2)
  })

  it('keeps thrown API errors inside the modal instead of the action alert', async () => {
    const jobs = [makeJob(1, { status: 'completed' })]
    const { api, view } = await mountJobsPage(jobs, {
      onPost: async url => {
        if (url === 'plugin/VideoTranscoder/job/remove') throw new Error('网络异常：请求超时')
        throw new Error(`unexpected POST ${url}`)
      },
    })

    const rowRemove = document.body.querySelector('.vt-job-row[data-job-id="job-1"] .vt-row-remove')
    await clickButton(rowRemove)
    await clickButton(modalButton('confirm'))
    expect(modal()).toBeTruthy()
    expect(modalPart('[data-testid="confirm-error"]').textContent).toContain('网络异常：请求超时')
    // 页面级 errors.action 不重复展示弹窗内错误
    expect(view.text()).not.toContain('网络异常：请求超时')

    await clickButton(modalButton('cancel'))
    expect(modal()).toBeNull()
    expect(api.post).toHaveBeenCalledTimes(1)
  })

  it('retry stays direct without opening the confirm modal', async () => {
    const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(true)
    const jobs = [
      makeJob(1, { status: 'failed' }),
      makeJob(2, { status: 'cancelled' }),
    ]
    const { api, view } = await mountJobsPage(jobs)

    const rowRetry = document.body.querySelector('.vt-job-row[data-job-id="job-1"] .vt-row-retry')
    await clickButton(rowRetry)
    expect(modal()).toBeNull()
    expect(api.post).toHaveBeenCalledWith('plugin/VideoTranscoder/job/retry', { job_id: 'job-1' })
    expect(view.text()).toContain('已重新加入队列')
    expect(confirmSpy).not.toHaveBeenCalled()
  })
})

// ---------------------------------------------------------------- 状态相关禁用
describe('VideoTranscoder Page.vue queue action disabled states', () => {
  it('disables all batch actions on an empty queue', async () => {
    const { view } = await mountJobsPage([])
    expect(view.text()).toContain('暂无转码任务')
    expect(byTestId('batch-cancel').disabled).toBe(true)
    expect(byTestId('batch-remove').disabled).toBe(true)
    expect(byTestId('cancel-all').disabled).toBe(true)
    expect(byTestId('remove-all').disabled).toBe(true)
    expect(byTestId('clear-selection').disabled).toBe(true)
    expect(byTestId('batch-cancel').textContent).toContain('取消所选（0）')
    expect(byTestId('batch-remove').textContent).toContain('删除所选（0）')
  })

  it('enables selected cancel/remove only when the selection has eligible statuses', async () => {
    const jobs = [
      makeJob(1, { status: 'running' }),
      makeJob(2, { status: 'completed' }),
      makeJob(3, { status: 'queued' }),
    ]
    const { view } = await mountJobsPage(jobs)

    expect(byTestId('cancel-all').disabled).toBe(false) // queued + running > 0
    expect(byTestId('remove-all').disabled).toBe(false) // 2 non-running jobs
    expect(byTestId('batch-cancel').disabled).toBe(true)
    expect(byTestId('batch-remove').disabled).toBe(true)

    // 仅选已完成：可删除、不可取消
    await clickCheckbox(rowCheckbox(1))
    expect(selectionText()).toBe('已选 1 个任务')
    expect(byTestId('batch-cancel').disabled).toBe(true)
    expect(byTestId('batch-remove').disabled).toBe(false)

    // 仅选运行中：可取消、不可删除
    await clickCheckbox(rowCheckbox(1))
    await clickCheckbox(rowCheckbox(0))
    expect(byTestId('batch-cancel').disabled).toBe(false)
    expect(byTestId('batch-remove').disabled).toBe(true)

    // 仅选等待中：既可取消也可删除
    await clickCheckbox(rowCheckbox(0))
    await clickCheckbox(rowCheckbox(2))
    expect(byTestId('batch-cancel').disabled).toBe(false)
    expect(byTestId('batch-remove').disabled).toBe(false)

    // 清除选择恢复禁用
    await clickButton(byTestId('clear-selection'))
    expect(selectionText()).toBe('勾选任务后可批量操作')
    expect(byTestId('batch-cancel').disabled).toBe(true)
    expect(byTestId('batch-remove').disabled).toBe(true)
    expect(byTestId('clear-selection').disabled).toBe(true)
  })

  it('disables remove-all when the queue only has running jobs and cancel-all when nothing is cancellable', async () => {
    await mountJobsPage([
      makeJob(1, { status: 'running' }),
      makeJob(2, { status: 'running' }),
    ])
    expect(byTestId('cancel-all').disabled).toBe(false)
    expect(byTestId('remove-all').disabled).toBe(true)
    await clickCheckbox(rowCheckbox(0))
    expect(byTestId('batch-cancel').disabled).toBe(false)
    expect(byTestId('batch-remove').disabled).toBe(true)

    wrapper.unmount()
    wrapper = null
    document.body.innerHTML = ''

    await mountJobsPage([
      makeJob(1, { status: 'completed' }),
      makeJob(2, { status: 'failed' }),
    ])
    expect(byTestId('cancel-all').disabled).toBe(true)
    expect(byTestId('remove-all').disabled).toBe(false)
    await clickCheckbox(rowCheckbox(0))
    expect(byTestId('batch-cancel').disabled).toBe(true)
    expect(byTestId('batch-remove').disabled).toBe(false)
  })
})
