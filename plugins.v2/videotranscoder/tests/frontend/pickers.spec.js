import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createVuetify } from 'vuetify'
import * as components from 'vuetify/components'
import * as directives from 'vuetify/directives'
import FilePickerDialog from '../../src/components/FilePickerDialog.vue'
import ScanDialog from '../../src/components/ScanDialog.vue'
import { formatTime } from '../../src/provider.js'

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

async function settle() {
  await flushPromises()
  await flushPromises()
}

function findButton(label) {
  return Array.from(document.body.querySelectorAll('button'))
    .find(node => (node.textContent || '').includes(label))
}

function sortButton(container, key) {
  const button = container.querySelector(`.vt-sort-btn[data-sort-key="${key}"]`)
  expect(button).toBeTruthy()
  return button
}

function sortHeader(container, key) {
  return sortButton(container, key).closest('th')
}

async function clickSort(container, key) {
  sortButton(container, key).click()
  await flushPromises()
}

// ---------------------------------------------------------------------------
// FilePickerDialog：按名称/大小/修改时间排序
// ---------------------------------------------------------------------------

function pickerEntries() {
  // 故意打乱后端返回顺序，验证默认按名称升序 + 目录在前
  return [
    { type: 'file', name: 'beta.mkv', path: '/medias/beta.mkv', size: 300, modify_time: 1700000300 },
    { type: 'dir', name: 'TV', path: '/medias/TV', size: 0, modify_time: 1700000100 },
    { type: 'file', name: 'alpha.mkv', path: '/medias/alpha.mkv', size: 100, modify_time: 1700000200 },
    { type: 'dir', name: 'Movies', path: '/medias/Movies', size: 0, modify_time: 1700000400 },
    { type: 'file', name: 'notes.txt', path: '/medias/notes.txt', size: 50, modify_time: 1700000500 },
    { type: 'file', name: 'gamma.mkv', path: '/medias/gamma.mkv', size: 200, modify_time: 1700000600 },
  ]
}

function createPickerApi(entriesByPath = { '/medias': pickerEntries() }) {
  return {
    get: vi.fn(async url => {
      if (url === 'system/setting/public/Storages') return { data: [] }
      throw new Error(`unexpected GET ${url}`)
    }),
    post: vi.fn(async (url, body) => {
      if (url !== 'storage/list') throw new Error(`unexpected POST ${url}`)
      return { data: entriesByPath[body.path] || [] }
    }),
  }
}

async function openPicker(api, initialPath = '/medias') {
  const view = mountComponent(FilePickerDialog, { api, modelValue: false, initialPath })
  await view.setProps({ modelValue: true })
  await settle()
  return view
}

function pickerCard() {
  const card = document.body.querySelector('.vt-file-picker')
  expect(card).toBeTruthy()
  return card
}

function pickerRows() {
  return Array.from(document.body.querySelectorAll('.vt-picker-table tbody tr'))
}

function pickerNames() {
  return pickerRows().map(row => row.getAttribute('data-entry-name'))
}

function pickerRow(name) {
  const row = pickerRows().find(item => item.getAttribute('data-entry-name') === name)
  expect(row, `row ${name}`).toBeTruthy()
  return row
}

function pickerTypes() {
  return pickerRows().map(row => row.getAttribute('data-entry-type'))
}

describe('VideoTranscoder FilePickerDialog.vue sorting', () => {
  it('defaults to name ascending with directories first and sorts by modify_time', async () => {
    const api = createPickerApi()
    await openPicker(api)
    const card = pickerCard()

    // 默认：名称升序，目录始终排在文件前，非视频文件按“仅显示视频”过滤
    expect(pickerNames()).toEqual(['Movies', 'TV', 'alpha.mkv', 'beta.mkv', 'gamma.mkv'])
    expect(pickerTypes()).toEqual(['dir', 'dir', 'file', 'file', 'file'])
    expect(sortHeader(card, 'name').getAttribute('aria-sort')).toBe('ascending')
    expect(sortHeader(card, 'modify_time').getAttribute('aria-sort')).toBe('none')
    expect(sortButton(card, 'name').getAttribute('type')).toBe('button')
    expect(sortButton(card, 'modify_time').getAttribute('data-sort-icon'))
      .toBe('mdi-unfold-more-horizontal')

    // 首次点击修改时间：最新优先（降序），目录仍排在文件前、组内各自排序
    await clickSort(card, 'modify_time')
    expect(pickerNames()).toEqual(['Movies', 'TV', 'gamma.mkv', 'beta.mkv', 'alpha.mkv'])
    expect(pickerTypes()).toEqual(['dir', 'dir', 'file', 'file', 'file'])
    expect(sortHeader(card, 'modify_time').getAttribute('aria-sort')).toBe('descending')
    expect(sortHeader(card, 'name').getAttribute('aria-sort')).toBe('none')
    expect(sortButton(card, 'modify_time').getAttribute('data-sort-icon')).toBe('mdi-arrow-down')
    expect(sortButton(card, 'modify_time').querySelector('.vt-sort-icon').className)
      .toContain('mdi-arrow-down')

    // 再次点击：升序（最旧优先）
    await clickSort(card, 'modify_time')
    expect(pickerNames()).toEqual(['TV', 'Movies', 'alpha.mkv', 'beta.mkv', 'gamma.mkv'])
    expect(pickerTypes()).toEqual(['dir', 'dir', 'file', 'file', 'file'])
    expect(sortHeader(card, 'modify_time').getAttribute('aria-sort')).toBe('ascending')
    expect(sortButton(card, 'modify_time').getAttribute('data-sort-icon')).toBe('mdi-arrow-up')
    expect(sortButton(card, 'modify_time').querySelector('.vt-sort-icon').className)
      .toContain('mdi-arrow-up')
  })

  it('sorts by size and name, keeping directories first and filtering working', async () => {
    const api = createPickerApi()
    await openPicker(api)
    const card = pickerCard()

    // 大小：新列首次点击升序；目录大小相同按后端顺序稳定排列且始终在前
    await clickSort(card, 'size')
    expect(pickerNames()).toEqual(['TV', 'Movies', 'alpha.mkv', 'gamma.mkv', 'beta.mkv'])
    expect(sortHeader(card, 'size').getAttribute('aria-sort')).toBe('ascending')

    // 再次点击大小：降序；目录仍在前
    await clickSort(card, 'size')
    expect(pickerNames()).toEqual(['TV', 'Movies', 'beta.mkv', 'gamma.mkv', 'alpha.mkv'])
    expect(sortHeader(card, 'size').getAttribute('aria-sort')).toBe('descending')
    expect(pickerTypes()).toEqual(['dir', 'dir', 'file', 'file', 'file'])

    // 名称：新列首次点击升序，再点降序
    await clickSort(card, 'name')
    expect(pickerNames()).toEqual(['Movies', 'TV', 'alpha.mkv', 'beta.mkv', 'gamma.mkv'])
    expect(sortHeader(card, 'name').getAttribute('aria-sort')).toBe('ascending')
    await clickSort(card, 'name')
    expect(pickerNames()).toEqual(['TV', 'Movies', 'gamma.mkv', 'beta.mkv', 'alpha.mkv'])
    expect(sortHeader(card, 'name').getAttribute('aria-sort')).toBe('descending')

    // 过滤与排序叠加：关键词 'e' 仅保留 Movies 目录与 beta.mkv，仍保持当前排序与目录优先
    const filterInput = card.querySelector('.vt-keyword input')
    expect(filterInput).toBeTruthy()
    filterInput.value = 'e'
    filterInput.dispatchEvent(new Event('input'))
    await flushPromises()
    expect(pickerNames()).toEqual(['Movies', 'beta.mkv'])

    filterInput.value = ''
    filterInput.dispatchEvent(new Event('input'))
    await flushPromises()
    expect(pickerNames()).toEqual(['TV', 'Movies', 'gamma.mkv', 'beta.mkv', 'alpha.mkv'])
  })

  it('keeps selection across sorting and emits selected paths', async () => {
    const api = createPickerApi()
    const view = await openPicker(api)
    const card = pickerCard()

    // 勾选一个目录（TV）和一个视频文件（beta.mkv）
    const tvCheckbox = pickerRow('TV').querySelector('input[type="checkbox"]')
    expect(tvCheckbox).toBeTruthy()
    tvCheckbox.click()
    pickerRow('beta.mkv').querySelector('.vt-entry-name').click()
    await flushPromises()
    expect(document.body.textContent).toContain('已选 2 项')
    expect(pickerRow('TV').querySelector('input[type="checkbox"]').checked).toBe(true)
    expect(pickerRow('beta.mkv').querySelector('input[type="checkbox"]').checked).toBe(true)

    // 降序排序后选择与勾选状态保持不变
    await clickSort(card, 'modify_time')
    expect(pickerNames()).toEqual(['Movies', 'TV', 'gamma.mkv', 'beta.mkv', 'alpha.mkv'])
    expect(document.body.textContent).toContain('已选 2 项')
    expect(pickerRow('TV').querySelector('input[type="checkbox"]').checked).toBe(true)
    expect(pickerRow('beta.mkv').querySelector('input[type="checkbox"]').checked).toBe(true)

    // 升序切换后仍保持选择
    await clickSort(card, 'modify_time')
    expect(pickerNames()).toEqual(['TV', 'Movies', 'alpha.mkv', 'beta.mkv', 'gamma.mkv'])
    expect(document.body.textContent).toContain('已选 2 项')
    expect(pickerRow('beta.mkv').querySelector('input[type="checkbox"]').checked).toBe(true)

    // 提交所选：路径与排序无关
    const confirmButton = findButton('添加所选')
    expect(confirmButton).toBeTruthy()
    confirmButton.click()
    await flushPromises()
    expect(view.emitted('confirm')[0][0]).toEqual(['/medias/TV', '/medias/beta.mkv'])
  })

  it('keeps the active sort when entering another directory', async () => {
    const entriesByPath = {
      '/medias': pickerEntries(),
      '/medias/TV': [
        { type: 'file', name: 'ep2.mkv', path: '/medias/TV/ep2.mkv', size: 20, modify_time: 1700000010 },
        { type: 'dir', name: 'Season 2', path: '/medias/TV/Season 2', size: 0, modify_time: 1700000005 },
        { type: 'file', name: 'ep1.mkv', path: '/medias/TV/ep1.mkv', size: 10, modify_time: 1700000099 },
        { type: 'dir', name: 'Season 1', path: '/medias/TV/Season 1', size: 0, modify_time: 1700000050 },
      ],
    }
    const api = createPickerApi(entriesByPath)
    await openPicker(api)
    const card = pickerCard()

    await clickSort(card, 'modify_time')
    expect(sortHeader(card, 'modify_time').getAttribute('aria-sort')).toBe('descending')

    // 进入 TV 目录：排序状态保留（目录组/文件组分别按修改时间降序）
    pickerRow('TV').querySelector('.vt-entry-name').click()
    await settle()
    expect(pickerNames()).toEqual(['Season 1', 'Season 2', 'ep1.mkv', 'ep2.mkv'])
    expect(pickerTypes()).toEqual(['dir', 'dir', 'file', 'file'])
    expect(sortHeader(card, 'modify_time').getAttribute('aria-sort')).toBe('descending')
    expect(sortButton(card, 'modify_time').getAttribute('data-sort-icon')).toBe('mdi-arrow-down')
  })
})

// ---------------------------------------------------------------------------
// ScanDialog：修改时间列 + 分组内排序
// ---------------------------------------------------------------------------

describe('VideoTranscoder ScanDialog.vue sorting', () => {
  const GROUP_MOVIES = {
    group_key: '/medias/Movies',
    group_label: 'Movies',
    group_path: '/medias/Movies',
    group_media_type: 'movie',
  }
  const GROUP_TV = {
    group_key: '/medias/TV',
    group_label: 'TV',
    group_path: '/medias/TV',
    group_media_type: 'tv',
  }

  const SCAN_ROOTS = {
    success: true,
    roots: [
      {
        path: '/medias/Movies',
        name: 'Movies',
        media_type: 'movie',
        media_category: 'Movies',
        key: '/medias/Movies::Movies',
        priority: 1,
        storage: 'local',
        source: 'library',
        allowed: true,
        exists: true,
        shared: false,
        aliases: [],
      },
      {
        path: '/medias/TV',
        name: 'TV',
        media_type: 'tv',
        media_category: 'TV',
        key: '/medias/TV::TV',
        priority: 2,
        storage: 'local',
        source: 'library',
        allowed: true,
        exists: true,
        shared: false,
        aliases: [],
      },
    ],
    configured: [],
    allowed_roots: ['/medias/Movies', '/medias/TV'],
    warnings: [],
    limits: { max_files: 100, max_results: 100, workers: 2 },
  }

  function scanRow(group, name, { size = 0, modifyTime, ...rest } = {}) {
    const row = {
      ...group,
      path: `${group.group_path}/${name}`,
      name,
      directory: group.group_path,
      width: 1920,
      height: 1080,
      resolution: '1920x1080',
      resolution_class: '1080p',
      resolution_label: '1080p',
      fps: 25,
      fps_text: '25',
      bit_rate: 5_000_000,
      bit_rate_text: '5.0 Mbps',
      size,
      duration: 60,
      duration_text: '1:00',
      codec: 'h264',
      codec_label: 'H.264 / AVC',
      bit_depth: 8,
      hdr: false,
      container: 'mkv',
      ...rest,
    }
    if (modifyTime !== undefined) row.modify_time = modifyTime
    return row
  }

  function withoutGroup(row) {
    const copy = { ...row }
    delete copy.group_key
    delete copy.group_label
    delete copy.group_path
    delete copy.group_media_type
    return copy
  }

  const MOVIE_ROWS = [
    scanRow(GROUP_MOVIES, 'movie-old.mkv', { size: 1000, modifyTime: 1700000100 }),
    scanRow(GROUP_MOVIES, 'movie-new.mkv', { size: 3000, modifyTime: 1700000300 }),
    scanRow(GROUP_MOVIES, 'movie-mid.mkv', { size: 2000, modifyTime: 1700000200 }),
  ]
  const TV_ROWS = [
    scanRow(GROUP_TV, 'ep-old.mkv', { size: 4000, modifyTime: 1700000400 }),
    scanRow(GROUP_TV, 'ep-new.mkv', { size: 6000, modifyTime: 1700000600 }),
    scanRow(GROUP_TV, 'ep-mid.mkv', { size: 5000, modifyTime: 1700000500 }),
  ]
  // 后端顺序：Movies 组在前，TV 组在后；两组内部均未按时间/大小排序
  const GROUPED_ROWS = [...MOVIE_ROWS, ...TV_ROWS]

  function completedScan(rows = GROUPED_ROWS) {
    return {
      id: 'scan-sort-1',
      status: 'completed',
      status_text: '已完成',
      phase: 'done',
      message: '扫描完成',
      roots: SCAN_ROOTS.roots.map(root => ({
        path: root.path,
        name: root.name,
        media_type: root.media_type,
        media_category: root.media_category,
        key: root.key,
      })),
      filters: {
        min_resolution: 'any',
        max_resolution: 'any',
        min_fps: null,
        max_fps: null,
        min_bitrate: null,
        max_bitrate: null,
        codecs: [],
        hdr_only: false,
        keyword: '',
      },
      filters_text: '不限',
      total: 6,
      scanned: 6,
      matched: rows.length,
      failed: 0,
      progress: 100,
      truncated: false,
      results_truncated: false,
      cancel_requested: false,
      started_at: 1763510000,
      finished_at: 1763510010,
      elapsed: 10,
      current_path: '',
      warnings: [],
      errors: [],
      rows,
    }
  }

  function createScanApi(scan) {
    return {
      get: vi.fn(async url => {
        if (url === 'plugin/VideoTranscoder/scan/roots') return SCAN_ROOTS
        throw new Error(`unexpected GET ${url}`)
      }),
      post: vi.fn(async url => {
        if (url === 'plugin/VideoTranscoder/scan/status') return { success: true, scan }
        throw new Error(`unexpected POST ${url}`)
      }),
    }
  }

  async function openScanDialog(scan) {
    const api = createScanApi(scan)
    const view = mountComponent(ScanDialog, { api, modelValue: false })
    await view.setProps({ modelValue: true })
    await settle()
    return { view, api }
  }

  function scanCard() {
    const card = document.body.querySelector('.vt-scan-dialog')
    expect(card).toBeTruthy()
    return card
  }

  function scanGroups() {
    return Array.from(document.body.querySelectorAll('.vt-result-group'))
  }

  function groupByKey(key) {
    const group = document.body.querySelector(`.vt-result-group[data-group-key="${key}"]`)
    expect(group, `group ${key}`).toBeTruthy()
    return group
  }

  function groupNames(key) {
    return Array.from(groupByKey(key).querySelectorAll('.vt-scan-table tbody tr'))
      .map(row => row.getAttribute('data-row-name'))
  }

  function allScanRowNames() {
    return Array.from(document.body.querySelectorAll('.vt-scan-table tbody tr'))
      .map(row => row.getAttribute('data-row-name'))
  }

  function groupKeys() {
    return scanGroups().map(group => group.getAttribute('data-group-key'))
  }

  it('renders the modify_time column and sorts within groups while preserving group order', async () => {
    await openScanDialog(completedScan())
    const card = scanCard()

    // 默认：保持后端顺序，不排序
    expect(allScanRowNames()).toEqual([
      'movie-old.mkv', 'movie-new.mkv', 'movie-mid.mkv',
      'ep-old.mkv', 'ep-new.mkv', 'ep-mid.mkv',
    ])
    expect(groupKeys()).toEqual(['/medias/Movies', '/medias/TV'])
    expect(sortHeader(card, 'modify_time').getAttribute('aria-sort')).toBe('none')
    expect(sortHeader(card, 'modify_time').textContent).toContain('修改时间')

    // 修改时间列按 formatTime 渲染
    const dateCells = Array.from(document.body.querySelectorAll('.vt-cell-modify-time'))
    expect(dateCells).toHaveLength(GROUPED_ROWS.length)
    expect(dateCells.map(cell => cell.textContent.trim())).toEqual(
      GROUPED_ROWS.map(row => formatTime(row.modify_time)),
    )

    // 首次点击修改时间：组内降序（最新优先），分组顺序不变
    await clickSort(card, 'modify_time')
    expect(sortHeader(card, 'modify_time').getAttribute('aria-sort')).toBe('descending')
    expect(groupNames('/medias/Movies')).toEqual(['movie-new.mkv', 'movie-mid.mkv', 'movie-old.mkv'])
    expect(groupNames('/medias/TV')).toEqual(['ep-new.mkv', 'ep-mid.mkv', 'ep-old.mkv'])
    expect(groupKeys()).toEqual(['/medias/Movies', '/medias/TV'])

    // 再次点击：组内升序，分组顺序仍不变
    await clickSort(card, 'modify_time')
    expect(sortHeader(card, 'modify_time').getAttribute('aria-sort')).toBe('ascending')
    expect(groupNames('/medias/Movies')).toEqual(['movie-old.mkv', 'movie-mid.mkv', 'movie-new.mkv'])
    expect(groupNames('/medias/TV')).toEqual(['ep-old.mkv', 'ep-mid.mkv', 'ep-new.mkv'])
    expect(groupKeys()).toEqual(['/medias/Movies', '/medias/TV'])
  })

  it('sorts by file name and size within groups only', async () => {
    await openScanDialog(completedScan())
    const card = scanCard()

    // 文件名：新列首次点击升序，再点降序
    await clickSort(card, 'name')
    expect(sortHeader(card, 'name').getAttribute('aria-sort')).toBe('ascending')
    expect(groupNames('/medias/Movies')).toEqual(['movie-mid.mkv', 'movie-new.mkv', 'movie-old.mkv'])
    expect(groupNames('/medias/TV')).toEqual(['ep-mid.mkv', 'ep-new.mkv', 'ep-old.mkv'])
    expect(groupKeys()).toEqual(['/medias/Movies', '/medias/TV'])

    await clickSort(card, 'name')
    expect(sortHeader(card, 'name').getAttribute('aria-sort')).toBe('descending')
    expect(groupNames('/medias/Movies')).toEqual(['movie-old.mkv', 'movie-new.mkv', 'movie-mid.mkv'])
    expect(groupNames('/medias/TV')).toEqual(['ep-old.mkv', 'ep-new.mkv', 'ep-mid.mkv'])

    // 大小：新列首次点击升序，再点降序；TV 组时间更新也不会跑到前面
    await clickSort(card, 'size')
    expect(sortHeader(card, 'size').getAttribute('aria-sort')).toBe('ascending')
    expect(groupNames('/medias/Movies')).toEqual(['movie-old.mkv', 'movie-mid.mkv', 'movie-new.mkv'])
    expect(groupNames('/medias/TV')).toEqual(['ep-old.mkv', 'ep-mid.mkv', 'ep-new.mkv'])
    expect(groupKeys()).toEqual(['/medias/Movies', '/medias/TV'])

    await clickSort(card, 'size')
    expect(sortHeader(card, 'size').getAttribute('aria-sort')).toBe('descending')
    expect(groupNames('/medias/Movies')).toEqual(['movie-new.mkv', 'movie-mid.mkv', 'movie-old.mkv'])
    expect(groupNames('/medias/TV')).toEqual(['ep-new.mkv', 'ep-mid.mkv', 'ep-old.mkv'])
  })

  it('keeps row selection, group selection and counts correct after sorting', async () => {
    const { view } = await openScanDialog(completedScan())
    const card = scanCard()

    // 排序前勾选 Movies 组全部行
    groupByKey('/medias/Movies').querySelector('.vt-group-head input[type="checkbox"]').click()
    await flushPromises()
    expect(document.body.textContent).toContain('已选 3 / 共 6')
    expect(groupByKey('/medias/Movies').querySelector('.vt-group-head').textContent).toContain('已选 3 / 3')
    expect(groupByKey('/medias/TV').querySelector('.vt-group-head').textContent).toContain('已选 0 / 3')

    // 按修改时间降序：组内顺序变化，但选择与组头计数不变
    await clickSort(card, 'modify_time')
    expect(groupNames('/medias/Movies')).toEqual(['movie-new.mkv', 'movie-mid.mkv', 'movie-old.mkv'])
    expect(document.body.textContent).toContain('已选 3 / 共 6')
    expect(groupByKey('/medias/Movies').querySelector('.vt-group-head').textContent).toContain('已选 3 / 3')
    expect(groupByKey('/medias/TV').querySelector('.vt-group-head').textContent).toContain('已选 0 / 3')
    for (const row of Array.from(groupByKey('/medias/Movies').querySelectorAll('tbody tr'))) {
      expect(row.querySelector('input[type="checkbox"]').checked).toBe(true)
    }
    for (const row of Array.from(groupByKey('/medias/TV').querySelectorAll('tbody tr'))) {
      expect(row.querySelector('input[type="checkbox"]').checked).toBe(false)
    }

    // 排序后勾选 TV 组：跨组合计 6
    groupByKey('/medias/TV').querySelector('.vt-group-head input[type="checkbox"]').click()
    await flushPromises()
    expect(document.body.textContent).toContain('已选 6 / 共 6')
    expect(groupByKey('/medias/TV').querySelector('.vt-group-head').textContent).toContain('已选 3 / 3')

    // 排序后取消 Movies 组：只清空该组，TV 组保持选中
    groupByKey('/medias/Movies').querySelector('.vt-group-head input[type="checkbox"]').click()
    await flushPromises()
    expect(document.body.textContent).toContain('已选 3 / 共 6')
    expect(groupByKey('/medias/Movies').querySelector('.vt-group-head').textContent).toContain('已选 0 / 3')
    expect(groupByKey('/medias/TV').querySelector('.vt-group-head').textContent).toContain('已选 3 / 3')

    // 提交所选：路径集合不受排序影响
    findButton('添加所选（3）到转码列表').click()
    await flushPromises()
    expect(view.emitted('add')[0][0].slice().sort())
      .toEqual(TV_ROWS.map(row => row.path).sort())
  })

  it('renders "-" for legacy rows without modify_time and sorts them stably', async () => {
    const legacyRows = [
      withoutGroup(scanRow(GROUP_MOVIES, 'legacy-b.mkv', { size: 200 })),
      withoutGroup(scanRow(GROUP_MOVIES, 'legacy-a.mkv', { size: 300 })),
      withoutGroup(scanRow(GROUP_MOVIES, 'legacy-c.mkv', { size: 100 })),
    ]
    await openScanDialog(completedScan(legacyRows))
    const card = scanCard()

    // 旧快照：没有分组头，退回单表；缺失 modify_time 显示 "-"
    expect(scanGroups()).toHaveLength(1)
    expect(document.body.querySelectorAll('.vt-group-head')).toHaveLength(0)
    expect(Array.from(document.body.querySelectorAll('.vt-cell-modify-time'))
      .map(cell => cell.textContent.trim())).toEqual(['-', '-', '-'])

    // 修改时间全部缺失：降序/升序都保持后端原始顺序（稳定）
    await clickSort(card, 'modify_time')
    expect(sortHeader(card, 'modify_time').getAttribute('aria-sort')).toBe('descending')
    expect(allScanRowNames()).toEqual(['legacy-b.mkv', 'legacy-a.mkv', 'legacy-c.mkv'])
    await clickSort(card, 'modify_time')
    expect(sortHeader(card, 'modify_time').getAttribute('aria-sort')).toBe('ascending')
    expect(allScanRowNames()).toEqual(['legacy-b.mkv', 'legacy-a.mkv', 'legacy-c.mkv'])

    // 旧快照上其余列仍可排序
    await clickSort(card, 'size')
    expect(allScanRowNames()).toEqual(['legacy-c.mkv', 'legacy-b.mkv', 'legacy-a.mkv'])
    await clickSort(card, 'name')
    expect(allScanRowNames()).toEqual(['legacy-a.mkv', 'legacy-b.mkv', 'legacy-c.mkv'])

    // 旧快照的全选与计数仍正常
    findButton('全选（3）').click()
    await flushPromises()
    expect(document.body.textContent).toContain('已选 3 / 共 3')
    expect(findButton('添加所选（3）到转码列表').disabled).toBe(false)
  })
})
