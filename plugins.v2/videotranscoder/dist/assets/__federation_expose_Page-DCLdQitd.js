import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc, i as isVideoFile, p as parentPath, f as formatSize, a as formatTime, u as unwrapResponse, e as errorMessage, j as joinPath, b as asNumber, c as baseName, s as statusColor, d as asArray, g as asObject, h as formatDuration, k as splitPathLines, l as formatPercent, m as formatEta } from './_plugin-vue_export-helper-E60v6iA-.js';

const {resolveComponent:_resolveComponent$3,createVNode:_createVNode$3,toDisplayString:_toDisplayString$3,createTextVNode:_createTextVNode$3,withCtx:_withCtx$3,openBlock:_openBlock$3,createElementBlock:_createElementBlock$3,createCommentVNode:_createCommentVNode$3,createElementVNode:_createElementVNode$3,renderList:_renderList$3,Fragment:_Fragment$3,createBlock:_createBlock$3} = await importShared('vue');


const _hoisted_1$3 = {
  key: 0,
  class: "vt-confirm-message text-body-2"
};
const _hoisted_2$3 = {
  key: 1,
  class: "vt-confirm-items"
};
const _hoisted_3$3 = { class: "vt-confirm-count text-caption text-medium-emphasis" };
const _hoisted_4$3 = { class: "vt-confirm-list" };
const _hoisted_5$3 = {
  key: 0,
  class: "vt-confirm-more text-caption text-medium-emphasis"
};

const {computed: computed$3} = await importShared('vue');


/**
 * 通用危险操作确认弹窗。
 *
 * 只负责展示与交互，请求、加载与错误状态由父组件控制：
 *  - 点击取消 / 遮罩 / ESC：emit('update:modelValue', false) 与 emit('cancel')
 *  - 点击确认：emit('confirm')；父组件请求失败时保持弹窗打开并传入 error
 */

const _sfc_main$3 = {
  __name: 'ConfirmDialog',
  props: {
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
},
  emits: ['update:modelValue', 'confirm', 'cancel'],
  setup(__props, { emit: __emit }) {

const props = __props;

const emit = __emit;

const normalizedItems = computed$3(() => (props.items || [])
  .map(item => String(item ?? '').trim())
  .filter(Boolean));
const visibleLimit = computed$3(() => Math.max(1, Number(props.maxItems) || 8));
const visibleItems = computed$3(() => normalizedItems.value.slice(0, visibleLimit.value));
const hiddenCount = computed$3(() => Math.max(0, normalizedItems.value.length - visibleItems.value.length));
const warningList = computed$3(() => (props.warnings || [])
  .map(item => String(item ?? '').trim())
  .filter(Boolean));

function requestCancel() {
  if (props.loading) return
  emit('update:modelValue', false);
  emit('cancel');
}

function requestConfirm() {
  if (props.loading) return
  emit('confirm');
}

// VDialog 被 ESC / 遮罩关闭时同步通知父组件
function onDialogModelValue(value) {
  if (value) return
  requestCancel();
}

return (_ctx, _cache) => {
  const _component_VIcon = _resolveComponent$3("VIcon");
  const _component_VCardTitle = _resolveComponent$3("VCardTitle");
  const _component_VCardItem = _resolveComponent$3("VCardItem");
  const _component_VDivider = _resolveComponent$3("VDivider");
  const _component_VAlert = _resolveComponent$3("VAlert");
  const _component_VCardText = _resolveComponent$3("VCardText");
  const _component_VSpacer = _resolveComponent$3("VSpacer");
  const _component_VBtn = _resolveComponent$3("VBtn");
  const _component_VCardActions = _resolveComponent$3("VCardActions");
  const _component_VCard = _resolveComponent$3("VCard");
  const _component_VDialog = _resolveComponent$3("VDialog");

  return (_openBlock$3(), _createBlock$3(_component_VDialog, {
    "model-value": __props.modelValue,
    "max-width": "560",
    scrollable: "",
    persistent: __props.loading,
    "onUpdate:modelValue": onDialogModelValue
  }, {
    default: _withCtx$3(() => [
      (__props.modelValue)
        ? (_openBlock$3(), _createBlock$3(_component_VCard, {
            key: 0,
            class: "vt-confirm-dialog",
            "data-testid": "confirm-dialog"
          }, {
            default: _withCtx$3(() => [
              _createVNode$3(_component_VCardItem, null, {
                prepend: _withCtx$3(() => [
                  _createVNode$3(_component_VIcon, {
                    icon: __props.icon,
                    color: __props.confirmColor
                  }, null, 8, ["icon", "color"])
                ]),
                default: _withCtx$3(() => [
                  _createVNode$3(_component_VCardTitle, { class: "text-subtitle-1 vt-confirm-title" }, {
                    default: _withCtx$3(() => [
                      _createTextVNode$3(_toDisplayString$3(__props.title), 1)
                    ]),
                    _: 1
                  })
                ]),
                _: 1
              }),
              _createVNode$3(_component_VDivider),
              _createVNode$3(_component_VCardText, null, {
                default: _withCtx$3(() => [
                  (__props.message)
                    ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_1$3, _toDisplayString$3(__props.message), 1))
                    : _createCommentVNode$3("", true),
                  (normalizedItems.value.length)
                    ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_2$3, [
                        _createElementVNode$3("div", _hoisted_3$3, " 涉及 " + _toDisplayString$3(normalizedItems.value.length) + " 个任务： ", 1),
                        _createElementVNode$3("ul", _hoisted_4$3, [
                          (_openBlock$3(true), _createElementBlock$3(_Fragment$3, null, _renderList$3(visibleItems.value, (item, index) => {
                            return (_openBlock$3(), _createElementBlock$3("li", {
                              key: `${index}-${item}`,
                              class: "vt-confirm-item text-body-2"
                            }, _toDisplayString$3(item), 1))
                          }), 128))
                        ]),
                        (hiddenCount.value)
                          ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_5$3, " … 以及另外 " + _toDisplayString$3(hiddenCount.value) + " 个任务 ", 1))
                          : _createCommentVNode$3("", true)
                      ]))
                    : _createCommentVNode$3("", true),
                  (_openBlock$3(true), _createElementBlock$3(_Fragment$3, null, _renderList$3(warningList.value, (warning, index) => {
                    return (_openBlock$3(), _createBlock$3(_component_VAlert, {
                      key: `warning-${index}`,
                      type: "warning",
                      variant: "tonal",
                      density: "compact",
                      class: "mt-2 vt-confirm-warning",
                      text: warning
                    }, null, 8, ["text"]))
                  }), 128)),
                  (__props.error)
                    ? (_openBlock$3(), _createBlock$3(_component_VAlert, {
                        key: 2,
                        type: "error",
                        variant: "tonal",
                        density: "compact",
                        class: "mt-3 vt-confirm-error",
                        "data-testid": "confirm-error",
                        text: __props.error
                      }, null, 8, ["text"]))
                    : _createCommentVNode$3("", true)
                ]),
                _: 1
              }),
              _createVNode$3(_component_VDivider),
              _createVNode$3(_component_VCardActions, { class: "vt-confirm-actions" }, {
                default: _withCtx$3(() => [
                  _createVNode$3(_component_VSpacer),
                  _createVNode$3(_component_VBtn, {
                    variant: "text",
                    class: "vt-confirm-cancel",
                    "data-testid": "confirm-cancel",
                    disabled: __props.loading,
                    onClick: requestCancel
                  }, {
                    default: _withCtx$3(() => [
                      _createTextVNode$3(_toDisplayString$3(__props.cancelText), 1)
                    ]),
                    _: 1
                  }, 8, ["disabled"]),
                  _createVNode$3(_component_VBtn, {
                    color: __props.confirmColor,
                    variant: "flat",
                    class: "vt-confirm-confirm",
                    "data-testid": "confirm-confirm",
                    loading: __props.loading,
                    disabled: __props.loading,
                    onClick: requestConfirm
                  }, {
                    default: _withCtx$3(() => [
                      _createTextVNode$3(_toDisplayString$3(__props.confirmText), 1)
                    ]),
                    _: 1
                  }, 8, ["color", "loading", "disabled"])
                ]),
                _: 1
              })
            ]),
            _: 1
          }))
        : _createCommentVNode$3("", true)
    ]),
    _: 1
  }, 8, ["model-value", "persistent"]))
}
}

};
const ConfirmDialog = /*#__PURE__*/_export_sfc(_sfc_main$3, [['__scopeId',"data-v-2df7ea59"]]);

const {createTextVNode:_createTextVNode$2,resolveComponent:_resolveComponent$2,withCtx:_withCtx$2,createVNode:_createVNode$2,unref:_unref$2,createElementVNode:_createElementVNode$2,renderList:_renderList$2,Fragment:_Fragment$2,openBlock:_openBlock$2,createElementBlock:_createElementBlock$2,toDisplayString:_toDisplayString$2,createBlock:_createBlock$2,createCommentVNode:_createCommentVNode$2,withKeys:_withKeys,withModifiers:_withModifiers} = await importShared('vue');


const _hoisted_1$2 = { class: "vt-picker-nav" };
const _hoisted_2$2 = { class: "vt-picker-crumbs" };
const _hoisted_3$2 = { class: "vt-picker-filters" };
const _hoisted_4$2 = {
  key: 1,
  class: "vt-picker-empty text-medium-emphasis"
};
const _hoisted_5$2 = ["aria-sort"];
const _hoisted_6$2 = ["data-sort-icon", "title", "aria-label"];
const _hoisted_7$2 = ["aria-sort"];
const _hoisted_8$2 = ["data-sort-icon", "title", "aria-label"];
const _hoisted_9$2 = ["aria-sort"];
const _hoisted_10$2 = ["data-sort-icon", "title", "aria-label"];
const _hoisted_11$2 = ["data-entry-name", "data-entry-type"];
const _hoisted_12$2 = ["onClick"];
const _hoisted_13$2 = { class: "text-body-2" };
const _hoisted_14$2 = { class: "text-body-2" };
const _hoisted_15$2 = { class: "text-body-2" };
const _hoisted_16$2 = { class: "text-body-2" };

const {computed: computed$2,onMounted: onMounted$2,ref: ref$2,watch: watch$2} = await importShared('vue');

/**
 * 文件管理器风格的选择弹窗：
 * 通过 /storage/list 浏览服务端目录，可勾选视频文件或整个文件夹后回填到任务路径。
 * 选择文件夹时由后端递归展开其中的视频文件；也可以直接添加当前文件夹。
 */

const _sfc_main$2 = {
  __name: 'FilePickerDialog',
  props: {
  modelValue: { type: Boolean, default: false },
  api: { type: Object, default: () => ({}) },
  initialPath: { type: String, default: '' },
  storage: { type: String, default: 'local' },
},
  emits: ['update:modelValue', 'confirm'],
  setup(__props, { emit: __emit }) {

const props = __props;

const emit = __emit;

const storages = ref$2([{ title: '本地存储', value: 'local', icon: 'mdi-harddisk' }]);
const activeStorage = ref$2(props.storage || 'local');
const cwd = ref$2('/');
const cwdInput = ref$2('/');
const entries = ref$2([]);
const loading = ref$2(false);
const error = ref$2('');
const selected = ref$2([]);
const keyword = ref$2('');
const videoOnly = ref$2(true);
const isSmall = ref$2(false);
const sortKey = ref$2('name');
const sortDir = ref$2('asc');

const SORT_KEYS = ['name', 'size', 'modify_time'];

function compareEntries(left, right, key) {
  if (key === 'name') {
    return String(left?.name || '').localeCompare(
      String(right?.name || ''),
      undefined,
      { numeric: true, sensitivity: 'base' },
    )
  }
  const field = key === 'size' ? 'size' : 'modify_time';
  const a = asNumber(left?.[field], 0);
  const b = asNumber(right?.[field], 0);
  if (a === b) return 0
  return a < b ? -1 : 1
}

// 稳定排序：比较结果相同的条目保持后端原始顺序
function sortEntries(list) {
  const factor = sortDir.value === 'desc' ? -1 : 1;
  const key = sortKey.value;
  return list
    .map((item, index) => ({ item, index }))
    .sort((left, right) => {
      const result = compareEntries(left.item, right.item, key);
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
  const direction = key === 'modify_time' ? '降序' : '升序';
  return `按${label}${direction}排序`
}

// 切换排序列：修改时间首次点击按最新优先（降序），其余列首次点击升序；
// 再次点击当前列在升序/降序之间切换。
function toggleSort(key) {
  if (!SORT_KEYS.includes(key)) return
  if (sortKey.value === key) {
    sortDir.value = sortDir.value === 'asc' ? 'desc' : 'asc';
    return
  }
  sortKey.value = key;
  sortDir.value = key === 'modify_time' ? 'desc' : 'asc';
}

const visibleEntries = computed$2(() => {
  const text = keyword.value.trim().toLowerCase();
  const filtered = entries.value.filter(item => {
    if (!item || !item.name) return false
    const isDir = item.type === 'dir';
    if (!isDir && videoOnly.value && !isVideoFile(item.name)) return false
    if (text && !item.name.toLowerCase().includes(text)) return false
    return true
  });
  // 目录始终排在文件之前，两个分组各自按当前列排序
  const directories = filtered.filter(item => item.type === 'dir');
  const files = filtered.filter(item => item.type !== 'dir');
  return [...sortEntries(directories), ...sortEntries(files)]
});

const crumbs = computed$2(() => {
  const segments = String(cwd.value || '/').split('/').filter(Boolean);
  const list = [{ title: '根目录', path: '/' }];
  let current = '';
  for (const segment of segments) {
    current += `/${segment}`;
    list.push({ title: segment, path: current });
  }
  return list
});

const selectedCount = computed$2(() => selected.value.length);

function close() {
  emit('update:modelValue', false);
}

function itemPath(item) {
  return item?.path || joinPath(cwd.value, item?.name || '')
}

async function listDirectory(path) {
  const target = path || '/';
  const body = {
    storage: activeStorage.value,
    path: target,
    type: 'dir',
    name: baseName(target) || '/',
    basename: baseName(target) || '/',
    children: [],
  };
  const response = await props.api.post('storage/list', body, { params: { sort: 'name' } });
  const data = unwrapResponse(response);
  return Array.isArray(data) ? data : []
}

// 依次尝试目标路径、其父目录和根目录，保证弹窗总能打开一个可用目录
async function openAt(path) {
  loading.value = true;
  error.value = '';
  const target = String(path || '').trim();
  const candidates = target ? [target, parentPath(target), '/'] : ['/'];
  for (const candidate of candidates) {
    try {
      const list = await listDirectory(candidate);
      entries.value = list;
      cwd.value = candidate;
      cwdInput.value = candidate;
      loading.value = false;
      return
    } catch (err) {
      error.value = errorMessage(err, '目录读取失败');
    }
  }
  entries.value = [];
  loading.value = false;
  if (!error.value) error.value = '目录读取失败';
}

async function loadStorages() {
  try {
    const response = await props.api.get('system/setting/public/Storages');
    const data = unwrapResponse(response);
    const list = Array.isArray(data) ? data : (Array.isArray(data?.value) ? data.value : []);
    const normalized = list
      .map(item => ({
        title: item?.title || item?.name || item?.value || String(item?.type || ''),
        value: item?.value || item?.name || item?.type || '',
        icon: item?.icon || 'mdi-harddisk',
      }))
      .filter(item => item.value);
    if (normalized.length) storages.value = normalized;
  } catch (err) {
    // 读取存储列表失败时保持本地存储兜底，不影响浏览
  }
}

function enterEntry(item) {
  if (item?.type !== 'dir') return
  openAt(itemPath(item));
}

function toggleEntry(item) {
  const path = itemPath(item);
  if (!path) return
  const index = selected.value.indexOf(path);
  if (index >= 0) selected.value.splice(index, 1);
  else selected.value.push(path);
}

function isSelected(item) {
  return selected.value.includes(itemPath(item))
}

function selectVisible() {
  for (const item of visibleEntries.value) {
    const path = itemPath(item);
    if (path && !selected.value.includes(path)) selected.value.push(path);
  }
}

function clearSelection() {
  selected.value = [];
}

function confirmSelection() {
  if (!selected.value.length) return
  emit('confirm', selected.value.slice());
  close();
}

function addCurrentFolder() {
  const path = String(cwd.value || '').trim();
  if (!path) return
  emit('confirm', [path]);
  close();
}

function onStorageChanged(value) {
  activeStorage.value = value;
  selected.value = [];
  openAt('/');
}

function updateSmallScreen() {
  isSmall.value = window.innerWidth < 720;
}

watch$2(() => props.modelValue, opened => {
  if (!opened) return
  selected.value = [];
  keyword.value = '';
  sortKey.value = 'name';
  sortDir.value = 'asc';
  updateSmallScreen();
  activeStorage.value = props.storage || 'local';
  loadStorages();
  openAt(props.initialPath);
});

onMounted$2(updateSmallScreen);

return (_ctx, _cache) => {
  const _component_VToolbarTitle = _resolveComponent$2("VToolbarTitle");
  const _component_VSpacer = _resolveComponent$2("VSpacer");
  const _component_VBtn = _resolveComponent$2("VBtn");
  const _component_VToolbar = _resolveComponent$2("VToolbar");
  const _component_VSelect = _resolveComponent$2("VSelect");
  const _component_VIcon = _resolveComponent$2("VIcon");
  const _component_VTextField = _resolveComponent$2("VTextField");
  const _component_VSwitch = _resolveComponent$2("VSwitch");
  const _component_VAlert = _resolveComponent$2("VAlert");
  const _component_VCardText = _resolveComponent$2("VCardText");
  const _component_VDivider = _resolveComponent$2("VDivider");
  const _component_VProgressLinear = _resolveComponent$2("VProgressLinear");
  const _component_VCheckbox = _resolveComponent$2("VCheckbox");
  const _component_VChip = _resolveComponent$2("VChip");
  const _component_VTable = _resolveComponent$2("VTable");
  const _component_VCardActions = _resolveComponent$2("VCardActions");
  const _component_VCard = _resolveComponent$2("VCard");
  const _component_VDialog = _resolveComponent$2("VDialog");

  return (_openBlock$2(), _createBlock$2(_component_VDialog, {
    "model-value": __props.modelValue,
    fullscreen: isSmall.value,
    "max-width": "72rem",
    scrollable: "",
    "onUpdate:modelValue": _cache[10] || (_cache[10] = value => emit('update:modelValue', value))
  }, {
    default: _withCtx$2(() => [
      _createVNode$2(_component_VCard, { class: "vt-file-picker" }, {
        default: _withCtx$2(() => [
          _createVNode$2(_component_VToolbar, {
            color: "primary",
            density: "comfortable"
          }, {
            default: _withCtx$2(() => [
              _createVNode$2(_component_VToolbarTitle, null, {
                default: _withCtx$2(() => [...(_cache[11] || (_cache[11] = [
                  _createTextVNode$2("选择视频文件或文件夹", -1)
                ]))]),
                _: 1
              }),
              _createVNode$2(_component_VSpacer),
              _createVNode$2(_component_VBtn, {
                icon: "mdi-close",
                variant: "text",
                onClick: close
              })
            ]),
            _: 1
          }),
          _createVNode$2(_component_VCardText, { class: "vt-picker-toolbar" }, {
            default: _withCtx$2(() => [
              _createElementVNode$2("div", _hoisted_1$2, [
                _createVNode$2(_component_VSelect, {
                  "model-value": activeStorage.value,
                  items: storages.value,
                  "item-title": "title",
                  "item-value": "value",
                  density: "compact",
                  "hide-details": "",
                  class: "vt-storage-select",
                  label: "存储",
                  "onUpdate:modelValue": onStorageChanged
                }, null, 8, ["model-value", "items"]),
                _createVNode$2(_component_VBtn, {
                  icon: "mdi-arrow-up",
                  variant: "text",
                  title: "上级目录",
                  onClick: _cache[0] || (_cache[0] = $event => (openAt(_unref$2(parentPath)(cwd.value))))
                }),
                _createVNode$2(_component_VBtn, {
                  icon: "mdi-refresh",
                  variant: "text",
                  title: "刷新",
                  onClick: _cache[1] || (_cache[1] = $event => (openAt(cwd.value)))
                })
              ]),
              _createElementVNode$2("div", _hoisted_2$2, [
                (_openBlock$2(true), _createElementBlock$2(_Fragment$2, null, _renderList$2(crumbs.value, (crumb, index) => {
                  return (_openBlock$2(), _createElementBlock$2(_Fragment$2, {
                    key: crumb.path
                  }, [
                    _createVNode$2(_component_VBtn, {
                      variant: "text",
                      size: "small",
                      class: "text-none",
                      disabled: index === crumbs.value.length - 1,
                      onClick: $event => (openAt(crumb.path))
                    }, {
                      default: _withCtx$2(() => [
                        _createTextVNode$2(_toDisplayString$2(crumb.title), 1)
                      ]),
                      _: 2
                    }, 1032, ["disabled", "onClick"]),
                    (index < crumbs.value.length - 1)
                      ? (_openBlock$2(), _createBlock$2(_component_VIcon, {
                          key: 0,
                          size: "14",
                          icon: "mdi-chevron-right"
                        }))
                      : _createCommentVNode$2("", true)
                  ], 64))
                }), 128))
              ]),
              _createVNode$2(_component_VTextField, {
                modelValue: cwdInput.value,
                "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((cwdInput).value = $event)),
                density: "compact",
                "hide-details": "",
                label: "当前目录（可直接输入绝对路径）",
                "prepend-inner-icon": "mdi-folder-outline",
                onKeyup: _cache[4] || (_cache[4] = _withKeys($event => (openAt(cwdInput.value)), ["enter"]))
              }, {
                append: _withCtx$2(() => [
                  _createVNode$2(_component_VBtn, {
                    icon: "mdi-arrow-right",
                    variant: "text",
                    size: "small",
                    onClick: _cache[2] || (_cache[2] = $event => (openAt(cwdInput.value)))
                  })
                ]),
                _: 1
              }, 8, ["modelValue"]),
              _createElementVNode$2("div", _hoisted_3$2, [
                _createVNode$2(_component_VTextField, {
                  modelValue: keyword.value,
                  "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((keyword).value = $event)),
                  density: "compact",
                  "hide-details": "",
                  clearable: "",
                  label: "按名称过滤",
                  "prepend-inner-icon": "mdi-magnify",
                  class: "vt-keyword"
                }, null, 8, ["modelValue"]),
                _createVNode$2(_component_VSwitch, {
                  modelValue: videoOnly.value,
                  "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((videoOnly).value = $event)),
                  label: "仅显示视频文件",
                  density: "compact",
                  "hide-details": "",
                  color: "primary"
                }, null, 8, ["modelValue"]),
                _cache[12] || (_cache[12] = _createElementVNode$2("span", { class: "text-caption text-medium-emphasis" }, "文件夹会递归扫描其中的视频", -1))
              ]),
              (error.value)
                ? (_openBlock$2(), _createBlock$2(_component_VAlert, {
                    key: 0,
                    type: "warning",
                    variant: "tonal",
                    density: "compact",
                    class: "mt-2",
                    text: error.value
                  }, null, 8, ["text"]))
                : _createCommentVNode$2("", true)
            ]),
            _: 1
          }),
          _createVNode$2(_component_VDivider),
          _createVNode$2(_component_VCardText, { class: "vt-picker-list pa-0" }, {
            default: _withCtx$2(() => [
              (loading.value)
                ? (_openBlock$2(), _createBlock$2(_component_VProgressLinear, {
                    key: 0,
                    indeterminate: "",
                    color: "primary"
                  }))
                : _createCommentVNode$2("", true),
              (!loading.value && !visibleEntries.value.length)
                ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_4$2, " 当前目录没有可选项 "))
                : (_openBlock$2(), _createBlock$2(_component_VTable, {
                    key: 2,
                    density: "compact",
                    hover: "",
                    class: "vt-picker-table"
                  }, {
                    default: _withCtx$2(() => [
                      _createElementVNode$2("thead", null, [
                        _createElementVNode$2("tr", null, [
                          _cache[16] || (_cache[16] = _createElementVNode$2("th", {
                            class: "text-start",
                            style: {"width":"56px"},
                            scope: "col"
                          }, "选择", -1)),
                          _createElementVNode$2("th", {
                            class: "text-start",
                            scope: "col",
                            "aria-sort": ariaSort('name')
                          }, [
                            _createElementVNode$2("button", {
                              type: "button",
                              class: "vt-sort-btn",
                              "data-sort-key": "name",
                              "data-sort-icon": sortIcon('name'),
                              title: sortTitle('name', '名称'),
                              "aria-label": sortTitle('name', '名称'),
                              onClick: _cache[7] || (_cache[7] = $event => (toggleSort('name')))
                            }, [
                              _cache[13] || (_cache[13] = _createElementVNode$2("span", null, "名称", -1)),
                              _createVNode$2(_component_VIcon, {
                                size: "16",
                                class: "vt-sort-icon",
                                icon: sortIcon('name')
                              }, null, 8, ["icon"])
                            ], 8, _hoisted_6$2)
                          ], 8, _hoisted_5$2),
                          _createElementVNode$2("th", {
                            class: "text-start",
                            style: {"width":"110px"},
                            scope: "col",
                            "aria-sort": ariaSort('size')
                          }, [
                            _createElementVNode$2("button", {
                              type: "button",
                              class: "vt-sort-btn",
                              "data-sort-key": "size",
                              "data-sort-icon": sortIcon('size'),
                              title: sortTitle('size', '大小'),
                              "aria-label": sortTitle('size', '大小'),
                              onClick: _cache[8] || (_cache[8] = $event => (toggleSort('size')))
                            }, [
                              _cache[14] || (_cache[14] = _createElementVNode$2("span", null, "大小", -1)),
                              _createVNode$2(_component_VIcon, {
                                size: "16",
                                class: "vt-sort-icon",
                                icon: sortIcon('size')
                              }, null, 8, ["icon"])
                            ], 8, _hoisted_8$2)
                          ], 8, _hoisted_7$2),
                          _createElementVNode$2("th", {
                            class: "text-start",
                            style: {"width":"180px"},
                            scope: "col",
                            "aria-sort": ariaSort('modify_time')
                          }, [
                            _createElementVNode$2("button", {
                              type: "button",
                              class: "vt-sort-btn",
                              "data-sort-key": "modify_time",
                              "data-sort-icon": sortIcon('modify_time'),
                              title: sortTitle('modify_time', '修改时间'),
                              "aria-label": sortTitle('modify_time', '修改时间'),
                              onClick: _cache[9] || (_cache[9] = $event => (toggleSort('modify_time')))
                            }, [
                              _cache[15] || (_cache[15] = _createElementVNode$2("span", null, "修改时间", -1)),
                              _createVNode$2(_component_VIcon, {
                                size: "16",
                                class: "vt-sort-icon",
                                icon: sortIcon('modify_time')
                              }, null, 8, ["icon"])
                            ], 8, _hoisted_10$2)
                          ], 8, _hoisted_9$2)
                        ])
                      ]),
                      _createElementVNode$2("tbody", null, [
                        (_openBlock$2(true), _createElementBlock$2(_Fragment$2, null, _renderList$2(visibleEntries.value, (item) => {
                          return (_openBlock$2(), _createElementBlock$2("tr", {
                            key: itemPath(item),
                            class: "vt-picker-row",
                            "data-entry-name": item.name,
                            "data-entry-type": item.type || 'file'
                          }, [
                            _createElementVNode$2("td", null, [
                              _createVNode$2(_component_VCheckbox, {
                                "model-value": isSelected(item),
                                density: "compact",
                                "hide-details": "",
                                "onUpdate:modelValue": $event => (toggleEntry(item))
                              }, null, 8, ["model-value", "onUpdate:modelValue"])
                            ]),
                            _createElementVNode$2("td", null, [
                              _createElementVNode$2("div", {
                                class: "vt-entry-name",
                                onClick: $event => (item.type === 'dir' ? enterEntry(item) : toggleEntry(item))
                              }, [
                                _createVNode$2(_component_VIcon, {
                                  size: "18",
                                  icon: item.type === 'dir' ? 'mdi-folder' : 'mdi-file-video-outline',
                                  color: item.type === 'dir' ? 'warning' : 'primary'
                                }, null, 8, ["icon", "color"]),
                                _createElementVNode$2("span", _hoisted_13$2, _toDisplayString$2(item.name), 1),
                                (item.type === 'dir')
                                  ? (_openBlock$2(), _createBlock$2(_component_VChip, {
                                      key: 0,
                                      size: "x-small",
                                      variant: "tonal",
                                      color: "warning"
                                    }, {
                                      default: _withCtx$2(() => [...(_cache[17] || (_cache[17] = [
                                        _createTextVNode$2(" 递归 ", -1)
                                      ]))]),
                                      _: 1
                                    }))
                                  : _createCommentVNode$2("", true),
                                (item.type === 'dir')
                                  ? (_openBlock$2(), _createBlock$2(_component_VBtn, {
                                      key: 1,
                                      size: "x-small",
                                      variant: "text",
                                      icon: "mdi-arrow-right",
                                      onClick: _withModifiers($event => (enterEntry(item)), ["stop"])
                                    }, null, 8, ["onClick"]))
                                  : _createCommentVNode$2("", true)
                              ], 8, _hoisted_12$2)
                            ]),
                            _createElementVNode$2("td", _hoisted_14$2, _toDisplayString$2(item.type === 'dir' ? '-' : _unref$2(formatSize)(item.size)), 1),
                            _createElementVNode$2("td", _hoisted_15$2, _toDisplayString$2(_unref$2(formatTime)(item.modify_time)), 1)
                          ], 8, _hoisted_11$2))
                        }), 128))
                      ])
                    ]),
                    _: 1
                  }))
            ]),
            _: 1
          }),
          _createVNode$2(_component_VDivider),
          _createVNode$2(_component_VCardActions, { class: "vt-picker-actions" }, {
            default: _withCtx$2(() => [
              _createElementVNode$2("span", _hoisted_16$2, "已选 " + _toDisplayString$2(selectedCount.value) + " 项", 1),
              _createVNode$2(_component_VBtn, {
                variant: "text",
                size: "small",
                onClick: selectVisible
              }, {
                default: _withCtx$2(() => [...(_cache[18] || (_cache[18] = [
                  _createTextVNode$2("全选本页", -1)
                ]))]),
                _: 1
              }),
              _createVNode$2(_component_VBtn, {
                variant: "text",
                size: "small",
                disabled: !selectedCount.value,
                onClick: clearSelection
              }, {
                default: _withCtx$2(() => [...(_cache[19] || (_cache[19] = [
                  _createTextVNode$2("清空", -1)
                ]))]),
                _: 1
              }, 8, ["disabled"]),
              _createVNode$2(_component_VSpacer),
              _createVNode$2(_component_VBtn, {
                variant: "text",
                "prepend-icon": "mdi-folder-plus-outline",
                onClick: addCurrentFolder
              }, {
                default: _withCtx$2(() => [...(_cache[20] || (_cache[20] = [
                  _createTextVNode$2(" 添加当前文件夹 ", -1)
                ]))]),
                _: 1
              }),
              _createVNode$2(_component_VBtn, {
                variant: "text",
                onClick: close
              }, {
                default: _withCtx$2(() => [...(_cache[21] || (_cache[21] = [
                  _createTextVNode$2("取消", -1)
                ]))]),
                _: 1
              }),
              _createVNode$2(_component_VBtn, {
                color: "primary",
                "prepend-icon": "mdi-check",
                disabled: !selectedCount.value,
                onClick: confirmSelection
              }, {
                default: _withCtx$2(() => [...(_cache[22] || (_cache[22] = [
                  _createTextVNode$2(" 添加所选 ", -1)
                ]))]),
                _: 1
              }, 8, ["disabled"])
            ]),
            _: 1
          })
        ]),
        _: 1
      })
    ]),
    _: 1
  }, 8, ["model-value", "fullscreen"]))
}
}

};
const FilePickerDialog = /*#__PURE__*/_export_sfc(_sfc_main$2, [['__scopeId',"data-v-d55e8e9c"]]);

const {createTextVNode:_createTextVNode$1,resolveComponent:_resolveComponent$1,withCtx:_withCtx$1,createVNode:_createVNode$1,createElementVNode:_createElementVNode$1,toDisplayString:_toDisplayString$1,openBlock:_openBlock$1,createBlock:_createBlock$1,createCommentVNode:_createCommentVNode$1,renderList:_renderList$1,Fragment:_Fragment$1,createElementBlock:_createElementBlock$1,normalizeClass:_normalizeClass,unref:_unref$1} = await importShared('vue');


const _hoisted_1$1 = { class: "vt-scan-section" };
const _hoisted_2$1 = { class: "vt-section-head" };
const _hoisted_3$1 = {
  key: 2,
  class: "vt-scan-roots"
};
const _hoisted_4$1 = {
  key: 3,
  class: "text-caption text-medium-emphasis mt-2"
};
const _hoisted_5$1 = {
  key: 5,
  class: "text-caption text-medium-emphasis mt-2"
};
const _hoisted_6$1 = { class: "vt-scan-section" };
const _hoisted_7$1 = { class: "vt-section-head" };
const _hoisted_8$1 = { class: "vt-scan-section" };
const _hoisted_9$1 = { class: "vt-section-head" };
const _hoisted_10$1 = {
  key: 0,
  class: "text-caption text-warning mt-1"
};
const _hoisted_11$1 = {
  key: 3,
  class: "vt-scan-progress mt-3"
};
const _hoisted_12$1 = { class: "text-caption mt-2" };
const _hoisted_13$1 = {
  key: 0,
  class: "vt-path text-caption text-medium-emphasis mt-1"
};
const _hoisted_14$1 = { class: "vt-scan-section" };
const _hoisted_15$1 = { class: "vt-section-head" };
const _hoisted_16$1 = { class: "vt-scan-summary mt-1" };
const _hoisted_17$1 = { class: "text-body-2" };
const _hoisted_18$1 = {
  key: 3,
  class: "text-caption text-medium-emphasis"
};
const _hoisted_19$1 = {
  key: 0,
  class: "text-caption text-medium-emphasis mt-1"
};
const _hoisted_20$1 = { class: "vt-result-head mt-2" };
const _hoisted_21$1 = { class: "text-caption text-medium-emphasis" };
const _hoisted_22$1 = ["data-group-key"];
const _hoisted_23$1 = {
  key: 0,
  class: "vt-group-head"
};
const _hoisted_24$1 = { class: "vt-group-label" };
const _hoisted_25$1 = {
  key: 0,
  class: "vt-path text-caption text-medium-emphasis"
};
const _hoisted_26$1 = { class: "text-caption text-medium-emphasis" };
const _hoisted_27$1 = {
  class: "text-center",
  style: {"width":"48px"},
  scope: "col"
};
const _hoisted_28$1 = ["aria-sort"];
const _hoisted_29$1 = ["data-sort-icon", "title", "aria-label"];
const _hoisted_30$1 = ["aria-sort"];
const _hoisted_31$1 = ["data-sort-icon", "title", "aria-label"];
const _hoisted_32$1 = ["aria-sort"];
const _hoisted_33$1 = ["data-sort-icon", "title", "aria-label"];
const _hoisted_34$1 = ["data-row-path", "data-row-name"];
const _hoisted_35$1 = { class: "text-center" };
const _hoisted_36$1 = { class: "vt-path-cell" };
const _hoisted_37$1 = { class: "text-body-2" };
const _hoisted_38$1 = { class: "vt-path text-caption text-medium-emphasis" };
const _hoisted_39$1 = { class: "text-body-2" };
const _hoisted_40$1 = { class: "text-body-2" };
const _hoisted_41$1 = { class: "text-body-2" };
const _hoisted_42$1 = { class: "text-body-2" };
const _hoisted_43$1 = { class: "text-body-2" };
const _hoisted_44$1 = { class: "text-body-2 vt-cell-modify-time" };
const _hoisted_45$1 = {
  key: 1,
  class: "text-caption text-medium-emphasis mt-1"
};
const _hoisted_46$1 = { class: "vt-path text-body-2" };
const _hoisted_47$1 = { class: "text-caption text-error" };
const _hoisted_48$1 = {
  key: 0,
  class: "text-caption text-medium-emphasis mt-2"
};
const _hoisted_49$1 = { class: "text-caption text-medium-emphasis" };

const {computed: computed$1,onBeforeUnmount: onBeforeUnmount$1,onMounted: onMounted$1,reactive: reactive$1,ref: ref$1,watch: watch$1} = await importShared('vue');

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
const POLL_INTERVAL = 1200;

const _sfc_main$1 = {
  __name: 'ScanDialog',
  props: {
  modelValue: { type: Boolean, default: false },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'VideoTranscoder' },
},
  emits: ['update:modelValue', 'add'],
  setup(__props, { emit: __emit }) {

const props = __props;

const emit = __emit;

const RESOLUTION_RANKS = { any: 0, '480p': 1, '720p': 2, '1080p': 3, '1440p': 4, '2160p': 5 };

const basePath = computed$1(() => `plugin/${props.pluginId}`);

// ---------------------------------------------------------------- 目录
const scanRoots = ref$1([]);
const manualRoots = ref$1([]);
const selectedRoots = ref$1([]);
const allowedRoots = ref$1([]);
const limits = ref$1({});
const rootWarnings = ref$1([]);
const rootsLoading = ref$1(false);
const rootsError = ref$1('');
const rootsInitialized = ref$1(false);
// 用户是否手动改过扫描目录：异步恢复历史扫描/加载目录较慢时，避免把用户刚勾选的目录覆盖掉
const rootsTouched = ref$1(false);
const pickerOpen = ref$1(false);
const isSmall = ref$1(false);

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

const filters = reactive$1(defaultFilters());

const RESOLUTION_OPTIONS = [
  { title: '不限', value: 'any' },
  { title: '480p', value: '480p' },
  { title: '720p', value: '720p' },
  { title: '1080p', value: '1080p' },
  { title: '1440p（2K）', value: '1440p' },
  { title: '2160p（4K）', value: '2160p' },
];

const CODEC_OPTIONS = [
  { title: 'H.264 / AVC', value: 'h264' },
  { title: 'H.265 / HEVC', value: 'hevc' },
  { title: 'AV1', value: 'av1' },
  { title: 'VP9', value: 'vp9' },
  { title: '其他', value: 'other' },
];

const PRESETS = [
  { key: '4k', title: '4K 及以上', filters: { min_resolution: '2160p' } },
  { key: '4k-high-bitrate', title: '4K 高码率（≥10Mbps）', filters: { min_resolution: '2160p', min_bitrate: 10 } },
  { key: '1080p', title: '1080p 及以上', filters: { min_resolution: '1080p' } },
  { key: 'high-fps', title: '高帧率（≥50fps）', filters: { min_fps: 50 } },
  { key: 'reset', title: '重置', filters: {} },
];

// ---------------------------------------------------------------- 扫描状态与结果
const scan = ref$1(null);
const starting = ref$1(false);
const cancelling = ref$1(false);
const statusLoading = ref$1(false);
const rowsLoading = ref$1(false);
const polling = ref$1(false);
const scanError = ref$1('');
const scanNotice = ref$1(null);
const selected = ref$1([]);
const sortKey = ref$1('');
const sortDir = ref$1('asc');

let pollTimer = null;

// 目录唯一标识：同一 path 可能对应多个媒体库（shared/aliases），必须用后端 root.key 区分
function makeRootKey(path, name) {
  const text = String(path || '').trim();
  const label = String(name || '').trim();
  return label ? `${text}::${label}` : text
}

function uniqueValues(values) {
  const seen = new Set();
  const list = [];
  for (const value of values) {
    if (!value || seen.has(value)) continue
    seen.add(value);
    list.push(value);
  }
  return list
}

const rootsList = computed$1(() => {
  const seen = new Set();
  const list = [];
  for (const root of [...scanRoots.value, ...manualRoots.value]) {
    if (!root || !root.path || !root.key) continue
    if (seen.has(root.key)) continue
    seen.add(root.key);
    list.push(root);
  }
  return list
});

const selectedRootSet = computed$1(() => new Set(selectedRoots.value));
const selectedSet = computed$1(() => new Set(selected.value));
const isRunning = computed$1(() => scan.value?.status === 'running');
const scanStatusColor = computed$1(() => statusColor(scan.value?.status));
const resultRows = computed$1(() => asArray(scan.value?.rows));
const scanErrors = computed$1(() => asArray(scan.value?.errors).filter(item => item && item.path));
const failedCount = computed$1(() => asNumber(scan.value?.failed, scanErrors.value.length));
const progressValue = computed$1(() => Math.min(100, Math.max(0, asNumber(scan.value?.progress, 0))));
const showResults = computed$1(() => Boolean(scan.value) && (!isRunning.value || resultRows.value.length > 0));
const allSelected = computed$1(() => resultRows.value.length > 0 && selected.value.length === resultRows.value.length);
const someSelected = computed$1(() => selected.value.length > 0);

// 结果分组：按 rows 顺序分组，不重排行；旧快照无 group_* 字段时退回单表展示
const hasGroupData = computed$1(() => resultRows.value.some(
  row => row && (row.group_key || row.group_path || row.group_label),
));

const resultGroups = computed$1(() => {
  const groups = [];
  const index = new Map();
  for (const row of resultRows.value) {
    if (!row || !row.path) continue
    const key = String(row.group_key || row.group_path || '__ungrouped__');
    let group = index.get(key);
    if (!group) {
      group = {
        key,
        label: String(row.group_label || '') || (row.group_path ? baseName(row.group_path) : '未分组'),
        path: String(row.group_path || ''),
        media_type: String(row.group_media_type || ''),
        rows: [],
      };
      index.set(key, group);
      groups.push(group);
    }
    group.rows.push(row);
  }
  return groups
});

// 结果排序：默认保持后端顺序；排序只发生在每个媒体库分组内部，分组顺序不变
const SORTABLE_COLUMNS = ['name', 'size', 'modify_time'];

function compareRows(left, right, key) {
  if (key === 'name') {
    return String(left?.name || baseName(left?.path || '')).localeCompare(
      String(right?.name || baseName(right?.path || '')),
      undefined,
      { numeric: true, sensitivity: 'base' },
    )
  }
  const field = key === 'size' ? 'size' : 'modify_time';
  const a = asNumber(left?.[field], 0);
  const b = asNumber(right?.[field], 0);
  if (a === b) return 0
  return a < b ? -1 : 1
}

// 稳定排序：比较结果相同的行保持后端原始顺序（旧快照缺 modify_time 时按 0 处理）
function sortGroupRows(rows) {
  const key = sortKey.value;
  if (!key) return rows
  const factor = sortDir.value === 'desc' ? -1 : 1;
  return rows
    .map((row, index) => ({ row, index }))
    .sort((left, right) => {
      const result = compareRows(left.row, right.row, key);
      return result !== 0 ? result * factor : left.index - right.index
    })
    .map(entry => entry.row)
}

// 修改时间首次点击按最新优先（降序），文件/大小首次点击升序；再次点击当前列切换方向
function toggleSort(key) {
  if (!SORTABLE_COLUMNS.includes(key)) return
  if (sortKey.value === key) {
    sortDir.value = sortDir.value === 'asc' ? 'desc' : 'asc';
    return
  }
  sortKey.value = key;
  sortDir.value = key === 'modify_time' ? 'desc' : 'asc';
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
  const direction = key === 'modify_time' ? '降序' : '升序';
  return `按${label}${direction}排序`
}

const displayGroups = computed$1(() => {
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
});

const disallowedSelected = computed$1(() => rootsList.value
  .filter(root => selectedRootSet.value.has(root.key) && root.allowed === false));

const limitsText = computed$1(() => {
  const info = asObject(limits.value);
  const maxFiles = asNumber(info.max_files, 0);
  const maxResults = asNumber(info.max_results, 0);
  if (!maxFiles && !maxResults) return ''
  const parts = [];
  if (maxFiles) parts.push(`最多探测 ${maxFiles} 个文件`);
  if (maxResults) parts.push(`最多返回 ${maxResults} 个匹配`);
  const workers = asNumber(info.workers, 0);
  if (workers) parts.push(`探测并发 ${workers}`);
  return `单次扫描${parts.join('、')}。`
});

const resultSummary = computed$1(() => {
  const snapshot = asObject(scan.value);
  if (!snapshot.id && !snapshot.status) return ''
  return `共扫描 ${asNumber(snapshot.total)} 个视频，匹配 ${asNumber(snapshot.matched)} 个，探测失败 ${asNumber(snapshot.failed)} 个`
});

const progressText = computed$1(() => {
  const snapshot = asObject(scan.value);
  const total = asNumber(snapshot.total, 0);
  const scanned = asNumber(snapshot.scanned, 0);
  return `已探测 ${scanned} / ${total || '?'} · 匹配 ${asNumber(snapshot.matched)} · 失败 ${asNumber(snapshot.failed)}`
});

const phaseText = computed$1(() => {
  const snapshot = asObject(scan.value);
  return {
    collecting: '正在收集视频文件…',
    probing: '正在探测视频信息…',
    done: '扫描结束',
  }[snapshot.phase] || ''
});

const pickerInitialPath = computed$1(() => {
  const first = rootsList.value.find(root => selectedRootSet.value.has(root.key));
  const path = first?.path || '';
  if (!path) return ''
  return isVideoFile(baseName(path)) ? parentPath(path) : path
});

// ---------------------------------------------------------------- 请求封装
async function apiGet(path) {
  const response = await props.api.get(path);
  return unwrapResponse(response)
}

async function apiPost(path, payload) {
  const response = await props.api.post(path, payload);
  return unwrapResponse(response)
}

// ---------------------------------------------------------------- 目录处理
function rootAllowed(path, allowedList = allowedRoots.value) {
  const text = String(path || '');
  if (!text || !allowedList.length) return null
  return allowedList.some(root => {
    const base = String(root || '').replace(/\/+$/, '');
    return Boolean(base) && (text === base || text.startsWith(`${base}/`))
  })
}

function normalizeRoot(raw) {
  const path = String(raw?.path || '').trim().replace(/\/+$/, '') || String(raw?.path || '').trim();
  const name = String(raw?.name || '');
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
    const isObject = Boolean(item) && typeof item === 'object';
    if (!isObject) continue
    const path = String(item?.path || '').trim().replace(/\/+$/, '');
    if (!path) continue
    const name = String(item?.name || '');
    const key = String(item?.key || makeRootKey(path, name));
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
    });
  }
}

// 把 snapshot.roots（新：对象数组，旧：path 字符串数组）映射为选中的 key 列表
function rootsToKeys(items) {
  const keys = [];
  for (const item of asArray(items)) {
    if (item === null || item === undefined) continue
    if (typeof item !== 'object') {
      const path = String(item || '').trim();
      if (!path) continue
      const matches = rootsList.value.filter(root => root.path === path);
      if (matches.length) keys.push(...matches.map(root => root.key));
      else keys.push(path); // 旧快照：先按 path 兜底，目录加载完成后再重映射
      continue
    }
    const path = String(item.path || '').trim();
    if (!path) continue
    keys.push(String(item.key || makeRootKey(path, item.name || '')));
  }
  return uniqueValues(keys)
}

// 旧快照的 path 选中态在目录加载完成后转换成真实 key
function reconcileSelectedRoots() {
  if (!selectedRoots.value.length || !rootsList.value.length) return
  const known = new Set(rootsList.value.map(root => root.key));
  const pathMap = new Map();
  for (const root of rootsList.value) {
    if (!pathMap.has(root.path)) pathMap.set(root.path, []);
    pathMap.get(root.path).push(root.key);
  }
  const next = [];
  for (const key of selectedRoots.value) {
    if (known.has(key)) {
      next.push(key);
      continue
    }
    const matches = pathMap.get(key);
    if (matches) next.push(...matches);
    else next.push(key);
  }
  selectedRoots.value = uniqueValues(next);
}

// 清理与后端目录重复的手动/兜底 chip（包括旧快照按 path 造的临时 chip）
function pruneManualRootDuplicates() {
  if (!scanRoots.value.length || !manualRoots.value.length) return
  manualRoots.value = manualRoots.value.filter(root => {
    if (scanRoots.value.some(item => item.key === root.key)) return false
    const legacyPathKey = !String(root.key || '').includes('::');
    if (legacyPathKey && scanRoots.value.some(item => item.path === root.path)) return false
    return true
  });
}

// 旧快照的 roots 只给了 path 且该目录不在后端目录列表里时，补一个手动 chip 便于取消选中
function ensureLegacySelectedChips() {
  for (const key of selectedRoots.value) {
    const path = String(key || '');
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
    });
  }
}

function addSelectedRoot(key) {
  if (key && !selectedRootSet.value.has(key)) selectedRoots.value.push(key);
}

async function loadRoots() {
  rootsLoading.value = true;
  rootsError.value = '';
  try {
    const body = await apiGet(`${basePath.value}/scan/roots`);
    if (!body || body.success === false) throw new Error(body?.message || '扫描目录读取失败')
    scanRoots.value = asArray(body.roots).map(normalizeRoot).filter(root => root.path);
    allowedRoots.value = asArray(body.allowed_roots).map(item => String(item || '').trim()).filter(Boolean);
    limits.value = asObject(body.limits);
    rootWarnings.value = asArray(body.warnings).filter(Boolean);
    if (!rootsInitialized.value && !rootsTouched.value) {
      // 默认全选所有自动检测目录（同一 path 的不同媒体库也要分别选中）
      selectedRoots.value = scanRoots.value.filter(root => root.exists !== false).map(root => root.key);
      rootsInitialized.value = true;
    }
    // 先清理旧快照按 path 造的临时 chip，再做 path→key 映射，避免 path key 被临时 chip 认成有效 key
    pruneManualRootDuplicates();
    reconcileSelectedRoots();
    ensureLegacySelectedChips();
  } catch (error) {
    rootsError.value = errorMessage(error, '扫描目录读取失败，请点击重试');
  } finally {
    rootsLoading.value = false;
  }
}

function isRootSelected(key) {
  return selectedRootSet.value.has(key)
}

function toggleRoot(rootKey) {
  rootsTouched.value = true;
  const index = selectedRoots.value.indexOf(rootKey);
  if (index >= 0) selectedRoots.value.splice(index, 1);
  else selectedRoots.value.push(rootKey);
}

function selectAllRoots() {
  rootsTouched.value = true;
  selectedRoots.value = rootsList.value
    .filter(root => root.exists !== false)
    .map(root => root.key);
}

function clearRoots() {
  rootsTouched.value = true;
  selectedRoots.value = [];
}

function removeManualRoot(rootKey) {
  rootsTouched.value = true;
  manualRoots.value = manualRoots.value.filter(root => root.key !== rootKey);
  selectedRoots.value = selectedRoots.value.filter(item => item !== rootKey);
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
  const lines = [root?.path || ''];
  if (root?.media_type) lines.push(`类型：${root.media_type}`);
  if (root?.media_category) lines.push(`媒体分类：${root.media_category}`);
  if (root?.source) lines.push(`来源：${root.source}`);
  if (root?.exists === false) lines.push('目录不存在');
  if (root?.allowed === false) lines.push('不在允许的根目录内，加入队列前需调整配置');
  if (root?.manual) lines.push('手动添加');
  if (root?.shared) {
    lines.push(`同一目录同时被 ${rootSharedNames(root).join(' / ')} 媒体库使用`);
  }
  return lines.filter(Boolean).join('\n')
}

function onPickerConfirm(picked) {
  rootsTouched.value = true;
  let added = 0;
  for (const item of asArray(picked)) {
    const path = String(item || '').trim();
    if (!path) continue
    const existing = rootsList.value.filter(root => root.path === path);
    if (existing.length) {
      for (const root of existing) addSelectedRoot(root.key);
      continue
    }
    // 手动目录/文件用 path 作为 key
    const key = path;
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
      });
      added += 1;
    }
    addSelectedRoot(key);
  }
  if (added) scanNotice.value = { type: 'success', text: `已添加 ${added} 个手动目录/文件` };
}

// ---------------------------------------------------------------- 筛选条件
function numberOrNull(value) {
  const text = String(value ?? '').trim();
  if (!text) return null
  const number = Number(text);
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
  Object.assign(filters, defaultFilters(), preset?.filters || {});
  scanError.value = '';
}

function resetFilters() {
  applyPreset({ filters: {} });
}

function validateFilters() {
  const payload = currentFilters();
  for (const key of ['min_fps', 'max_fps']) {
    const value = payload[key];
    if (value !== null && (value <= 0 || value > 240)) return '帧率需大于 0 且不超过 240'
  }
  for (const key of ['min_bitrate', 'max_bitrate']) {
    const value = payload[key];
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
  const data = asObject(snapshot?.filters);
  if (!Object.keys(data).length) return
  filters.min_resolution = data.min_resolution || 'any';
  filters.max_resolution = data.max_resolution || 'any';
  filters.min_fps = data.min_fps === null || data.min_fps === undefined ? '' : String(data.min_fps);
  filters.max_fps = data.max_fps === null || data.max_fps === undefined ? '' : String(data.max_fps);
  filters.min_bitrate = data.min_bitrate === null || data.min_bitrate === undefined ? '' : String(data.min_bitrate);
  filters.max_bitrate = data.max_bitrate === null || data.max_bitrate === undefined ? '' : String(data.max_bitrate);
  filters.codecs = asArray(data.codecs).map(item => String(item));
  filters.hdr_only = Boolean(data.hdr_only);
  filters.keyword = String(data.keyword || '');
}

function applySnapshot(snapshot) {
  const data = asObject(snapshot);
  if (!data.id && !data.status) return
  const previousId = scan.value?.id;
  scan.value = data;
  snapshotFilters(data);
  const roots = asArray(data.roots);
  ensureRootChips(roots);
  if (roots.length && !rootsTouched.value) {
    selectedRoots.value = rootsToKeys(roots);
  }
  if (previousId && previousId !== data.id) selected.value = [];
  if (previousId !== data.id) {
    // 切换到新的扫描结果时回到后端默认顺序
    sortKey.value = '';
    sortDir.value = 'asc';
  }
  rootsInitialized.value = true;
  reconcileSelectedRoots();
  ensureLegacySelectedChips();
}

// 目录对象 → start 请求的 roots 项；手动目录的 name 用 basename、媒体类型留空
function rootPayload(rootKey) {
  const root = rootsList.value.find(item => item.key === rootKey);
  if (!root) {
    const path = String(rootKey || '').trim();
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
    scanError.value = '请至少选择一个扫描目录';
    return
  }
  const validation = validateFilters();
  if (validation) {
    scanError.value = validation;
    return
  }
  starting.value = true;
  scanError.value = '';
  scanNotice.value = null;
  try {
    const body = await apiPost(`${basePath.value}/scan/start`, {
      // 契约 C2：roots 传对象数组，保留媒体库名称/类型用于分组标签
      roots: selectedRoots.value.map(rootPayload),
      filters: currentFilters(),
    });
    if (!body || body.success === false) throw new Error(body?.message || '扫描启动失败')
    selected.value = [];
    // 新扫描默认回到后端顺序，避免沿用上一次结果的排序状态
    sortKey.value = '';
    sortDir.value = 'asc';
    if (body.scan) applySnapshot(body.scan);
    scanNotice.value = { type: 'info', text: body.message || '扫描已开始' };
    if (isRunning.value) startPolling();
    else await fetchRows();
  } catch (error) {
    scanError.value = errorMessage(error, '扫描启动失败');
  } finally {
    starting.value = false;
  }
}

function normalizeRemoteError(body) {
  return body?.message || body?.detail || ''
}

async function fetchRows() {
  const scanId = scan.value?.id;
  if (!scanId || rowsLoading.value) return
  rowsLoading.value = true;
  try {
    const body = await apiPost(`${basePath.value}/scan/status`, { scan_id: scanId, include_rows: true });
    if (!body || body.success === false) {
      const message = normalizeRemoteError(body);
      if (message && message !== '扫描任务不存在') scanError.value = message;
      return
    }
    if (body.scan) {
      scan.value = asObject(body.scan);
      const available = new Set(resultRows.value.map(row => row.path));
      selected.value = selected.value.filter(path => available.has(path));
    }
  } catch (error) {
    scanError.value = errorMessage(error, '扫描结果读取失败');
  } finally {
    rowsLoading.value = false;
  }
}

async function pollStatus() {
  const scanId = scan.value?.id;
  if (!scanId || polling.value) return
  polling.value = true;
  try {
    const body = await apiPost(`${basePath.value}/scan/status`, { scan_id: scanId, include_rows: false });
    if (!body || body.success === false) {
      stopPolling();
      const message = normalizeRemoteError(body);
      if (message && message !== '扫描任务不存在') scanError.value = message;
      return
    }
    if (!body.scan) {
      stopPolling();
      return
    }
    scan.value = asObject(body.scan);
    if (!isRunning.value) {
      stopPolling();
      await fetchRows();
    }
  } catch (error) {
    // 单次轮询失败不打断界面，等待下一次轮询
    scanError.value = errorMessage(error, '扫描状态读取失败');
  } finally {
    polling.value = false;
  }
}

function startPolling() {
  stopPolling();
  pollTimer = setInterval(pollStatus, POLL_INTERVAL);
}

function stopPolling() {
  if (pollTimer) clearInterval(pollTimer);
  pollTimer = null;
}

async function cancelScan() {
  const scanId = scan.value?.id;
  if (!scanId || cancelling.value) return
  cancelling.value = true;
  scanError.value = '';
  try {
    const body = await apiPost(`${basePath.value}/scan/cancel`, { scan_id: scanId });
    if (!body || body.success === false) throw new Error(body?.message || '取消扫描失败')
    scanNotice.value = { type: 'warning', text: body.message || '正在停止扫描' };
    await pollStatus();
  } catch (error) {
    scanError.value = errorMessage(error, '取消扫描失败');
  } finally {
    cancelling.value = false;
  }
}

async function restoreStatus() {
  if (statusLoading.value) return
  statusLoading.value = true;
  try {
    const body = await apiPost(`${basePath.value}/scan/status`, { include_rows: false });
    // 从未扫描/旧任务已失效时静默忽略，不打扰用户
    if (!body || body.success === false) return
    if (!body.scan) return
    applySnapshot(body.scan);
    if (isRunning.value) startPolling();
    else await fetchRows();
  } catch (error) {
    // 恢复历史状态失败时不打断目录选择
  } finally {
    statusLoading.value = false;
  }
}

// ---------------------------------------------------------------- 结果选择
function toggleRow(path, value) {
  if (!path) return
  if (value) {
    if (!selectedSet.value.has(path)) selected.value.push(path);
  } else {
    selected.value = selected.value.filter(item => item !== path);
  }
}

function selectAllRows(value) {
  if (value) selected.value = resultRows.value.map(row => row.path).filter(Boolean);
  else selected.value = [];
}

// 分组选择：组头/组表头的全选只影响本组，全局全选仍跨所有组
function groupSelected(group) {
  const rows = asArray(group?.rows).filter(row => row?.path);
  return rows.length > 0 && rows.every(row => selectedSet.value.has(row.path))
}

function groupIndeterminate(group) {
  const rows = asArray(group?.rows).filter(row => row?.path);
  return rows.some(row => selectedSet.value.has(row.path)) && !groupSelected(group)
}

function groupSelectedCount(group) {
  return asArray(group?.rows).filter(row => row?.path && selectedSet.value.has(row.path)).length
}

function toggleGroup(group, value) {
  const paths = asArray(group?.rows).map(row => row?.path).filter(Boolean);
  if (value) {
    for (const path of paths) {
      if (!selectedSet.value.has(path)) selected.value.push(path);
    }
  } else {
    const remove = new Set(paths);
    selected.value = selected.value.filter(path => !remove.has(path));
  }
}

function addSelected() {
  if (!selected.value.length) return
  emit('add', selected.value.slice());
  close();
}

// ---------------------------------------------------------------- 展示辅助
function bitrateText(row) {
  const text = String(row?.bit_rate_text || '').trim();
  if (text) return text
  const bitRate = asNumber(row?.bit_rate, 0);
  if (bitRate <= 0) return '-'
  const mbps = bitRate / 1e6;
  return `${mbps.toFixed(mbps >= 10 ? 1 : 2)} Mbps`
}

function fpsText(row) {
  const text = String(row?.fps_text || '').trim();
  if (text) return text
  const value = Number(row?.fps);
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
  isSmall.value = window.innerWidth < 720;
}

function openDialog() {
  updateSmallScreen();
  scanError.value = '';
  rootsTouched.value = false;
  sortKey.value = '';
  sortDir.value = 'asc';
  loadRoots();
  restoreStatus();
}

function close() {
  stopPolling();
  emit('update:modelValue', false);
}

function onDialogToggle(value) {
  if (!value) stopPolling();
  emit('update:modelValue', value);
}

watch$1(() => props.modelValue, opened => {
  if (opened) openDialog();
  else stopPolling();
});

onMounted$1(() => {
  if (props.modelValue) openDialog();
});

onBeforeUnmount$1(stopPolling);

return (_ctx, _cache) => {
  const _component_VToolbarTitle = _resolveComponent$1("VToolbarTitle");
  const _component_VSpacer = _resolveComponent$1("VSpacer");
  const _component_VBtn = _resolveComponent$1("VBtn");
  const _component_VToolbar = _resolveComponent$1("VToolbar");
  const _component_VIcon = _resolveComponent$1("VIcon");
  const _component_VChip = _resolveComponent$1("VChip");
  const _component_VAlert = _resolveComponent$1("VAlert");
  const _component_VProgressLinear = _resolveComponent$1("VProgressLinear");
  const _component_VDivider = _resolveComponent$1("VDivider");
  const _component_VSelect = _resolveComponent$1("VSelect");
  const _component_VCol = _resolveComponent$1("VCol");
  const _component_VTextField = _resolveComponent$1("VTextField");
  const _component_VRow = _resolveComponent$1("VRow");
  const _component_VSwitch = _resolveComponent$1("VSwitch");
  const _component_VCheckbox = _resolveComponent$1("VCheckbox");
  const _component_VTable = _resolveComponent$1("VTable");
  const _component_VExpansionPanelTitle = _resolveComponent$1("VExpansionPanelTitle");
  const _component_VExpansionPanelText = _resolveComponent$1("VExpansionPanelText");
  const _component_VExpansionPanel = _resolveComponent$1("VExpansionPanel");
  const _component_VExpansionPanels = _resolveComponent$1("VExpansionPanels");
  const _component_VCardText = _resolveComponent$1("VCardText");
  const _component_VCardActions = _resolveComponent$1("VCardActions");
  const _component_VCard = _resolveComponent$1("VCard");
  const _component_VDialog = _resolveComponent$1("VDialog");

  return (_openBlock$1(), _createElementBlock$1(_Fragment$1, null, [
    _createVNode$1(_component_VDialog, {
      "model-value": __props.modelValue,
      fullscreen: isSmall.value,
      "max-width": "86rem",
      scrollable: "",
      "onUpdate:modelValue": onDialogToggle
    }, {
      default: _withCtx$1(() => [
        _createVNode$1(_component_VCard, { class: "vt-scan-dialog" }, {
          default: _withCtx$1(() => [
            _createVNode$1(_component_VToolbar, {
              color: "primary",
              density: "comfortable"
            }, {
              default: _withCtx$1(() => [
                _createVNode$1(_component_VToolbarTitle, null, {
                  default: _withCtx$1(() => [...(_cache[18] || (_cache[18] = [
                    _createTextVNode$1("媒体库筛选", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode$1(_component_VSpacer),
                _createVNode$1(_component_VBtn, {
                  icon: "mdi-close",
                  variant: "text",
                  "aria-label": "关闭",
                  onClick: close
                })
              ]),
              _: 1
            }),
            _createVNode$1(_component_VCardText, { class: "vt-scan-body" }, {
              default: _withCtx$1(() => [
                _createElementVNode$1("div", _hoisted_1$1, [
                  _createElementVNode$1("div", _hoisted_2$1, [
                    _createVNode$1(_component_VIcon, {
                      icon: "mdi-folder-multiple-outline",
                      size: "18",
                      class: "me-1"
                    }),
                    _cache[22] || (_cache[22] = _createElementVNode$1("span", { class: "vt-section-title" }, "扫描目录", -1)),
                    _createVNode$1(_component_VChip, {
                      size: "x-small",
                      variant: "tonal",
                      color: "info"
                    }, {
                      default: _withCtx$1(() => [
                        _createTextVNode$1("已选 " + _toDisplayString$1(selectedRoots.value.length), 1)
                      ]),
                      _: 1
                    }),
                    _createVNode$1(_component_VSpacer),
                    _createVNode$1(_component_VBtn, {
                      size: "small",
                      variant: "text",
                      "prepend-icon": "mdi-select-all",
                      onClick: selectAllRoots
                    }, {
                      default: _withCtx$1(() => [...(_cache[19] || (_cache[19] = [
                        _createTextVNode$1(" 全选媒体库 ", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode$1(_component_VBtn, {
                      size: "small",
                      variant: "text",
                      "prepend-icon": "mdi-eraser",
                      disabled: !selectedRoots.value.length,
                      onClick: clearRoots
                    }, {
                      default: _withCtx$1(() => [...(_cache[20] || (_cache[20] = [
                        _createTextVNode$1(" 清空目录 ", -1)
                      ]))]),
                      _: 1
                    }, 8, ["disabled"]),
                    _createVNode$1(_component_VBtn, {
                      size: "small",
                      variant: "tonal",
                      "prepend-icon": "mdi-folder-search-outline",
                      onClick: _cache[0] || (_cache[0] = $event => (pickerOpen.value = true))
                    }, {
                      default: _withCtx$1(() => [...(_cache[21] || (_cache[21] = [
                        _createTextVNode$1(" 选择其他文件夹 ", -1)
                      ]))]),
                      _: 1
                    })
                  ]),
                  (rootsError.value)
                    ? (_openBlock$1(), _createBlock$1(_component_VAlert, {
                        key: 0,
                        type: "warning",
                        variant: "tonal",
                        density: "compact",
                        class: "mt-2"
                      }, {
                        append: _withCtx$1(() => [
                          _createVNode$1(_component_VBtn, {
                            size: "small",
                            variant: "text",
                            onClick: loadRoots
                          }, {
                            default: _withCtx$1(() => [...(_cache[23] || (_cache[23] = [
                              _createTextVNode$1("重试", -1)
                            ]))]),
                            _: 1
                          })
                        ]),
                        default: _withCtx$1(() => [
                          _createTextVNode$1(_toDisplayString$1(rootsError.value) + " ", 1)
                        ]),
                        _: 1
                      }))
                    : _createCommentVNode$1("", true),
                  (rootsLoading.value)
                    ? (_openBlock$1(), _createBlock$1(_component_VProgressLinear, {
                        key: 1,
                        indeterminate: "",
                        color: "primary",
                        class: "mt-2"
                      }))
                    : _createCommentVNode$1("", true),
                  (rootsList.value.length)
                    ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_3$1, [
                        (_openBlock$1(true), _createElementBlock$1(_Fragment$1, null, _renderList$1(rootsList.value, (root) => {
                          return (_openBlock$1(), _createBlock$1(_component_VChip, {
                            key: root.key,
                            color: root.allowed === false ? 'warning' : 'primary',
                            variant: isRootSelected(root.key) ? 'flat' : 'tonal',
                            closable: root.manual,
                            class: _normalizeClass(["vt-root-chip", {
                'vt-root-chip--selected': isRootSelected(root.key),
                'vt-root-chip--idle': !isRootSelected(root.key),
              }]),
                            title: rootTooltip(root),
                            onClick: $event => (toggleRoot(root.key)),
                            "onClick:close": $event => (removeManualRoot(root.key))
                          }, {
                            default: _withCtx$1(() => [
                              _createVNode$1(_component_VIcon, {
                                start: "",
                                size: "16",
                                icon: rootIcon(root)
                              }, null, 8, ["icon"]),
                              _createTextVNode$1(" " + _toDisplayString$1(rootLabel(root)) + " ", 1),
                              (root.shared)
                                ? (_openBlock$1(), _createBlock$1(_component_VIcon, {
                                    key: 0,
                                    end: "",
                                    size: "14",
                                    icon: "mdi-link-variant",
                                    class: "ms-1"
                                  }))
                                : _createCommentVNode$1("", true),
                              (isRootSelected(root.key))
                                ? (_openBlock$1(), _createBlock$1(_component_VIcon, {
                                    key: 1,
                                    end: "",
                                    size: "16",
                                    icon: "mdi-check",
                                    class: "ms-1"
                                  }))
                                : _createCommentVNode$1("", true),
                              (root.allowed === false)
                                ? (_openBlock$1(), _createBlock$1(_component_VIcon, {
                                    key: 2,
                                    end: "",
                                    size: "14",
                                    icon: "mdi-alert-outline",
                                    class: "ms-1"
                                  }))
                                : _createCommentVNode$1("", true)
                            ]),
                            _: 2
                          }, 1032, ["color", "variant", "closable", "class", "title", "onClick", "onClick:close"]))
                        }), 128))
                      ]))
                    : (!rootsLoading.value && !rootsError.value)
                      ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_4$1, " 未检测到可用的媒体库目录；可点击“选择其他文件夹”手动添加扫描目录或视频文件。 "))
                      : _createCommentVNode$1("", true),
                  (_openBlock$1(true), _createElementBlock$1(_Fragment$1, null, _renderList$1(rootWarnings.value, (warning, index) => {
                    return (_openBlock$1(), _createBlock$1(_component_VAlert, {
                      key: `root-warning-${index}`,
                      type: "warning",
                      variant: "tonal",
                      density: "compact",
                      class: "mt-2",
                      text: warning
                    }, null, 8, ["text"]))
                  }), 128)),
                  (disallowedSelected.value.length)
                    ? (_openBlock$1(), _createBlock$1(_component_VAlert, {
                        key: 4,
                        type: "warning",
                        variant: "tonal",
                        density: "compact",
                        class: "mt-2"
                      }, {
                        default: _withCtx$1(() => [
                          _createTextVNode$1(" 所选目录中有 " + _toDisplayString$1(disallowedSelected.value.length) + " 个不在“允许的根目录”内（仍可扫描）： " + _toDisplayString$1(disallowedSelected.value.map(root => root.path).join('、')) + "。加入转码队列前需要在配置页的“允许的根目录”中添加这些目录。 ", 1)
                        ]),
                        _: 1
                      }))
                    : _createCommentVNode$1("", true),
                  (limitsText.value)
                    ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_5$1, _toDisplayString$1(limitsText.value), 1))
                    : _createCommentVNode$1("", true)
                ]),
                _createVNode$1(_component_VDivider, { class: "my-4" }),
                _createElementVNode$1("div", _hoisted_6$1, [
                  _createElementVNode$1("div", _hoisted_7$1, [
                    _createVNode$1(_component_VIcon, {
                      icon: "mdi-filter-variant",
                      size: "18",
                      class: "me-1"
                    }),
                    _cache[24] || (_cache[24] = _createElementVNode$1("span", { class: "vt-section-title" }, "筛选条件", -1)),
                    _cache[25] || (_cache[25] = _createElementVNode$1("span", { class: "text-caption text-medium-emphasis" }, "默认不做限制，扫描后匹配全部视频", -1)),
                    _createVNode$1(_component_VSpacer),
                    (_openBlock$1(), _createElementBlock$1(_Fragment$1, null, _renderList$1(PRESETS, (preset) => {
                      return _createVNode$1(_component_VBtn, {
                        key: preset.key,
                        size: "small",
                        variant: "tonal",
                        class: "vt-preset-btn",
                        onClick: $event => (applyPreset(preset))
                      }, {
                        default: _withCtx$1(() => [
                          _createTextVNode$1(_toDisplayString$1(preset.title), 1)
                        ]),
                        _: 2
                      }, 1032, ["onClick"])
                    }), 64))
                  ]),
                  _createVNode$1(_component_VRow, {
                    dense: "",
                    class: "mt-1"
                  }, {
                    default: _withCtx$1(() => [
                      _createVNode$1(_component_VCol, {
                        cols: "6",
                        sm: "3",
                        md: "2"
                      }, {
                        default: _withCtx$1(() => [
                          _createVNode$1(_component_VSelect, {
                            modelValue: filters.min_resolution,
                            "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((filters.min_resolution) = $event)),
                            items: RESOLUTION_OPTIONS,
                            label: "最小分辨率",
                            density: "compact",
                            "hide-details": ""
                          }, null, 8, ["modelValue"])
                        ]),
                        _: 1
                      }),
                      _createVNode$1(_component_VCol, {
                        cols: "6",
                        sm: "3",
                        md: "2"
                      }, {
                        default: _withCtx$1(() => [
                          _createVNode$1(_component_VSelect, {
                            modelValue: filters.max_resolution,
                            "onUpdate:modelValue": _cache[2] || (_cache[2] = $event => ((filters.max_resolution) = $event)),
                            items: RESOLUTION_OPTIONS,
                            label: "最大分辨率",
                            density: "compact",
                            "hide-details": ""
                          }, null, 8, ["modelValue"])
                        ]),
                        _: 1
                      }),
                      _createVNode$1(_component_VCol, {
                        cols: "6",
                        sm: "3",
                        md: "2"
                      }, {
                        default: _withCtx$1(() => [
                          _createVNode$1(_component_VTextField, {
                            modelValue: filters.min_bitrate,
                            "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((filters.min_bitrate) = $event)),
                            modelModifiers: { number: true },
                            label: "最小码率（Mbps）",
                            type: "number",
                            min: "0",
                            step: "0.1",
                            density: "compact",
                            "hide-details": ""
                          }, null, 8, ["modelValue"])
                        ]),
                        _: 1
                      }),
                      _createVNode$1(_component_VCol, {
                        cols: "6",
                        sm: "3",
                        md: "2"
                      }, {
                        default: _withCtx$1(() => [
                          _createVNode$1(_component_VTextField, {
                            modelValue: filters.max_bitrate,
                            "onUpdate:modelValue": _cache[4] || (_cache[4] = $event => ((filters.max_bitrate) = $event)),
                            modelModifiers: { number: true },
                            label: "最大码率（Mbps）",
                            type: "number",
                            min: "0",
                            step: "0.1",
                            density: "compact",
                            "hide-details": ""
                          }, null, 8, ["modelValue"])
                        ]),
                        _: 1
                      }),
                      _createVNode$1(_component_VCol, {
                        cols: "6",
                        sm: "3",
                        md: "2"
                      }, {
                        default: _withCtx$1(() => [
                          _createVNode$1(_component_VTextField, {
                            modelValue: filters.min_fps,
                            "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((filters.min_fps) = $event)),
                            modelModifiers: { number: true },
                            label: "最小帧率（fps）",
                            type: "number",
                            min: "0",
                            step: "0.001",
                            density: "compact",
                            "hide-details": ""
                          }, null, 8, ["modelValue"])
                        ]),
                        _: 1
                      }),
                      _createVNode$1(_component_VCol, {
                        cols: "6",
                        sm: "3",
                        md: "2"
                      }, {
                        default: _withCtx$1(() => [
                          _createVNode$1(_component_VTextField, {
                            modelValue: filters.max_fps,
                            "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((filters.max_fps) = $event)),
                            modelModifiers: { number: true },
                            label: "最大帧率（fps）",
                            type: "number",
                            min: "0",
                            step: "0.001",
                            density: "compact",
                            "hide-details": ""
                          }, null, 8, ["modelValue"])
                        ]),
                        _: 1
                      })
                    ]),
                    _: 1
                  }),
                  _cache[27] || (_cache[27] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mt-1" }, " 码率指整体平均码率（format bit_rate，缺失时回退视频流码率）；分辨率按 4K / 2K / 1080p 等级比较。 ", -1)),
                  _createVNode$1(_component_VRow, {
                    dense: "",
                    class: "mt-2"
                  }, {
                    default: _withCtx$1(() => [
                      _createVNode$1(_component_VCol, {
                        cols: "12",
                        sm: "6",
                        md: "4"
                      }, {
                        default: _withCtx$1(() => [
                          _createVNode$1(_component_VSelect, {
                            modelValue: filters.codecs,
                            "onUpdate:modelValue": _cache[7] || (_cache[7] = $event => ((filters.codecs) = $event)),
                            items: CODEC_OPTIONS,
                            label: "视频编码（可多选，不选=不限）",
                            multiple: "",
                            chips: "",
                            "closable-chips": "",
                            density: "compact",
                            "hide-details": ""
                          }, null, 8, ["modelValue"])
                        ]),
                        _: 1
                      }),
                      _createVNode$1(_component_VCol, {
                        cols: "12",
                        sm: "6",
                        md: "4"
                      }, {
                        default: _withCtx$1(() => [
                          _createVNode$1(_component_VTextField, {
                            modelValue: filters.keyword,
                            "onUpdate:modelValue": _cache[8] || (_cache[8] = $event => ((filters.keyword) = $event)),
                            label: "文件名/路径关键词",
                            placeholder: "例如：HDR、2024、Season 01",
                            clearable: "",
                            density: "compact",
                            "hide-details": "",
                            "prepend-inner-icon": "mdi-magnify"
                          }, null, 8, ["modelValue"])
                        ]),
                        _: 1
                      }),
                      _createVNode$1(_component_VCol, {
                        cols: "12",
                        sm: "6",
                        md: "2"
                      }, {
                        default: _withCtx$1(() => [
                          _createVNode$1(_component_VSwitch, {
                            modelValue: filters.hdr_only,
                            "onUpdate:modelValue": _cache[9] || (_cache[9] = $event => ((filters.hdr_only) = $event)),
                            label: "仅 HDR",
                            density: "compact",
                            "hide-details": "",
                            color: "warning"
                          }, null, 8, ["modelValue"])
                        ]),
                        _: 1
                      }),
                      _createVNode$1(_component_VCol, {
                        cols: "12",
                        sm: "6",
                        md: "2",
                        class: "d-flex align-center"
                      }, {
                        default: _withCtx$1(() => [
                          _createVNode$1(_component_VBtn, {
                            variant: "text",
                            size: "small",
                            "prepend-icon": "mdi-restore",
                            onClick: resetFilters
                          }, {
                            default: _withCtx$1(() => [...(_cache[26] || (_cache[26] = [
                              _createTextVNode$1("重置筛选", -1)
                            ]))]),
                            _: 1
                          })
                        ]),
                        _: 1
                      })
                    ]),
                    _: 1
                  })
                ]),
                _createVNode$1(_component_VDivider, { class: "my-4" }),
                _createElementVNode$1("div", _hoisted_8$1, [
                  _createElementVNode$1("div", _hoisted_9$1, [
                    _createVNode$1(_component_VIcon, {
                      icon: "mdi-magnify-scan",
                      size: "18",
                      class: "me-1"
                    }),
                    _cache[30] || (_cache[30] = _createElementVNode$1("span", { class: "vt-section-title" }, "扫描控制", -1)),
                    (scan.value)
                      ? (_openBlock$1(), _createBlock$1(_component_VChip, {
                          key: 0,
                          size: "x-small",
                          variant: "tonal",
                          color: scanStatusColor.value
                        }, {
                          default: _withCtx$1(() => [
                            _createTextVNode$1(_toDisplayString$1(scan.value.status_text || scan.value.status), 1)
                          ]),
                          _: 1
                        }, 8, ["color"]))
                      : _createCommentVNode$1("", true),
                    _createVNode$1(_component_VSpacer),
                    _createVNode$1(_component_VBtn, {
                      color: "primary",
                      "prepend-icon": "mdi-magnify-scan",
                      loading: starting.value,
                      disabled: !selectedRoots.value.length || isRunning.value,
                      onClick: startScan
                    }, {
                      default: _withCtx$1(() => [...(_cache[28] || (_cache[28] = [
                        _createTextVNode$1(" 开始扫描 ", -1)
                      ]))]),
                      _: 1
                    }, 8, ["loading", "disabled"]),
                    (isRunning.value)
                      ? (_openBlock$1(), _createBlock$1(_component_VBtn, {
                          key: 1,
                          color: "warning",
                          variant: "tonal",
                          "prepend-icon": "mdi-stop",
                          loading: cancelling.value,
                          onClick: cancelScan
                        }, {
                          default: _withCtx$1(() => [...(_cache[29] || (_cache[29] = [
                            _createTextVNode$1(" 取消扫描 ", -1)
                          ]))]),
                          _: 1
                        }, 8, ["loading"]))
                      : _createCommentVNode$1("", true)
                  ]),
                  (!selectedRoots.value.length)
                    ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_10$1, " 请先在上方选择至少一个扫描目录 "))
                    : _createCommentVNode$1("", true),
                  (scanError.value)
                    ? (_openBlock$1(), _createBlock$1(_component_VAlert, {
                        key: 1,
                        type: "error",
                        variant: "tonal",
                        density: "compact",
                        closable: "",
                        class: "mt-2",
                        "onClick:close": _cache[10] || (_cache[10] = $event => (scanError.value = ''))
                      }, {
                        default: _withCtx$1(() => [
                          _createTextVNode$1(_toDisplayString$1(scanError.value), 1)
                        ]),
                        _: 1
                      }))
                    : _createCommentVNode$1("", true),
                  (scanNotice.value)
                    ? (_openBlock$1(), _createBlock$1(_component_VAlert, {
                        key: 2,
                        type: scanNotice.value.type,
                        variant: "tonal",
                        density: "compact",
                        closable: "",
                        class: "mt-2",
                        "onClick:close": _cache[11] || (_cache[11] = $event => (scanNotice.value = null))
                      }, {
                        default: _withCtx$1(() => [
                          _createTextVNode$1(_toDisplayString$1(scanNotice.value.text), 1)
                        ]),
                        _: 1
                      }, 8, ["type"]))
                    : _createCommentVNode$1("", true),
                  (isRunning.value)
                    ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_11$1, [
                        _createVNode$1(_component_VProgressLinear, {
                          "model-value": progressValue.value,
                          color: "primary",
                          height: "8",
                          rounded: "",
                          striped: ""
                        }, null, 8, ["model-value"]),
                        _createElementVNode$1("div", _hoisted_12$1, _toDisplayString$1(progressValue.value) + "% · " + _toDisplayString$1(phaseText.value) + " · " + _toDisplayString$1(progressText.value), 1),
                        (scan.value.current_path)
                          ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_13$1, " 当前：" + _toDisplayString$1(scan.value.current_path), 1))
                          : _createCommentVNode$1("", true)
                      ]))
                    : _createCommentVNode$1("", true)
                ]),
                (showResults.value)
                  ? (_openBlock$1(), _createElementBlock$1(_Fragment$1, { key: 0 }, [
                      _createVNode$1(_component_VDivider, { class: "my-4" }),
                      _createElementVNode$1("div", _hoisted_14$1, [
                        _createElementVNode$1("div", _hoisted_15$1, [
                          _createVNode$1(_component_VIcon, {
                            icon: "mdi-format-list-checks",
                            size: "18",
                            class: "me-1"
                          }),
                          _cache[31] || (_cache[31] = _createElementVNode$1("span", { class: "vt-section-title" }, "筛选结果", -1)),
                          (scan.value?.status_text)
                            ? (_openBlock$1(), _createBlock$1(_component_VChip, {
                                key: 0,
                                size: "x-small",
                                variant: "tonal",
                                color: scanStatusColor.value
                              }, {
                                default: _withCtx$1(() => [
                                  _createTextVNode$1(_toDisplayString$1(scan.value.status_text), 1)
                                ]),
                                _: 1
                              }, 8, ["color"]))
                            : _createCommentVNode$1("", true),
                          _createVNode$1(_component_VSpacer),
                          _createVNode$1(_component_VChip, {
                            size: "small",
                            variant: "tonal",
                            color: "primary"
                          }, {
                            default: _withCtx$1(() => [
                              _createTextVNode$1("已选 " + _toDisplayString$1(selected.value.length), 1)
                            ]),
                            _: 1
                          })
                        ]),
                        _createElementVNode$1("div", _hoisted_16$1, [
                          _createElementVNode$1("span", _hoisted_17$1, _toDisplayString$1(resultSummary.value), 1),
                          (scan.value?.truncated)
                            ? (_openBlock$1(), _createBlock$1(_component_VChip, {
                                key: 0,
                                size: "x-small",
                                color: "warning",
                                variant: "tonal"
                              }, {
                                default: _withCtx$1(() => [...(_cache[32] || (_cache[32] = [
                                  _createTextVNode$1(" 文件数已达上限，部分文件未扫描 ", -1)
                                ]))]),
                                _: 1
                              }))
                            : _createCommentVNode$1("", true),
                          (scan.value?.results_truncated)
                            ? (_openBlock$1(), _createBlock$1(_component_VChip, {
                                key: 1,
                                size: "x-small",
                                color: "warning",
                                variant: "tonal"
                              }, {
                                default: _withCtx$1(() => [...(_cache[33] || (_cache[33] = [
                                  _createTextVNode$1(" 匹配数已达上限 ", -1)
                                ]))]),
                                _: 1
                              }))
                            : _createCommentVNode$1("", true),
                          (scan.value?.cancel_requested)
                            ? (_openBlock$1(), _createBlock$1(_component_VChip, {
                                key: 2,
                                size: "x-small",
                                color: "warning",
                                variant: "tonal"
                              }, {
                                default: _withCtx$1(() => [...(_cache[34] || (_cache[34] = [
                                  _createTextVNode$1("取消中", -1)
                                ]))]),
                                _: 1
                              }))
                            : _createCommentVNode$1("", true),
                          (scan.value?.elapsed)
                            ? (_openBlock$1(), _createElementBlock$1("span", _hoisted_18$1, "耗时 " + _toDisplayString$1(scan.value.elapsed) + " 秒", 1))
                            : _createCommentVNode$1("", true)
                        ]),
                        (scan.value?.filters_text)
                          ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_19$1, " 筛选条件：" + _toDisplayString$1(scan.value.filters_text), 1))
                          : _createCommentVNode$1("", true),
                        (_openBlock$1(true), _createElementBlock$1(_Fragment$1, null, _renderList$1(_unref$1(asArray)(scan.value?.warnings), (warning, index) => {
                          return (_openBlock$1(), _createElementBlock$1("div", {
                            key: `scan-warning-${index}`,
                            class: "text-caption text-warning mt-1"
                          }, " • " + _toDisplayString$1(warning), 1))
                        }), 128)),
                        (scan.value?.status === 'failed')
                          ? (_openBlock$1(), _createBlock$1(_component_VAlert, {
                              key: 1,
                              type: "error",
                              variant: "tonal",
                              density: "compact",
                              class: "mt-2",
                              text: scan.value?.message || '扫描失败'
                            }, null, 8, ["text"]))
                          : (scan.value?.status === 'cancelled' && scan.value?.message)
                            ? (_openBlock$1(), _createBlock$1(_component_VAlert, {
                                key: 2,
                                type: "warning",
                                variant: "tonal",
                                density: "compact",
                                class: "mt-2",
                                text: scan.value.message
                              }, null, 8, ["text"]))
                            : _createCommentVNode$1("", true),
                        (!resultRows.value.length)
                          ? (_openBlock$1(), _createBlock$1(_component_VAlert, {
                              key: 3,
                              type: "info",
                              variant: "tonal",
                              density: "compact",
                              class: "mt-2",
                              text: "没有匹配的影视文件；可放宽筛选条件后重新扫描。"
                            }))
                          : (_openBlock$1(), _createElementBlock$1(_Fragment$1, { key: 4 }, [
                              _createElementVNode$1("div", _hoisted_20$1, [
                                _createVNode$1(_component_VCheckbox, {
                                  "model-value": allSelected.value,
                                  indeterminate: someSelected.value && !allSelected.value,
                                  density: "compact",
                                  "hide-details": "",
                                  label: "全选",
                                  "onUpdate:modelValue": selectAllRows
                                }, null, 8, ["model-value", "indeterminate"]),
                                _createVNode$1(_component_VBtn, {
                                  size: "small",
                                  variant: "tonal",
                                  "prepend-icon": "mdi-check-all",
                                  onClick: _cache[12] || (_cache[12] = $event => (selectAllRows(true)))
                                }, {
                                  default: _withCtx$1(() => [
                                    _createTextVNode$1(" 全选（" + _toDisplayString$1(resultRows.value.length) + "） ", 1)
                                  ]),
                                  _: 1
                                }),
                                _createVNode$1(_component_VBtn, {
                                  size: "small",
                                  variant: "text",
                                  "prepend-icon": "mdi-close-box-multiple-outline",
                                  disabled: !selected.value.length,
                                  onClick: _cache[13] || (_cache[13] = $event => (selectAllRows(false)))
                                }, {
                                  default: _withCtx$1(() => [...(_cache[35] || (_cache[35] = [
                                    _createTextVNode$1(" 清空选择 ", -1)
                                  ]))]),
                                  _: 1
                                }, 8, ["disabled"]),
                                _createElementVNode$1("span", _hoisted_21$1, " 已选 " + _toDisplayString$1(selected.value.length) + " / 共 " + _toDisplayString$1(resultRows.value.length), 1),
                                _createVNode$1(_component_VSpacer),
                                (rowsLoading.value)
                                  ? (_openBlock$1(), _createBlock$1(_component_VProgressLinear, {
                                      key: 0,
                                      indeterminate: "",
                                      color: "primary",
                                      class: "vt-rows-loading"
                                    }))
                                  : _createCommentVNode$1("", true)
                              ]),
                              (_openBlock$1(true), _createElementBlock$1(_Fragment$1, null, _renderList$1(displayGroups.value, (group) => {
                                return (_openBlock$1(), _createElementBlock$1("div", {
                                  key: group.key,
                                  class: "vt-result-group",
                                  "data-group-key": group.key
                                }, [
                                  (hasGroupData.value)
                                    ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_23$1, [
                                        _createVNode$1(_component_VCheckbox, {
                                          "model-value": groupSelected(group),
                                          indeterminate: groupIndeterminate(group),
                                          density: "compact",
                                          "hide-details": "",
                                          "aria-label": `全选 ${group.label}`,
                                          "onUpdate:modelValue": value => toggleGroup(group, value)
                                        }, null, 8, ["model-value", "indeterminate", "aria-label", "onUpdate:modelValue"]),
                                        _createElementVNode$1("span", _hoisted_24$1, _toDisplayString$1(group.label), 1),
                                        _createVNode$1(_component_VChip, {
                                          size: "x-small",
                                          variant: "tonal",
                                          color: "primary"
                                        }, {
                                          default: _withCtx$1(() => [
                                            _createTextVNode$1(_toDisplayString$1(group.rows.length) + " 个视频 ", 1)
                                          ]),
                                          _: 2
                                        }, 1024),
                                        (group.path)
                                          ? (_openBlock$1(), _createElementBlock$1("span", _hoisted_25$1, _toDisplayString$1(group.path), 1))
                                          : _createCommentVNode$1("", true),
                                        (group.media_type)
                                          ? (_openBlock$1(), _createBlock$1(_component_VChip, {
                                              key: 1,
                                              size: "x-small",
                                              variant: "tonal",
                                              color: "info"
                                            }, {
                                              default: _withCtx$1(() => [
                                                _createTextVNode$1(_toDisplayString$1(group.media_type), 1)
                                              ]),
                                              _: 2
                                            }, 1024))
                                          : _createCommentVNode$1("", true),
                                        _createVNode$1(_component_VSpacer),
                                        _createElementVNode$1("span", _hoisted_26$1, " 已选 " + _toDisplayString$1(groupSelectedCount(group)) + " / " + _toDisplayString$1(group.rows.length), 1)
                                      ]))
                                    : _createCommentVNode$1("", true),
                                  _createElementVNode$1("div", {
                                    class: _normalizeClass(["vt-table-wrap", hasGroupData.value ? 'mt-1' : 'mt-2'])
                                  }, [
                                    _createVNode$1(_component_VTable, {
                                      density: "compact",
                                      hover: "",
                                      class: "vt-scan-table"
                                    }, {
                                      default: _withCtx$1(() => [
                                        _createElementVNode$1("thead", null, [
                                          _createElementVNode$1("tr", null, [
                                            _createElementVNode$1("th", _hoisted_27$1, [
                                              (hasGroupData.value)
                                                ? (_openBlock$1(), _createBlock$1(_component_VCheckbox, {
                                                    key: 0,
                                                    "model-value": groupSelected(group),
                                                    indeterminate: groupIndeterminate(group),
                                                    density: "compact",
                                                    "hide-details": "",
                                                    "aria-label": `全选 ${group.label}`,
                                                    "onUpdate:modelValue": value => toggleGroup(group, value)
                                                  }, null, 8, ["model-value", "indeterminate", "aria-label", "onUpdate:modelValue"]))
                                                : (_openBlock$1(), _createBlock$1(_component_VCheckbox, {
                                                    key: 1,
                                                    "model-value": allSelected.value,
                                                    indeterminate: someSelected.value && !allSelected.value,
                                                    density: "compact",
                                                    "hide-details": "",
                                                    "onUpdate:modelValue": selectAllRows
                                                  }, null, 8, ["model-value", "indeterminate"]))
                                            ]),
                                            _createElementVNode$1("th", {
                                              class: "text-start",
                                              scope: "col",
                                              "aria-sort": ariaSort('name')
                                            }, [
                                              _createElementVNode$1("button", {
                                                type: "button",
                                                class: "vt-sort-btn",
                                                "data-sort-key": "name",
                                                "data-sort-icon": sortIcon('name'),
                                                title: sortTitle('name', '文件'),
                                                "aria-label": sortTitle('name', '文件'),
                                                onClick: _cache[14] || (_cache[14] = $event => (toggleSort('name')))
                                              }, [
                                                _cache[36] || (_cache[36] = _createElementVNode$1("span", null, "文件", -1)),
                                                _createVNode$1(_component_VIcon, {
                                                  size: "14",
                                                  class: "vt-sort-icon",
                                                  icon: sortIcon('name')
                                                }, null, 8, ["icon"])
                                              ], 8, _hoisted_29$1)
                                            ], 8, _hoisted_28$1),
                                            _cache[39] || (_cache[39] = _createElementVNode$1("th", {
                                              class: "text-start",
                                              style: {"width":"150px"},
                                              scope: "col"
                                            }, "分辨率", -1)),
                                            _cache[40] || (_cache[40] = _createElementVNode$1("th", {
                                              class: "text-start",
                                              style: {"width":"100px"},
                                              scope: "col"
                                            }, "帧率", -1)),
                                            _cache[41] || (_cache[41] = _createElementVNode$1("th", {
                                              class: "text-start",
                                              style: {"width":"120px"},
                                              scope: "col"
                                            }, "码率", -1)),
                                            _createElementVNode$1("th", {
                                              class: "text-start",
                                              style: {"width":"100px"},
                                              scope: "col",
                                              "aria-sort": ariaSort('size')
                                            }, [
                                              _createElementVNode$1("button", {
                                                type: "button",
                                                class: "vt-sort-btn",
                                                "data-sort-key": "size",
                                                "data-sort-icon": sortIcon('size'),
                                                title: sortTitle('size', '大小'),
                                                "aria-label": sortTitle('size', '大小'),
                                                onClick: _cache[15] || (_cache[15] = $event => (toggleSort('size')))
                                              }, [
                                                _cache[37] || (_cache[37] = _createElementVNode$1("span", null, "大小", -1)),
                                                _createVNode$1(_component_VIcon, {
                                                  size: "14",
                                                  class: "vt-sort-icon",
                                                  icon: sortIcon('size')
                                                }, null, 8, ["icon"])
                                              ], 8, _hoisted_31$1)
                                            ], 8, _hoisted_30$1),
                                            _cache[42] || (_cache[42] = _createElementVNode$1("th", {
                                              class: "text-start",
                                              style: {"width":"100px"},
                                              scope: "col"
                                            }, "时长", -1)),
                                            _createElementVNode$1("th", {
                                              class: "text-start",
                                              style: {"width":"160px"},
                                              scope: "col",
                                              "aria-sort": ariaSort('modify_time')
                                            }, [
                                              _createElementVNode$1("button", {
                                                type: "button",
                                                class: "vt-sort-btn",
                                                "data-sort-key": "modify_time",
                                                "data-sort-icon": sortIcon('modify_time'),
                                                title: sortTitle('modify_time', '修改时间'),
                                                "aria-label": sortTitle('modify_time', '修改时间'),
                                                onClick: _cache[16] || (_cache[16] = $event => (toggleSort('modify_time')))
                                              }, [
                                                _cache[38] || (_cache[38] = _createElementVNode$1("span", null, "修改时间", -1)),
                                                _createVNode$1(_component_VIcon, {
                                                  size: "14",
                                                  class: "vt-sort-icon",
                                                  icon: sortIcon('modify_time')
                                                }, null, 8, ["icon"])
                                              ], 8, _hoisted_33$1)
                                            ], 8, _hoisted_32$1),
                                            _cache[43] || (_cache[43] = _createElementVNode$1("th", {
                                              class: "text-start",
                                              style: {"width":"170px"},
                                              scope: "col"
                                            }, "编码", -1))
                                          ])
                                        ]),
                                        _createElementVNode$1("tbody", null, [
                                          (_openBlock$1(true), _createElementBlock$1(_Fragment$1, null, _renderList$1(group.rows, (row) => {
                                            return (_openBlock$1(), _createElementBlock$1("tr", {
                                              key: row.path,
                                              "data-row-path": row.path,
                                              "data-row-name": row.name || _unref$1(baseName)(row.path)
                                            }, [
                                              _createElementVNode$1("td", _hoisted_35$1, [
                                                _createVNode$1(_component_VCheckbox, {
                                                  "model-value": selectedSet.value.has(row.path),
                                                  density: "compact",
                                                  "hide-details": "",
                                                  "onUpdate:modelValue": value => toggleRow(row.path, value)
                                                }, null, 8, ["model-value", "onUpdate:modelValue"])
                                              ]),
                                              _createElementVNode$1("td", _hoisted_36$1, [
                                                _createElementVNode$1("div", _hoisted_37$1, _toDisplayString$1(row.name || _unref$1(baseName)(row.path)), 1),
                                                _createElementVNode$1("div", _hoisted_38$1, _toDisplayString$1(row.directory || _unref$1(parentPath)(row.path)), 1)
                                              ]),
                                              _createElementVNode$1("td", null, [
                                                _createElementVNode$1("div", _hoisted_39$1, _toDisplayString$1(row.resolution || '-'), 1),
                                                (resolutionChip(row))
                                                  ? (_openBlock$1(), _createBlock$1(_component_VChip, {
                                                      key: 0,
                                                      size: "x-small",
                                                      variant: "tonal",
                                                      color: "warning",
                                                      class: "mt-1"
                                                    }, {
                                                      default: _withCtx$1(() => [
                                                        _createTextVNode$1(_toDisplayString$1(resolutionChip(row)), 1)
                                                      ]),
                                                      _: 2
                                                    }, 1024))
                                                  : _createCommentVNode$1("", true)
                                              ]),
                                              _createElementVNode$1("td", _hoisted_40$1, _toDisplayString$1(fpsText(row)), 1),
                                              _createElementVNode$1("td", _hoisted_41$1, _toDisplayString$1(bitrateText(row)), 1),
                                              _createElementVNode$1("td", _hoisted_42$1, _toDisplayString$1(sizeText(row)), 1),
                                              _createElementVNode$1("td", _hoisted_43$1, _toDisplayString$1(durationText(row)), 1),
                                              _createElementVNode$1("td", _hoisted_44$1, _toDisplayString$1(_unref$1(formatTime)(row.modify_time)), 1),
                                              _createElementVNode$1("td", null, [
                                                _createVNode$1(_component_VChip, {
                                                  size: "x-small",
                                                  variant: "tonal",
                                                  color: "info"
                                                }, {
                                                  default: _withCtx$1(() => [
                                                    _createTextVNode$1(_toDisplayString$1(row.codec_label || row.codec || '-'), 1)
                                                  ]),
                                                  _: 2
                                                }, 1024),
                                                (row.hdr)
                                                  ? (_openBlock$1(), _createBlock$1(_component_VChip, {
                                                      key: 0,
                                                      size: "x-small",
                                                      variant: "tonal",
                                                      color: "warning",
                                                      class: "ms-1"
                                                    }, {
                                                      default: _withCtx$1(() => [...(_cache[44] || (_cache[44] = [
                                                        _createTextVNode$1("HDR", -1)
                                                      ]))]),
                                                      _: 1
                                                    }))
                                                  : _createCommentVNode$1("", true),
                                                (row.bit_depth && row.bit_depth !== 8)
                                                  ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_45$1, _toDisplayString$1(row.bit_depth) + "-bit ", 1))
                                                  : _createCommentVNode$1("", true)
                                              ])
                                            ], 8, _hoisted_34$1))
                                          }), 128))
                                        ])
                                      ]),
                                      _: 2
                                    }, 1024)
                                  ], 2)
                                ], 8, _hoisted_22$1))
                              }), 128))
                            ], 64)),
                        (scanErrors.value.length)
                          ? (_openBlock$1(), _createBlock$1(_component_VExpansionPanels, {
                              key: 5,
                              variant: "accordion",
                              class: "mt-3"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VExpansionPanel, null, {
                                  default: _withCtx$1(() => [
                                    _createVNode$1(_component_VExpansionPanelTitle, null, {
                                      default: _withCtx$1(() => [
                                        _createVNode$1(_component_VIcon, {
                                          icon: "mdi-alert-circle-outline",
                                          size: "18",
                                          class: "me-2"
                                        }),
                                        _createTextVNode$1(" 查看无法读取的文件（" + _toDisplayString$1(failedCount.value) + "） ", 1)
                                      ]),
                                      _: 1
                                    }),
                                    _createVNode$1(_component_VExpansionPanelText, null, {
                                      default: _withCtx$1(() => [
                                        (_openBlock$1(true), _createElementBlock$1(_Fragment$1, null, _renderList$1(scanErrors.value, (item, index) => {
                                          return (_openBlock$1(), _createElementBlock$1("div", {
                                            key: `${item.path}-${index}`,
                                            class: "vt-scan-error"
                                          }, [
                                            _createElementVNode$1("div", _hoisted_46$1, _toDisplayString$1(item.path), 1),
                                            _createElementVNode$1("div", _hoisted_47$1, _toDisplayString$1(item.message || '-'), 1)
                                          ]))
                                        }), 128)),
                                        (failedCount.value > scanErrors.value.length)
                                          ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_48$1, " 仅显示前 " + _toDisplayString$1(scanErrors.value.length) + " 条，共 " + _toDisplayString$1(failedCount.value) + " 个文件无法读取。 ", 1))
                                          : _createCommentVNode$1("", true)
                                      ]),
                                      _: 1
                                    })
                                  ]),
                                  _: 1
                                })
                              ]),
                              _: 1
                            }))
                          : _createCommentVNode$1("", true)
                      ])
                    ], 64))
                  : _createCommentVNode$1("", true)
              ]),
              _: 1
            }),
            _createVNode$1(_component_VDivider),
            _createVNode$1(_component_VCardActions, { class: "vt-scan-actions" }, {
              default: _withCtx$1(() => [
                _createElementVNode$1("span", _hoisted_49$1, [
                  _createTextVNode$1(" 已选 " + _toDisplayString$1(selected.value.length) + " / " + _toDisplayString$1(resultRows.value.length) + " 个视频 ", 1),
                  (isRunning.value)
                    ? (_openBlock$1(), _createElementBlock$1(_Fragment$1, { key: 0 }, [
                        _createTextVNode$1(" · 扫描仍在进行，可先关闭弹窗")
                      ], 64))
                    : _createCommentVNode$1("", true)
                ]),
                _createVNode$1(_component_VSpacer),
                _createVNode$1(_component_VBtn, {
                  variant: "text",
                  onClick: close
                }, {
                  default: _withCtx$1(() => [...(_cache[45] || (_cache[45] = [
                    _createTextVNode$1("取消", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode$1(_component_VBtn, {
                  color: "primary",
                  "prepend-icon": "mdi-playlist-plus",
                  disabled: !selected.value.length,
                  onClick: addSelected
                }, {
                  default: _withCtx$1(() => [
                    _createTextVNode$1(" 添加所选（" + _toDisplayString$1(selected.value.length) + "）到转码列表 ", 1)
                  ]),
                  _: 1
                }, 8, ["disabled"])
              ]),
              _: 1
            })
          ]),
          _: 1
        })
      ]),
      _: 1
    }, 8, ["model-value", "fullscreen"]),
    _createVNode$1(FilePickerDialog, {
      modelValue: pickerOpen.value,
      "onUpdate:modelValue": _cache[17] || (_cache[17] = $event => ((pickerOpen).value = $event)),
      api: __props.api,
      "initial-path": pickerInitialPath.value,
      onConfirm: onPickerConfirm
    }, null, 8, ["modelValue", "api", "initial-path"])
  ], 64))
}
}

};
const ScanDialog = /*#__PURE__*/_export_sfc(_sfc_main$1, [['__scopeId',"data-v-ed210690"]]);

const {resolveComponent:_resolveComponent,createVNode:_createVNode,createElementVNode:_createElementVNode,toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,withCtx:_withCtx,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,renderList:_renderList,Fragment:_Fragment,createElementBlock:_createElementBlock,unref:_unref,mergeProps:_mergeProps} = await importShared('vue');


const _hoisted_1 = { class: "vt-page" };
const _hoisted_2 = { class: "vt-page-body" };
const _hoisted_3 = { class: "vt-kv" };
const _hoisted_4 = { class: "vt-kv-value" };
const _hoisted_5 = { class: "vt-kv" };
const _hoisted_6 = { class: "vt-kv-value" };
const _hoisted_7 = { class: "vt-kv" };
const _hoisted_8 = { class: "vt-kv-value" };
const _hoisted_9 = { class: "vt-kv" };
const _hoisted_10 = { class: "vt-kv-value" };
const _hoisted_11 = { class: "vt-kv" };
const _hoisted_12 = { class: "vt-kv-value" };
const _hoisted_13 = {
  key: 0,
  class: "text-medium-emphasis"
};
const _hoisted_14 = {
  key: 1,
  class: "text-medium-emphasis"
};
const _hoisted_15 = {
  key: 1,
  class: "text-medium-emphasis"
};
const _hoisted_16 = { class: "vt-kv" };
const _hoisted_17 = { class: "vt-kv-value vt-chips" };
const _hoisted_18 = { class: "vt-kv" };
const _hoisted_19 = { class: "vt-kv-value vt-chips" };
const _hoisted_20 = {
  key: 2,
  class: "vt-notes mt-2"
};
const _hoisted_21 = { class: "vt-action-row" };
const _hoisted_22 = {
  key: 1,
  class: "vt-probe-wrap mt-3"
};
const _hoisted_23 = { class: "vt-path-cell" };
const _hoisted_24 = { class: "text-body-2" };
const _hoisted_25 = { class: "vt-path text-caption" };
const _hoisted_26 = { class: "text-body-2" };
const _hoisted_27 = { class: "text-caption text-medium-emphasis" };
const _hoisted_28 = {
  key: 0,
  class: "text-caption text-warning mt-1"
};
const _hoisted_29 = {
  key: 1,
  class: "text-error text-body-2"
};
const _hoisted_30 = {
  key: 0,
  class: "text-error text-body-2"
};
const _hoisted_31 = { class: "text-body-2" };
const _hoisted_32 = {
  key: 0,
  class: "vt-path text-caption text-warning"
};
const _hoisted_33 = {
  key: 1,
  class: "text-medium-emphasis"
};
const _hoisted_34 = { class: "vt-path-cell" };
const _hoisted_35 = {
  key: 0,
  class: "vt-path text-caption"
};
const _hoisted_36 = {
  key: 1,
  class: "text-caption text-error"
};
const _hoisted_37 = {
  key: 2,
  class: "text-medium-emphasis"
};
const _hoisted_38 = { class: "vt-plan-hint" };
const _hoisted_39 = { class: "vt-plan-hint" };
const _hoisted_40 = { class: "vt-plan-hint" };
const _hoisted_41 = {
  class: "d-flex align-center flex-wrap",
  style: {"gap":"8px"}
};
const _hoisted_42 = { class: "vt-submit-row" };
const _hoisted_43 = { class: "vt-queue-chips" };
const _hoisted_44 = {
  class: "vt-queue-actions",
  "data-testid": "queue-actions"
};
const _hoisted_45 = {
  class: "text-caption text-medium-emphasis vt-selection-count",
  "data-testid": "selection-count"
};
const _hoisted_46 = {
  key: 1,
  class: "vt-empty"
};
const _hoisted_47 = {
  key: 2,
  class: "vt-table-wrap"
};
const _hoisted_48 = {
  class: "text-center vt-select-cell",
  style: {"width":"48px"}
};
const _hoisted_49 = ["data-job-id"];
const _hoisted_50 = { class: "text-center vt-select-cell" };
const _hoisted_51 = { class: "vt-path-cell" };
const _hoisted_52 = { class: "text-body-2" };
const _hoisted_53 = { class: "vt-path text-caption" };
const _hoisted_54 = {
  key: 0,
  class: "vt-path text-caption text-medium-emphasis"
};
const _hoisted_55 = {
  key: 1,
  class: "text-caption text-error mt-1"
};
const _hoisted_56 = { class: "vt-tooltip-list" };
const _hoisted_57 = { class: "text-caption text-medium-emphasis mt-1" };
const _hoisted_58 = { key: 0 };
const _hoisted_59 = { key: 0 };
const _hoisted_60 = { key: 1 };
const _hoisted_61 = { key: 2 };
const _hoisted_62 = { class: "text-body-2" };
const _hoisted_63 = { class: "text-caption text-medium-emphasis" };
const _hoisted_64 = {
  key: 0,
  class: "text-caption text-warning"
};
const _hoisted_65 = { class: "text-body-2" };
const _hoisted_66 = {
  key: 0,
  class: "text-caption text-success"
};
const _hoisted_67 = { class: "text-caption" };
const _hoisted_68 = {
  key: 0,
  class: "text-medium-emphasis"
};
const _hoisted_69 = { class: "vt-row-actions" };
const _hoisted_70 = {
  key: 3,
  class: "vt-queue-pager"
};
const _hoisted_71 = { class: "text-caption text-medium-emphasis" };

const {computed,onBeforeUnmount,onMounted,reactive,ref,watch} = await importShared('vue');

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

const _sfc_main = {
  __name: 'Page',
  props: {
  api: { type: Object, default: () => ({}) },
  initialConfig: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'VideoTranscoder' },
  nativeSubscribe: { type: Function, default: null },
  showSwitch: { type: Boolean, default: true },
},
  emits: ['close', 'switch'],
  setup(__props, { emit: __emit }) {

const props = __props;

const emit = __emit;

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
};

const CONTAINER_OPTIONS = [
  { title: 'MKV（推荐，字幕/多音轨兼容好）', value: 'mkv' },
  { title: 'MP4（移动端/网页兼容好）', value: 'mp4' },
];
const QUALITY_MODE_OPTIONS = [
  { title: '恒定质量（CRF / CQ）', value: 'crf' },
  { title: '平均码率', value: 'bitrate' },
];
const PRESET_OPTIONS = [
  { title: '很快（体积优先）', value: 'veryfast' },
  { title: '快', value: 'fast' },
  { title: '中等（推荐）', value: 'medium' },
  { title: '慢（质量优先）', value: 'slow' },
  { title: '很慢（最慢，质量最好）', value: 'veryslow' },
];
const RESOLUTION_OPTIONS = [
  { title: '保持源分辨率', value: 'keep' },
  { title: '2160p（4K）', value: '2160p' },
  { title: '1440p（2K）', value: '1440p' },
  { title: '1080p', value: '1080p' },
  { title: '720p', value: '720p' },
  { title: '480p', value: '480p' },
  { title: '自定义宽度', value: 'custom' },
];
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
];
const PIXEL_FORMAT_OPTIONS = [
  { title: '自动（保持源位深）', value: 'auto' },
  { title: '8-bit', value: '8bit' },
  { title: '10-bit（HEVC/AV1）', value: '10bit' },
];
const HDR_OPTIONS = [
  { title: '保留 HDR（尽量原样传递）', value: 'keep' },
  { title: 'HDR → SDR 色调映射（CPU，较慢）', value: 'tonemap' },
];
const AUDIO_CODEC_OPTIONS = [
  { title: '复制原音频', value: 'copy' },
  { title: 'AAC', value: 'aac' },
  { title: 'AC3', value: 'ac3' },
  { title: 'EAC3', value: 'eac3' },
  { title: 'Opus', value: 'opus' },
  { title: 'FLAC（仅 MKV）', value: 'flac' },
];
const AUDIO_STREAM_OPTIONS = [
  { title: '全部音轨', value: 'all' },
  { title: '仅第一条', value: 'first' },
];
const SUBTITLE_OPTIONS = [
  { title: '复制字幕（MP4 自动转文本字幕）', value: 'copy' },
  { title: '不保留字幕', value: 'drop' },
];
const ACCELERATION_OPTIONS = [
  { title: '自动（GPU 优先，失败回退 CPU）', value: 'auto' },
  { title: '仅 NVENC（失败即报错）', value: 'nvenc' },
  { title: '仅 CPU', value: 'cpu' },
];
const HW_DECODE_OPTIONS = [
  { title: '自动（NVDEC 可用时）', value: 'auto' },
  { title: '仅 CPU 解码', value: 'cpu' },
];
const OUTPUT_MODE_OPTIONS = [
  { title: '源文件同目录', value: 'sibling' },
  { title: '指定目录', value: 'directory' },
];
const VIDEO_MODE_OPTIONS = [
  { title: '重新编码视频（默认）', value: 'encode' },
  { title: '复制原视频流（不重新编码，可只转音频）', value: 'copy' },
];

// 管理页标签页：默认第一个“运行环境与硬件加速”
const TABS = [
  { value: 'environment', title: '运行环境与硬件加速', icon: 'mdi-expansion-card' },
  { value: 'create', title: '新建转码任务', icon: 'mdi-filmstrip-box-multiple' },
  { value: 'jobs', title: '任务队列', icon: 'mdi-progress-clock' },
];

// 任务队列每页条数可选项（纯前端分页）
const PAGE_SIZE_OPTIONS = [10, 20, 50, 100];

const basePath = computed(() => `plugin/${props.pluginId}`);
const options = reactive({ ...INITIAL_OPTIONS });
const defaults = reactive({ ...INITIAL_OPTIONS });

const caps = ref({});
const capsLoaded = ref(false);
const capsLoading = ref(false);
const optionsInitialized = ref(false);

const jobs = ref([]);
const summary = reactive({ total: 0, queued: 0, running: 0, completed: 0, failed: 0, cancelled: 0 });
const queue = reactive({ active: 0, concurrency: 1, running: false, enabled: true });

const pathsText = ref('');
const probed = ref([]);
const probeLoading = ref(false);
const submitting = ref(false);
const actionJobId = ref('');
const pickerOpen = ref(false);
const scanOpen = ref(false);
const activeTab = ref('environment');
const jobsPage = ref(1);
const jobsPerPage = ref(20);
const autoRefresh = ref(true);
const refreshing = ref(false);

const errors = reactive({ caps: '', jobs: '', probe: '', create: '', action: '' });
const notice = ref(null);

// 任务队列多选（仅保存 id；刷新后自动剔除已不存在的任务）
const selectedJobIds = ref([]);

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
});
let pendingConfirmAction = null;

const JOB_CANCELLABLE_STATUSES = ['queued', 'running'];
const JOB_FINISHED_STATUSES = ['completed', 'failed', 'cancelled'];

let refreshTimer = null;

// ---------------------------------------------------------------- 派生状态
const gpu = computed(() => asObject(caps.value.gpu));
const ffmpegInfo = computed(() => asObject(caps.value.ffmpeg));
const ffprobeInfo = computed(() => asObject(caps.value.ffprobe));
const nvenc = computed(() => asObject(caps.value.nvenc));
const cpuEncoders = computed(() => asObject(caps.value.cpu));
const capWarnings = computed(() => asArray(caps.value.warnings).filter(Boolean));
const capNotes = computed(() => asArray(caps.value.notes).filter(Boolean));
const gpuDevices = computed(() => asArray(gpu.value.devices));
const gpuName = computed(() => gpuDevices.value[0]?.name || '未检测到 NVIDIA GPU');
const ffmpegVersion = computed(() => ffmpegInfo.value.version || '不可用');
const ffprobeVersion = computed(() => ffprobeInfo.value.version || '不可用');
const nvencCodecs = computed(() => asArray(caps.value.available_nvenc_codecs));
const nvidiaAvailable = computed(() => nvencCodecs.value.length > 0);
const detectedAt = computed(() => asNumber(caps.value.detected_at));

const paths = computed(() => splitPathLines(pathsText.value));
const pickerInitialPath = computed(() => {
  const first = paths.value[0] || '';
  if (!first) return ''
  const name = baseName(first);
  return isVideoFile(name) ? parentPath(first) : first
});

const providerEnabled = computed(() => queue.enabled !== false);
const copyVideo = computed(() => options.video_mode === 'copy');
const suffixEmpty = computed(() => !String(options.filename_suffix || '').trim());
// 文件名后缀为空 + 成功后删除源文件 + 同目录 = 原地替换源文件（同名）
const inplaceReplace = computed(() => (
  options.remove_source
  && options.output_mode === 'sibling'
  && suffixEmpty.value
));
const canSubmit = computed(() => providerEnabled.value && paths.value.length > 0 && !submitting.value);

// ---------------------------------------------------------------- 任务队列分页（纯前端）
// 后端 /jobs 一次返回全部记录（keep_history 上限 1000），这里只对渲染做分页。
const jobsPerPageSize = computed(() => Math.max(1, asNumber(jobsPerPage.value, 20)));
const jobsPageCount = computed(() => Math.max(1, Math.ceil(jobs.value.length / jobsPerPageSize.value)));
// 当前页经过收敛后的实际页码，避免数据刷新后越界出现空白页
const jobsCurrentPage = computed(() => Math.min(Math.max(1, asNumber(jobsPage.value, 1)), jobsPageCount.value));
const pagedJobs = computed(() => {
  const start = (jobsCurrentPage.value - 1) * jobsPerPageSize.value;
  return jobs.value.slice(start, start + jobsPerPageSize.value)
});
const jobsPageStart = computed(() => (jobs.value.length
  ? (jobsCurrentPage.value - 1) * jobsPerPageSize.value + 1
  : 0));
const jobsPageEnd = computed(() => Math.min(
  jobs.value.length,
  jobsCurrentPage.value * jobsPerPageSize.value,
));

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

const selectedSet = computed(() => new Set(selectedJobIds.value));
// 顺序跟随当前队列顺序，避免跨页勾选后 payload 顺序不稳定
const selectedJobs = computed(() => jobs.value.filter(job => selectedSet.value.has(job.id)));
const selectedCount = computed(() => selectedJobs.value.length);
const selectedCancellableJobs = computed(() => selectedJobs.value.filter(isCancellableJob));
const selectedRemovableJobs = computed(() => selectedJobs.value.filter(isRemovableJob));
const cancellableJobs = computed(() => jobs.value.filter(isCancellableJob));
const nonRunningJobs = computed(() => jobs.value.filter(isRemovableJob));
const finishedJobs = computed(() => jobs.value.filter(job => JOB_FINISHED_STATUSES.includes(job.status)));
const canCancelSelected = computed(() => selectedCancellableJobs.value.length > 0);
const canRemoveSelected = computed(() => selectedRemovableJobs.value.length > 0);
const canCancelAll = computed(() => (
  asNumber(summary.queued, 0) + asNumber(summary.running, 0) > 0
));
const canRemoveAll = computed(() => nonRunningJobs.value.length > 0);
const hasSelection = computed(() => selectedJobs.value.length > 0);
const pageSelectedCount = computed(() => (
  pagedJobs.value.filter(job => selectedSet.value.has(job.id)).length
));
const pageAllSelected = computed(() => (
  pagedJobs.value.length > 0 && pageSelectedCount.value === pagedJobs.value.length
));
const pageSomeSelected = computed(() => (
  pageSelectedCount.value > 0 && !pageAllSelected.value
));

const selectedResolutionNeedsWidth = computed(() => options.resolution === 'custom');
const selectedFpsNeedsCustom = computed(() => options.fps === 'custom');
const SHORT_CODEC = { h264: 'H.264', hevc: 'H.265', av1: 'AV1', vp9: 'VP9' };
const shortCodec = code => SHORT_CODEC[code] || String(code || '').toUpperCase();

const qualityHint = computed(() => options.quality_mode === 'bitrate'
  ? '单位 kbps；100–100000'
  : '数值越小质量越高、体积越大：x264/x265 为 0–51，AV1/VP9 为 0–63');
const qualityLabel = computed(() => options.quality_mode === 'bitrate' ? '平均码率（kbps）' : '质量值 CRF/CQ');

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
]);

const nvencChips = computed(() => ['h264', 'hevc', 'av1'].map(codec => {
  const item = asObject(nvenc.value[codec]);
  return {
    codec,
    label: shortCodec(codec),
    available: Boolean(item.available),
    tenBit: Boolean(item.ten_bit),
    reason: item.available
      ? (item.ten_bit ? '支持 8/10-bit' : '支持 8-bit')
      : (item.reason || '不可用'),
  }
}));

const cpuChips = computed(() => ['h264', 'hevc', 'av1', 'vp9'].map(codec => {
  const item = asObject(cpuEncoders.value[codec]);
  return {
    codec: shortCodec(codec),
    available: Boolean(item.available),
    encoder: item.encoder || '不可用',
  }
}));

const planBitDepthLabel = computed(() => {
  if (options.hdr === 'tonemap') return '8-bit（HDR→SDR）'
  if (options.pixel_format === '10bit') return '10-bit'
  if (options.pixel_format === '8bit') return '8-bit'
  return '位深自动'
});

const planHint = computed(() => {
  if (copyVideo.value) {
    return '将复制原视频流（不重新编码），只按当前参数处理音频/字幕并重新封装，适合只转码音频或更换容器'
  }
  if (!capsLoaded.value) return '正在检测 ffmpeg 与 GPU 能力…'
  const codec = options.codec;
  const cpuEncoder = asObject(cpuEncoders.value[codec]).encoder || 'CPU 编码器';
  if (options.acceleration === 'cpu') return `将使用 CPU 编码：${cpuEncoder}`
  if (codec === 'vp9') return 'VP9 没有 NVENC 硬件编码器，将使用 CPU 编码'
  const support = asObject(nvenc.value[codec]);
  const needTenBit = options.pixel_format === '10bit';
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
});

const sourceCount = computed(() => paths.value.length);

// ---------------------------------------------------------------- 请求封装
async function apiGet(path) {
  const response = await props.api.get(path);
  return unwrapResponse(response)
}

async function apiPost(path, payload) {
  const response = await props.api.post(path, payload);
  return unwrapResponse(response)
}

// ---------------------------------------------------------------- 能力检测
function applyDefaults(defaultValues) {
  Object.assign(defaults, defaultValues || {});
  if (!optionsInitialized.value) {
    Object.assign(options, { ...INITIAL_OPTIONS, ...(defaultValues || {}) });
    optionsInitialized.value = true;
  }
}

async function loadCapabilities(force = false) {
  capsLoading.value = true;
  errors.caps = '';
  try {
    const body = force
      ? await apiPost(`${basePath.value}/capabilities/refresh`, {})
      : await apiGet(`${basePath.value}/capabilities`);
    if (!body || body.success === false) throw new Error(body?.message || '硬件能力检测失败')
    caps.value = asObject(body.capabilities);
    applyDefaults(asObject(body.defaults));
    queue.concurrency = asNumber(body.concurrency, queue.concurrency);
    queue.enabled = body.enabled !== false;
    capsLoaded.value = true;
  } catch (error) {
    errors.caps = errorMessage(error, '硬件能力检测失败，请点击重试');
  } finally {
    capsLoading.value = false;
  }
}

// ---------------------------------------------------------------- 任务列表
async function loadJobs(silent = false) {
  if (refreshing.value) return
  refreshing.value = true;
  if (!silent) errors.jobs = '';
  try {
    const body = await apiGet(`${basePath.value}/jobs`);
    if (!body || body.success === false) throw new Error(body?.message || '任务列表读取失败')
    jobs.value = asArray(body.jobs);
    pruneSelectedJobs(new Set(jobs.value.map(job => job.id).filter(Boolean)));
    const incoming = asObject(body.summary);
    summary.total = asNumber(incoming.total, jobs.value.length);
    for (const status of ['queued', 'running', 'completed', 'failed', 'cancelled']) {
      summary[status] = asNumber(incoming[status], 0);
    }
    queue.active = asNumber(body.active, queue.active);
    queue.concurrency = asNumber(body.concurrency, queue.concurrency);
    queue.running = Boolean(body.running);
    queue.enabled = body.enabled !== false;
  } catch (error) {
    if (!silent) errors.jobs = errorMessage(error, '任务列表读取失败');
  } finally {
    refreshing.value = false;
  }
}

async function refreshAll() {
  await Promise.all([loadCapabilities(false), loadJobs()]);
}

// ---------------------------------------------------------------- 解析 / 添加
async function probePaths() {
  const list = splitPathLines(pathsText.value);
  if (!list.length) {
    errors.probe = '请先输入视频文件绝对路径，或点击“选择视频”';
    return
  }
  probeLoading.value = true;
  errors.probe = '';
  notice.value = null;
  try {
    const body = await apiPost(`${basePath.value}/probe`, {
      paths: list,
      options: { ...options },
    });
    if (!body || body.success === false) throw new Error(body?.message || '解析失败')
    probed.value = asArray(body.items);
    if (body.truncated) {
      notice.value = { type: 'warning', text: body.message || '视频文件过多，已截断' };
    }
    if (!probed.value.length) {
      errors.probe = '没有解析到视频文件';
    } else if (!probed.value.some(item => item.ok)) {
      errors.probe = '所有文件都无法解析，请查看下方提示';
    }
  } catch (error) {
    errors.probe = errorMessage(error, '解析失败，请点击重试');
  } finally {
    probeLoading.value = false;
  }
}

function appendPickedPaths(picked) {
  const merged = splitPathLines(pathsText.value);
  for (const path of picked || []) {
    const value = String(path || '').trim();
    if (value && !merged.includes(value)) merged.push(value);
  }
  pathsText.value = merged.join('\n');
  // 文件夹需要后端递归展开，自动逐文件探测可能很慢，改为提示用户手动预览
  if (merged.every(path => isVideoFile(baseName(path)))) {
    probePaths();
  } else {
    probed.value = [];
    errors.probe = '';
    notice.value = {
      type: 'info',
      text: '已添加文件夹路径，加入队列时会递归转码其中的视频；可点击“解析信息 / 预览方案”先查看展开结果。',
    };
  }
}

// 媒体库筛选弹窗勾选结果 → 去重追加到转码目标路径列表
function appendScannedPaths(picked) {
  const merged = splitPathLines(pathsText.value);
  const existing = new Set(merged);
  let added = 0;
  for (const path of picked || []) {
    const value = String(path || '').trim();
    if (!value || existing.has(value)) continue
    existing.add(value);
    merged.push(value);
    added += 1;
  }
  if (!added) {
    notice.value = { type: 'info', text: '所选文件已在转码列表中' };
    return
  }
  pathsText.value = merged.join('\n');
  probed.value = [];
  errors.probe = '';
  notice.value = {
    type: 'success',
    text: `已从媒体库筛选结果添加 ${added} 个视频到转码列表（当前共 ${merged.length} 条）；`
      + '可点击“加入转码队列”开始转码。',
  };
}

function removeProbedPath(item) {
  const target = item?.path;
  if (!target) return
  probed.value = probed.value.filter(entry => entry.path !== target);
  pathsText.value = splitPathLines(pathsText.value).filter(path => path !== target).join('\n');
}

function clearPaths() {
  pathsText.value = '';
  probed.value = [];
  errors.probe = '';
}

async function addJobs() {
  const list = splitPathLines(pathsText.value);
  if (!list.length) {
    errors.create = '请先输入或选择视频文件';
    return
  }
  if (!providerEnabled.value) {
    errors.create = '插件尚未启用，请先到配置页启用插件';
    return
  }
  submitting.value = true;
  errors.create = '';
  notice.value = null;
  try {
    const body = await apiPost(`${basePath.value}/jobs/add`, {
      paths: list,
      options: { ...options },
    });
    if (!body) throw new Error('接口无返回')
    const skipped = asArray(body.skipped);
    if (body.success) {
      const skippedText = skipped.length
        ? `；跳过：${skipped.map(item => `${baseName(item.path)}（${item.message}）`).join('；')}`
        : '';
      notice.value = {
        type: skipped.length ? 'warning' : 'success',
        text: `${body.message || '已加入队列'}${skippedText}`,
      };
      pathsText.value = '';
      probed.value = [];
      errors.create = '';
    } else {
      const details = [body.message, ...skipped.map(item => `${baseName(item.path)}：${item.message}`)]
        .filter(Boolean)
        .join('；');
      errors.create = details || '添加任务失败';
    }
    await loadJobs(true);
  } catch (error) {
    errors.create = errorMessage(error, '添加任务失败');
  } finally {
    submitting.value = false;
  }
}

// ---------------------------------------------------------------- 队列多选 / 自定义确认弹窗
function pruneSelectedJobs(validIds) {
  if (!selectedJobIds.value.length) return
  const valid = validIds instanceof Set ? validIds : new Set(validIds);
  const next = selectedJobIds.value.filter(id => valid.has(id));
  if (next.length !== selectedJobIds.value.length) selectedJobIds.value = next;
}

function toggleJobSelection(jobId, selected) {
  if (!jobId) return
  const has = selectedSet.value.has(jobId);
  if (selected && !has) selectedJobIds.value = [...selectedJobIds.value, jobId];
  else if (!selected && has) selectedJobIds.value = selectedJobIds.value.filter(id => id !== jobId);
}

function removeSelectedJobId(jobId) {
  if (!selectedSet.value.has(jobId)) return
  selectedJobIds.value = selectedJobIds.value.filter(id => id !== jobId);
}

// 当前页表头复选框：只增删当前页的选中状态，保留其它页已选项
function togglePageSelection(selected) {
  const pageIds = pagedJobs.value.map(job => job.id).filter(Boolean);
  if (!pageIds.length) return
  if (selected) {
    const existing = new Set(selectedJobIds.value);
    const additions = pageIds.filter(id => !existing.has(id));
    if (additions.length) selectedJobIds.value = [...selectedJobIds.value, ...additions];
  } else {
    const pageSet = new Set(pageIds);
    selectedJobIds.value = selectedJobIds.value.filter(id => !pageSet.has(id));
  }
}

function clearJobSelection() {
  selectedJobIds.value = [];
}

function openConfirmDialog(config, action) {
  confirmDialog.title = config.title || '确认操作';
  confirmDialog.message = config.message || '';
  confirmDialog.items = asArray(config.items).filter(Boolean);
  confirmDialog.warnings = asArray(config.warnings).filter(Boolean);
  confirmDialog.confirmText = config.confirmText || '确定';
  confirmDialog.confirmColor = config.confirmColor || 'error';
  confirmDialog.loading = false;
  confirmDialog.error = '';
  pendingConfirmAction = action || null;
  confirmDialog.open = true;
}

function closeConfirmDialog() {
  if (confirmDialog.loading) return
  confirmDialog.open = false;
  confirmDialog.error = '';
  pendingConfirmAction = null;
}

async function submitConfirmDialog() {
  if (!confirmDialog.open || confirmDialog.loading) return
  confirmDialog.loading = true;
  confirmDialog.error = '';
  const action = pendingConfirmAction;
  try {
    if (action) await action();
    confirmDialog.open = false;
    pendingConfirmAction = null;
  } catch (error) {
    // 失败时保持弹窗打开，并在弹窗内展示错误
    confirmDialog.error = errorMessage(error, '操作失败');
  } finally {
    confirmDialog.loading = false;
  }
}

// ---------------------------------------------------------------- 行操作
async function performSingleJobAction(kind, job, fallbackMessage) {
  actionJobId.value = job.id;
  notice.value = null;
  errors.action = '';
  try {
    const body = await apiPost(`${basePath.value}/job/${kind}`, { job_id: job.id });
    if (!body || body.success === false) throw new Error(body?.message || fallbackMessage || '操作失败')
    notice.value = { type: 'success', text: body.message || fallbackMessage || '操作成功' };
    removeSelectedJobId(job.id);
    await loadJobs(true);
  } finally {
    actionJobId.value = '';
  }
}

async function retryJob(job) {
  actionJobId.value = job.id;
  notice.value = null;
  errors.action = '';
  try {
    const body = await apiPost(`${basePath.value}/job/retry`, { job_id: job.id });
    if (!body || body.success === false) throw new Error(body?.message || '操作失败')
    notice.value = { type: 'success', text: body.message || '操作成功' };
    await loadJobs(true);
  } catch (error) {
    errors.action = errorMessage(error, '操作失败');
  } finally {
    actionJobId.value = '';
  }
}

function jobAction(kind, job) {
  if (!job?.id || actionJobId.value || confirmDialog.loading) return
  const displayName = jobDisplayName(job);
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
    }, () => performSingleJobAction('cancel', job, '已取消'));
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
    }, () => performSingleJobAction('remove', job, '已移除任务记录'));
    return
  }
  // 重试为非破坏性操作，保持直接执行
  retryJob(job);
}

// ---------------------------------------------------------------- 批量 / 全部操作
async function performBatchJobAction(path, payload, fallbackMessage) {
  notice.value = null;
  errors.action = '';
  const body = await apiPost(`${basePath.value}/${path}`, payload);
  if (!body || body.success === false) throw new Error(body?.message || fallbackMessage || '操作失败')
  notice.value = { type: 'success', text: body.message || fallbackMessage || '操作成功' };
  selectedJobIds.value = [];
  await loadJobs(true);
}

function requestCancelSelected() {
  const targets = selectedJobs.value;
  if (!targets.length || !selectedCancellableJobs.value.length) return
  const skippedCount = targets.length - selectedCancellableJobs.value.length;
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
  }, '已取消所选任务'));
}

function requestRemoveSelected() {
  const targets = selectedJobs.value;
  if (!targets.length || !selectedRemovableJobs.value.length) return
  const skippedCount = targets.length - selectedRemovableJobs.value.length;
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
  }, '已删除所选任务记录'));
}

function requestCancelAll() {
  if (!canCancelAll.value) return
  const targets = cancellableJobs.value;
  const cancellableCount = targets.length
    || (asNumber(summary.queued, 0) + asNumber(summary.running, 0));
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
  }, () => performBatchJobAction('jobs/cancel', { all: true }, '已取消全部任务'));
}

function requestRemoveAll() {
  if (!canRemoveAll.value) return
  const targets = nonRunningJobs.value;
  const runningCount = jobs.value.filter(job => job.status === 'running').length;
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
  }, () => performBatchJobAction('jobs/remove', { all: true }, '已删除全部任务记录'));
}

function requestClearFinished() {
  const targets = finishedJobs.value;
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
    notice.value = null;
    errors.action = '';
    const body = await apiPost(`${basePath.value}/jobs/clear`, {});
    if (!body || body.success === false) throw new Error(body?.message || '清理失败')
    notice.value = { type: 'success', text: body.message || '已清理历史任务' };
    await loadJobs(true);
  });
}

function resetOptions() {
  Object.assign(options, defaults);
  notice.value = { type: 'success', text: '已恢复插件默认参数' };
}

function jobWarnings(job) {
  return asArray(job?.warnings).filter(Boolean)
}

function jobStatusColor(job) {
  return statusColor(job?.status)
}

function closeNotice() {
  notice.value = null;
}

// ---------------------------------------------------------------- 选项联动
watch(() => options.container, value => {
  if (value !== 'mp4') return
  if (options.codec === 'vp9') options.codec = 'hevc';
  if (options.audio_codec === 'flac') options.audio_codec = 'aac';
});

watch(() => options.codec, value => {
  if (value === 'vp9' && options.container === 'mp4') options.container = 'mkv';
  if (!['hevc', 'av1'].includes(value) && options.pixel_format === '10bit') {
    options.pixel_format = '8bit';
  }
  if (options.quality_mode === 'crf') {
    const limits = { h264: [0, 51], hevc: [0, 51], av1: [0, 63], vp9: [0, 63] }[value] || [0, 63];
    if (options.quality < limits[0] || options.quality > limits[1]) {
      options.quality = { h264: 21, hevc: 23, av1: 30, vp9: 32 }[value] || 23;
    }
  }
});

watch(() => options.quality_mode, value => {
  if (value === 'crf' && options.quality > 63) options.quality = 23;
  if (value === 'bitrate' && options.quality < 100) options.quality = 4000;
});

watch(() => options.audio_codec, value => {
  if (value === 'flac' && options.container === 'mp4') options.audio_codec = 'aac';
});

watch(() => options.acceleration, value => {
  if (value === 'nvenc' && options.codec === 'vp9') options.codec = 'hevc';
});

watch(() => options.resolution, value => {
  if (value === 'custom' && !Number(options.custom_width)) options.custom_width = 1280;
});

watch(() => options.fps, value => {
  if (value === 'custom' && !options.fps_custom) options.fps_custom = '23.976';
});

// 自动刷新/清理历史后任务数减少时，当前页码越界要自动收敛到最后一页
watch(jobsPageCount, count => {
  if (jobsPage.value > count) jobsPage.value = count;
});

// 切换每页条数后回到第一页
watch(jobsPerPageSize, () => {
  jobsPage.value = 1;
});

// ---------------------------------------------------------------- 生命周期
onMounted(() => {
  loadJobs();
  loadCapabilities();
  refreshTimer = setInterval(() => {
    if (autoRefresh.value) loadJobs(true);
  }, 2500);
});

onBeforeUnmount(() => {
  if (refreshTimer) clearInterval(refreshTimer);
  refreshTimer = null;
});

return (_ctx, _cache) => {
  const _component_VIcon = _resolveComponent("VIcon");
  const _component_VChip = _resolveComponent("VChip");
  const _component_VSpacer = _resolveComponent("VSpacer");
  const _component_VSwitch = _resolveComponent("VSwitch");
  const _component_VBtn = _resolveComponent("VBtn");
  const _component_VToolbar = _resolveComponent("VToolbar");
  const _component_VDivider = _resolveComponent("VDivider");
  const _component_VAlert = _resolveComponent("VAlert");
  const _component_VTab = _resolveComponent("VTab");
  const _component_VTabs = _resolveComponent("VTabs");
  const _component_VCardTitle = _resolveComponent("VCardTitle");
  const _component_VCardSubtitle = _resolveComponent("VCardSubtitle");
  const _component_VCardItem = _resolveComponent("VCardItem");
  const _component_VProgressLinear = _resolveComponent("VProgressLinear");
  const _component_VCol = _resolveComponent("VCol");
  const _component_VTooltip = _resolveComponent("VTooltip");
  const _component_VRow = _resolveComponent("VRow");
  const _component_VCardText = _resolveComponent("VCardText");
  const _component_VCard = _resolveComponent("VCard");
  const _component_VWindowItem = _resolveComponent("VWindowItem");
  const _component_VTextarea = _resolveComponent("VTextarea");
  const _component_VTable = _resolveComponent("VTable");
  const _component_VSelect = _resolveComponent("VSelect");
  const _component_VTextField = _resolveComponent("VTextField");
  const _component_VExpansionPanelTitle = _resolveComponent("VExpansionPanelTitle");
  const _component_VExpansionPanelText = _resolveComponent("VExpansionPanelText");
  const _component_VExpansionPanel = _resolveComponent("VExpansionPanel");
  const _component_VExpansionPanels = _resolveComponent("VExpansionPanels");
  const _component_VCheckbox = _resolveComponent("VCheckbox");
  const _component_VPagination = _resolveComponent("VPagination");
  const _component_VWindow = _resolveComponent("VWindow");

  return (_openBlock(), _createElementBlock("div", _hoisted_1, [
    _createVNode(_component_VToolbar, {
      density: "comfortable",
      color: "transparent",
      class: "vt-toolbar"
    }, {
      default: _withCtx(() => [
        _createVNode(_component_VIcon, {
          icon: "mdi-video-box",
          color: "primary",
          size: "28",
          class: "ms-3"
        }),
        _cache[42] || (_cache[42] = _createElementVNode("div", { class: "text-h6 ms-3" }, "视频转码", -1)),
        (capsLoaded.value)
          ? (_openBlock(), _createBlock(_component_VChip, {
              key: 0,
              size: "small",
              variant: "tonal",
              class: "ms-3",
              color: nvidiaAvailable.value ? 'success' : 'info'
            }, {
              default: _withCtx(() => [
                _createTextVNode(_toDisplayString(nvidiaAvailable.value ? `GPU 编码：${nvencCodecs.value.map(code => shortCodec(code)).join(' / ')}` : 'CPU 编码'), 1)
              ]),
              _: 1
            }, 8, ["color"]))
          : _createCommentVNode("", true),
        _createVNode(_component_VChip, {
          size: "small",
          variant: "tonal",
          color: "secondary",
          class: "ms-2"
        }, {
          default: _withCtx(() => [
            _createTextVNode(" ffmpeg " + _toDisplayString(ffmpegVersion.value), 1)
          ]),
          _: 1
        }),
        _createVNode(_component_VSpacer),
        _createVNode(_component_VSwitch, {
          modelValue: autoRefresh.value,
          "onUpdate:modelValue": _cache[0] || (_cache[0] = $event => ((autoRefresh).value = $event)),
          label: "自动刷新",
          density: "compact",
          "hide-details": "",
          class: "me-3"
        }, null, 8, ["modelValue"]),
        _createVNode(_component_VBtn, {
          variant: "text",
          "prepend-icon": "mdi-refresh",
          loading: refreshing.value || capsLoading.value,
          onClick: refreshAll
        }, {
          default: _withCtx(() => [...(_cache[40] || (_cache[40] = [
            _createTextVNode(" 刷新 ", -1)
          ]))]),
          _: 1
        }, 8, ["loading"]),
        (__props.showSwitch)
          ? (_openBlock(), _createBlock(_component_VBtn, {
              key: 1,
              variant: "text",
              "prepend-icon": "mdi-cog-outline",
              onClick: _cache[1] || (_cache[1] = $event => (emit('switch')))
            }, {
              default: _withCtx(() => [...(_cache[41] || (_cache[41] = [
                _createTextVNode(" 配置 ", -1)
              ]))]),
              _: 1
            }))
          : _createCommentVNode("", true),
        _createVNode(_component_VBtn, {
          icon: "mdi-close",
          variant: "text",
          "aria-label": "关闭",
          onClick: _cache[2] || (_cache[2] = $event => (emit('close')))
        })
      ]),
      _: 1
    }),
    _createVNode(_component_VDivider),
    _createElementVNode("div", _hoisted_2, [
      (notice.value)
        ? (_openBlock(), _createBlock(_component_VAlert, {
            key: 0,
            type: notice.value.type,
            variant: "tonal",
            density: "compact",
            closable: "",
            class: "mb-3",
            "onClick:close": closeNotice
          }, {
            default: _withCtx(() => [
              _createTextVNode(_toDisplayString(notice.value.text), 1)
            ]),
            _: 1
          }, 8, ["type"]))
        : _createCommentVNode("", true),
      (errors.action)
        ? (_openBlock(), _createBlock(_component_VAlert, {
            key: 1,
            type: "error",
            variant: "tonal",
            density: "compact",
            closable: "",
            class: "mb-3",
            "onClick:close": _cache[3] || (_cache[3] = $event => (errors.action = ''))
          }, {
            default: _withCtx(() => [
              _createTextVNode(_toDisplayString(errors.action), 1)
            ]),
            _: 1
          }))
        : _createCommentVNode("", true),
      (!providerEnabled.value)
        ? (_openBlock(), _createBlock(_component_VAlert, {
            key: 2,
            type: "warning",
            variant: "tonal",
            density: "compact",
            class: "mb-3"
          }, {
            default: _withCtx(() => [...(_cache[43] || (_cache[43] = [
              _createTextVNode(" 插件尚未启用：请到“配置”页启用并保存，然后刷新本页。 ", -1)
            ]))]),
            _: 1
          }))
        : _createCommentVNode("", true),
      _createVNode(_component_VTabs, {
        modelValue: activeTab.value,
        "onUpdate:modelValue": _cache[4] || (_cache[4] = $event => ((activeTab).value = $event)),
        color: "primary",
        density: "comfortable",
        "show-arrows": "",
        class: "vt-tabs"
      }, {
        default: _withCtx(() => [
          (_openBlock(), _createElementBlock(_Fragment, null, _renderList(TABS, (tab) => {
            return _createVNode(_component_VTab, {
              key: tab.value,
              value: tab.value,
              class: "text-none"
            }, {
              default: _withCtx(() => [
                _createVNode(_component_VIcon, {
                  icon: tab.icon,
                  size: "18",
                  class: "me-2"
                }, null, 8, ["icon"]),
                _createElementVNode("span", null, _toDisplayString(tab.title), 1),
                (tab.value === 'jobs' && summary.total)
                  ? (_openBlock(), _createBlock(_component_VChip, {
                      key: 0,
                      size: "x-small",
                      variant: "tonal",
                      color: "primary",
                      class: "ms-2"
                    }, {
                      default: _withCtx(() => [
                        _createTextVNode(_toDisplayString(summary.total) + " ", 1),
                        (summary.running)
                          ? (_openBlock(), _createElementBlock(_Fragment, { key: 0 }, [
                              _createTextVNode(" · 运行 " + _toDisplayString(summary.running), 1)
                            ], 64))
                          : _createCommentVNode("", true)
                      ]),
                      _: 1
                    }))
                  : _createCommentVNode("", true)
              ]),
              _: 2
            }, 1032, ["value"])
          }), 64))
        ]),
        _: 1
      }, 8, ["modelValue"]),
      _createVNode(_component_VDivider, { class: "mb-4" }),
      _createVNode(_component_VWindow, {
        modelValue: activeTab.value,
        "onUpdate:modelValue": _cache[36] || (_cache[36] = $event => ((activeTab).value = $event)),
        class: "vt-tab-window"
      }, {
        default: _withCtx(() => [
          _createVNode(_component_VWindowItem, { value: "environment" }, {
            default: _withCtx(() => [
              _createVNode(_component_VCard, {
                variant: "outlined",
                class: "vt-cap-card"
              }, {
                default: _withCtx(() => [
                  _createVNode(_component_VCardItem, null, {
                    prepend: _withCtx(() => [
                      _createVNode(_component_VIcon, {
                        icon: "mdi-expansion-card",
                        color: "primary"
                      })
                    ]),
                    append: _withCtx(() => [
                      _createVNode(_component_VBtn, {
                        variant: "tonal",
                        size: "small",
                        "prepend-icon": "mdi-radar",
                        loading: capsLoading.value,
                        disabled: capsLoading.value,
                        onClick: _cache[5] || (_cache[5] = $event => (loadCapabilities(true)))
                      }, {
                        default: _withCtx(() => [...(_cache[46] || (_cache[46] = [
                          _createTextVNode(" 重新检测 ", -1)
                        ]))]),
                        _: 1
                      }, 8, ["loading", "disabled"])
                    ]),
                    default: _withCtx(() => [
                      _createVNode(_component_VCardTitle, { class: "text-subtitle-1" }, {
                        default: _withCtx(() => [...(_cache[44] || (_cache[44] = [
                          _createTextVNode("运行环境与硬件加速", -1)
                        ]))]),
                        _: 1
                      }),
                      _createVNode(_component_VCardSubtitle, null, {
                        default: _withCtx(() => [...(_cache[45] || (_cache[45] = [
                          _createTextVNode(" ffmpeg / ffprobe 与 NVIDIA GPU 检测结果；插件以真实测试编码结果决定是否启用 NVENC。 ", -1)
                        ]))]),
                        _: 1
                      })
                    ]),
                    _: 1
                  }),
                  _createVNode(_component_VDivider),
                  _createVNode(_component_VCardText, null, {
                    default: _withCtx(() => [
                      (capsLoading.value)
                        ? (_openBlock(), _createBlock(_component_VProgressLinear, {
                            key: 0,
                            indeterminate: "",
                            color: "primary",
                            class: "mb-3"
                          }))
                        : _createCommentVNode("", true),
                      (errors.caps)
                        ? (_openBlock(), _createBlock(_component_VAlert, {
                            key: 1,
                            type: "warning",
                            variant: "tonal",
                            density: "compact",
                            class: "mb-3"
                          }, {
                            append: _withCtx(() => [
                              _createVNode(_component_VBtn, {
                                size: "small",
                                variant: "text",
                                onClick: _cache[6] || (_cache[6] = $event => (loadCapabilities(false)))
                              }, {
                                default: _withCtx(() => [...(_cache[47] || (_cache[47] = [
                                  _createTextVNode("重试", -1)
                                ]))]),
                                _: 1
                              })
                            ]),
                            default: _withCtx(() => [
                              _createTextVNode(_toDisplayString(errors.caps) + " ", 1)
                            ]),
                            _: 1
                          }))
                        : _createCommentVNode("", true),
                      _createVNode(_component_VRow, { dense: "" }, {
                        default: _withCtx(() => [
                          _createVNode(_component_VCol, {
                            cols: "12",
                            md: "6"
                          }, {
                            default: _withCtx(() => [
                              _createElementVNode("div", _hoisted_3, [
                                _cache[48] || (_cache[48] = _createElementVNode("span", { class: "vt-kv-label" }, "ffmpeg", -1)),
                                _createElementVNode("span", _hoisted_4, [
                                  _createElementVNode("code", null, _toDisplayString(ffmpegInfo.value.path || 'ffmpeg'), 1),
                                  _createVNode(_component_VChip, {
                                    size: "x-small",
                                    variant: "tonal",
                                    color: ffmpegInfo.value.available ? 'success' : 'error'
                                  }, {
                                    default: _withCtx(() => [
                                      _createTextVNode(_toDisplayString(ffmpegInfo.value.available ? ffmpegVersion.value : '不可用'), 1)
                                    ]),
                                    _: 1
                                  }, 8, ["color"])
                                ])
                              ]),
                              _createElementVNode("div", _hoisted_5, [
                                _cache[49] || (_cache[49] = _createElementVNode("span", { class: "vt-kv-label" }, "ffprobe", -1)),
                                _createElementVNode("span", _hoisted_6, [
                                  _createElementVNode("code", null, _toDisplayString(ffprobeInfo.value.path || 'ffprobe'), 1),
                                  _createVNode(_component_VChip, {
                                    size: "x-small",
                                    variant: "tonal",
                                    color: ffprobeInfo.value.available ? 'success' : 'error'
                                  }, {
                                    default: _withCtx(() => [
                                      _createTextVNode(_toDisplayString(ffprobeInfo.value.available ? ffprobeVersion.value : '不可用'), 1)
                                    ]),
                                    _: 1
                                  }, 8, ["color"])
                                ])
                              ]),
                              _createElementVNode("div", _hoisted_7, [
                                _cache[50] || (_cache[50] = _createElementVNode("span", { class: "vt-kv-label" }, "硬件解码", -1)),
                                _createElementVNode("span", _hoisted_8, [
                                  _createVNode(_component_VChip, {
                                    size: "x-small",
                                    variant: "tonal",
                                    color: (caps.value.hwaccels || []).includes('cuda') ? 'success' : 'info'
                                  }, {
                                    default: _withCtx(() => [
                                      _createTextVNode(_toDisplayString((caps.value.hwaccels || []).includes('cuda') ? 'NVDEC 可用' : 'CPU 解码'), 1)
                                    ]),
                                    _: 1
                                  }, 8, ["color"])
                                ])
                              ]),
                              _createElementVNode("div", _hoisted_9, [
                                _cache[51] || (_cache[51] = _createElementVNode("span", { class: "vt-kv-label" }, "检测时间", -1)),
                                _createElementVNode("span", _hoisted_10, _toDisplayString(detectedAt.value ? _unref(formatTime)(detectedAt.value) : '-'), 1)
                              ])
                            ]),
                            _: 1
                          }),
                          _createVNode(_component_VCol, {
                            cols: "12",
                            md: "6"
                          }, {
                            default: _withCtx(() => [
                              _createElementVNode("div", _hoisted_11, [
                                _cache[52] || (_cache[52] = _createElementVNode("span", { class: "vt-kv-label" }, "NVIDIA GPU", -1)),
                                _createElementVNode("span", _hoisted_12, [
                                  (gpuDevices.value.length)
                                    ? (_openBlock(), _createElementBlock(_Fragment, { key: 0 }, [
                                        _createElementVNode("strong", null, _toDisplayString(gpuName.value), 1),
                                        (gpuDevices.value[0]?.driver)
                                          ? (_openBlock(), _createElementBlock("span", _hoisted_13, " · 驱动 " + _toDisplayString(gpuDevices.value[0].driver), 1))
                                          : _createCommentVNode("", true),
                                        (gpuDevices.value[0]?.memory)
                                          ? (_openBlock(), _createElementBlock("span", _hoisted_14, " · " + _toDisplayString(gpuDevices.value[0].memory), 1))
                                          : _createCommentVNode("", true)
                                      ], 64))
                                    : (_openBlock(), _createElementBlock("span", _hoisted_15, _toDisplayString(gpuName.value), 1))
                                ])
                              ]),
                              _createElementVNode("div", _hoisted_16, [
                                _cache[53] || (_cache[53] = _createElementVNode("span", { class: "vt-kv-label" }, "NVENC 编码", -1)),
                                _createElementVNode("span", _hoisted_17, [
                                  (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(nvencChips.value, (item) => {
                                    return (_openBlock(), _createBlock(_component_VTooltip, {
                                      key: item.codec,
                                      location: "top"
                                    }, {
                                      activator: _withCtx(({ props: tooltipProps }) => [
                                        _createVNode(_component_VChip, _mergeProps({ ref_for: true }, tooltipProps, {
                                          size: "x-small",
                                          variant: "tonal",
                                          color: item.available ? 'success' : 'default'
                                        }), {
                                          default: _withCtx(() => [
                                            _createTextVNode(_toDisplayString(item.label) + _toDisplayString(item.available ? (item.tenBit ? ' 8/10-bit' : ' 8-bit') : ' 不可用'), 1)
                                          ]),
                                          _: 2
                                        }, 1040, ["color"])
                                      ]),
                                      default: _withCtx(() => [
                                        _createTextVNode(" " + _toDisplayString(item.reason), 1)
                                      ]),
                                      _: 2
                                    }, 1024))
                                  }), 128))
                                ])
                              ]),
                              _createElementVNode("div", _hoisted_18, [
                                _cache[54] || (_cache[54] = _createElementVNode("span", { class: "vt-kv-label" }, "CPU 编码", -1)),
                                _createElementVNode("span", _hoisted_19, [
                                  (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(cpuChips.value, (item) => {
                                    return (_openBlock(), _createBlock(_component_VChip, {
                                      key: item.codec,
                                      size: "x-small",
                                      variant: "tonal",
                                      color: item.available ? 'info' : 'default'
                                    }, {
                                      default: _withCtx(() => [
                                        _createTextVNode(_toDisplayString(item.codec) + " · " + _toDisplayString(item.encoder), 1)
                                      ]),
                                      _: 2
                                    }, 1032, ["color"]))
                                  }), 128))
                                ])
                              ])
                            ]),
                            _: 1
                          })
                        ]),
                        _: 1
                      }),
                      (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(capWarnings.value, (warning, index) => {
                        return (_openBlock(), _createBlock(_component_VAlert, {
                          key: `warn-${index}`,
                          type: "warning",
                          variant: "tonal",
                          density: "compact",
                          class: "mt-2",
                          text: warning
                        }, null, 8, ["text"]))
                      }), 128)),
                      (capNotes.value.length)
                        ? (_openBlock(), _createElementBlock("div", _hoisted_20, [
                            _createVNode(_component_VIcon, {
                              icon: "mdi-information-outline",
                              size: "16",
                              class: "me-1"
                            }),
                            (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(capNotes.value, (note, index) => {
                              return (_openBlock(), _createElementBlock("span", {
                                key: `note-${index}`,
                                class: "vt-note-item"
                              }, _toDisplayString(note), 1))
                            }), 128))
                          ]))
                        : _createCommentVNode("", true)
                    ]),
                    _: 1
                  })
                ]),
                _: 1
              })
            ]),
            _: 1
          }),
          _createVNode(_component_VWindowItem, { value: "create" }, {
            default: _withCtx(() => [
              _createVNode(_component_VCard, { variant: "outlined" }, {
                default: _withCtx(() => [
                  _createVNode(_component_VCardItem, null, {
                    prepend: _withCtx(() => [
                      _createVNode(_component_VIcon, {
                        icon: "mdi-filmstrip-box-multiple",
                        color: "primary"
                      })
                    ]),
                    default: _withCtx(() => [
                      _createVNode(_component_VCardTitle, { class: "text-subtitle-1" }, {
                        default: _withCtx(() => [...(_cache[55] || (_cache[55] = [
                          _createTextVNode("新建转码任务", -1)
                        ]))]),
                        _: 1
                      }),
                      _createVNode(_component_VCardSubtitle, null, {
                        default: _withCtx(() => [
                          _createTextVNode(" 选择视频文件或文件夹，设置目标编码/分辨率/帧率后加入后台队列。文件夹会递归展开其中的视频。 也可从媒体库按分辨率/码率筛选后批量加入。当前已输入 " + _toDisplayString(sourceCount.value) + " 条路径。 ", 1)
                        ]),
                        _: 1
                      })
                    ]),
                    _: 1
                  }),
                  _createVNode(_component_VDivider),
                  _createVNode(_component_VCardText, null, {
                    default: _withCtx(() => [
                      _createVNode(_component_VTextarea, {
                        modelValue: pathsText.value,
                        "onUpdate:modelValue": _cache[7] || (_cache[7] = $event => ((pathsText).value = $event)),
                        label: "视频文件/文件夹绝对路径（每行一个）",
                        placeholder: "/medias/Movies/示例 (2024)\n/medias/TV/示例剧/Season 01",
                        rows: "3",
                        "auto-grow": "",
                        "hide-details": "",
                        class: "mb-2"
                      }, null, 8, ["modelValue"]),
                      _createElementVNode("div", _hoisted_21, [
                        _createVNode(_component_VBtn, {
                          "prepend-icon": "mdi-folder-open-outline",
                          variant: "tonal",
                          onClick: _cache[8] || (_cache[8] = $event => (pickerOpen.value = true))
                        }, {
                          default: _withCtx(() => [...(_cache[56] || (_cache[56] = [
                            _createTextVNode(" 选择视频/文件夹 ", -1)
                          ]))]),
                          _: 1
                        }),
                        _createVNode(_component_VBtn, {
                          "prepend-icon": "mdi-database-search-outline",
                          variant: "tonal",
                          onClick: _cache[9] || (_cache[9] = $event => (scanOpen.value = true))
                        }, {
                          default: _withCtx(() => [...(_cache[57] || (_cache[57] = [
                            _createTextVNode(" 媒体库筛选 ", -1)
                          ]))]),
                          _: 1
                        }),
                        _createVNode(_component_VBtn, {
                          "prepend-icon": "mdi-magnify-scan",
                          variant: "tonal",
                          loading: probeLoading.value,
                          disabled: !paths.value.length || probeLoading.value,
                          onClick: probePaths
                        }, {
                          default: _withCtx(() => [...(_cache[58] || (_cache[58] = [
                            _createTextVNode(" 解析信息 / 预览方案 ", -1)
                          ]))]),
                          _: 1
                        }, 8, ["loading", "disabled"]),
                        _createVNode(_component_VBtn, {
                          variant: "text",
                          "prepend-icon": "mdi-eraser",
                          disabled: !paths.value.length && !probed.value.length,
                          onClick: clearPaths
                        }, {
                          default: _withCtx(() => [...(_cache[59] || (_cache[59] = [
                            _createTextVNode(" 清空 ", -1)
                          ]))]),
                          _: 1
                        }, 8, ["disabled"]),
                        _createVNode(_component_VSpacer),
                        _cache[60] || (_cache[60] = _createElementVNode("span", { class: "text-caption text-medium-emphasis" }, " 支持视频文件或文件夹（递归处理其中的视频）；路径必须位于插件“允许的根目录”内 ", -1))
                      ]),
                      (errors.probe)
                        ? (_openBlock(), _createBlock(_component_VAlert, {
                            key: 0,
                            type: "warning",
                            variant: "tonal",
                            density: "compact",
                            class: "mt-2"
                          }, {
                            default: _withCtx(() => [
                              _createTextVNode(_toDisplayString(errors.probe), 1)
                            ]),
                            _: 1
                          }))
                        : _createCommentVNode("", true),
                      (probed.value.length)
                        ? (_openBlock(), _createElementBlock("div", _hoisted_22, [
                            _createVNode(_component_VTable, {
                              density: "compact",
                              hover: "",
                              class: "vt-probe-table"
                            }, {
                              default: _withCtx(() => [
                                _cache[63] || (_cache[63] = _createElementVNode("thead", null, [
                                  _createElementVNode("tr", null, [
                                    _createElementVNode("th", { class: "text-start" }, "文件"),
                                    _createElementVNode("th", { class: "text-start" }, "源信息"),
                                    _createElementVNode("th", { class: "text-start" }, "预计方案"),
                                    _createElementVNode("th", { class: "text-start" }, "输出"),
                                    _createElementVNode("th", {
                                      class: "text-start",
                                      style: {"width":"64px"}
                                    }, "操作")
                                  ])
                                ], -1)),
                                _createElementVNode("tbody", null, [
                                  (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(probed.value, (item) => {
                                    return (_openBlock(), _createElementBlock("tr", {
                                      key: item.path
                                    }, [
                                      _createElementVNode("td", _hoisted_23, [
                                        _createElementVNode("div", _hoisted_24, _toDisplayString(_unref(baseName)(item.path)), 1),
                                        _createElementVNode("div", _hoisted_25, _toDisplayString(item.path), 1)
                                      ]),
                                      _createElementVNode("td", null, [
                                        (item.ok && item.media)
                                          ? (_openBlock(), _createElementBlock(_Fragment, { key: 0 }, [
                                              _createElementVNode("div", _hoisted_26, _toDisplayString(item.media.video?.resolution || '-') + " · " + _toDisplayString(item.media.video?.codec || '-') + " · " + _toDisplayString(item.media.video?.fps_text || '-') + " fps · " + _toDisplayString(item.media.video?.bit_depth || '-') + "-bit ", 1),
                                              _createElementVNode("div", _hoisted_27, [
                                                _createTextVNode(_toDisplayString(item.media.duration_text) + " · " + _toDisplayString(item.media.size_text) + " ", 1),
                                                (item.media.hdr)
                                                  ? (_openBlock(), _createBlock(_component_VChip, {
                                                      key: 0,
                                                      size: "x-small",
                                                      color: "warning",
                                                      variant: "tonal",
                                                      class: "ms-1"
                                                    }, {
                                                      default: _withCtx(() => [...(_cache[61] || (_cache[61] = [
                                                        _createTextVNode("HDR", -1)
                                                      ]))]),
                                                      _: 1
                                                    }))
                                                  : _createCommentVNode("", true),
                                                (item.media.dolby_vision)
                                                  ? (_openBlock(), _createBlock(_component_VChip, {
                                                      key: 1,
                                                      size: "x-small",
                                                      color: "warning",
                                                      variant: "tonal",
                                                      class: "ms-1"
                                                    }, {
                                                      default: _withCtx(() => [...(_cache[62] || (_cache[62] = [
                                                        _createTextVNode("DV", -1)
                                                      ]))]),
                                                      _: 1
                                                    }))
                                                  : _createCommentVNode("", true)
                                              ]),
                                              (item.media.warnings?.length)
                                                ? (_openBlock(), _createElementBlock("div", _hoisted_28, _toDisplayString(item.media.warnings.join('；')), 1))
                                                : _createCommentVNode("", true)
                                            ], 64))
                                          : (_openBlock(), _createElementBlock("span", _hoisted_29, _toDisplayString(item.message), 1))
                                      ]),
                                      _createElementVNode("td", null, [
                                        (item.ok)
                                          ? (_openBlock(), _createElementBlock(_Fragment, { key: 0 }, [
                                              (item.plan_error)
                                                ? (_openBlock(), _createElementBlock("div", _hoisted_30, _toDisplayString(item.plan_error), 1))
                                                : (_openBlock(), _createElementBlock(_Fragment, { key: 1 }, [
                                                    _createElementVNode("div", _hoisted_31, _toDisplayString(item.plan?.summary || '-'), 1),
                                                    (item.plan?.fallback_reason)
                                                      ? (_openBlock(), _createElementBlock("div", _hoisted_32, _toDisplayString(item.plan.fallback_reason), 1))
                                                      : _createCommentVNode("", true)
                                                  ], 64))
                                            ], 64))
                                          : (_openBlock(), _createElementBlock("span", _hoisted_33, "-"))
                                      ]),
                                      _createElementVNode("td", _hoisted_34, [
                                        (item.dest)
                                          ? (_openBlock(), _createElementBlock("div", _hoisted_35, _toDisplayString(item.dest), 1))
                                          : _createCommentVNode("", true),
                                        (item.dest_error)
                                          ? (_openBlock(), _createElementBlock("div", _hoisted_36, _toDisplayString(item.dest_error), 1))
                                          : _createCommentVNode("", true),
                                        (!item.dest)
                                          ? (_openBlock(), _createElementBlock("span", _hoisted_37, "-"))
                                          : _createCommentVNode("", true)
                                      ]),
                                      _createElementVNode("td", null, [
                                        _createVNode(_component_VBtn, {
                                          icon: "mdi-close",
                                          size: "x-small",
                                          variant: "text",
                                          title: "移除",
                                          onClick: $event => (removeProbedPath(item))
                                        }, null, 8, ["onClick"])
                                      ])
                                    ]))
                                  }), 128))
                                ])
                              ]),
                              _: 1
                            })
                          ]))
                        : _createCommentVNode("", true),
                      _createVNode(_component_VDivider, { class: "my-4" }),
                      _cache[70] || (_cache[70] = _createElementVNode("div", { class: "vt-section-title" }, "输出参数", -1)),
                      _createVNode(_component_VRow, { dense: "" }, {
                        default: _withCtx(() => [
                          _createVNode(_component_VCol, {
                            cols: "12",
                            sm: "6",
                            md: "2"
                          }, {
                            default: _withCtx(() => [
                              _createVNode(_component_VSelect, {
                                modelValue: options.container,
                                "onUpdate:modelValue": _cache[10] || (_cache[10] = $event => ((options.container) = $event)),
                                items: CONTAINER_OPTIONS,
                                label: "容器",
                                density: "compact",
                                "hide-details": ""
                              }, null, 8, ["modelValue"])
                            ]),
                            _: 1
                          }),
                          _createVNode(_component_VCol, {
                            cols: "12",
                            sm: "6",
                            md: "4"
                          }, {
                            default: _withCtx(() => [
                              _createVNode(_component_VSelect, {
                                modelValue: options.video_mode,
                                "onUpdate:modelValue": _cache[11] || (_cache[11] = $event => ((options.video_mode) = $event)),
                                items: VIDEO_MODE_OPTIONS,
                                label: "视频处理",
                                density: "compact",
                                "hide-details": ""
                              }, null, 8, ["modelValue"])
                            ]),
                            _: 1
                          }),
                          (!copyVideo.value)
                            ? (_openBlock(), _createBlock(_component_VCol, {
                                key: 0,
                                cols: "12",
                                sm: "6",
                                md: "3"
                              }, {
                                default: _withCtx(() => [
                                  _createVNode(_component_VSelect, {
                                    modelValue: options.codec,
                                    "onUpdate:modelValue": _cache[12] || (_cache[12] = $event => ((options.codec) = $event)),
                                    items: codecItems.value,
                                    label: "视频编码",
                                    density: "compact",
                                    "hide-details": ""
                                  }, null, 8, ["modelValue", "items"])
                                ]),
                                _: 1
                              }))
                            : _createCommentVNode("", true),
                          (!copyVideo.value)
                            ? (_openBlock(), _createBlock(_component_VCol, {
                                key: 1,
                                cols: "12",
                                sm: "6",
                                md: "3"
                              }, {
                                default: _withCtx(() => [
                                  _createVNode(_component_VSelect, {
                                    modelValue: options.quality_mode,
                                    "onUpdate:modelValue": _cache[13] || (_cache[13] = $event => ((options.quality_mode) = $event)),
                                    items: QUALITY_MODE_OPTIONS,
                                    label: "质量模式",
                                    density: "compact",
                                    "hide-details": ""
                                  }, null, 8, ["modelValue"])
                                ]),
                                _: 1
                              }))
                            : _createCommentVNode("", true)
                        ]),
                        _: 1
                      }),
                      (!copyVideo.value)
                        ? (_openBlock(), _createElementBlock(_Fragment, { key: 2 }, [
                            _createVNode(_component_VRow, {
                              dense: "",
                              class: "mt-1"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VCol, {
                                  cols: "6",
                                  sm: "3",
                                  md: "2"
                                }, {
                                  default: _withCtx(() => [
                                    _createVNode(_component_VTextField, {
                                      modelValue: options.quality,
                                      "onUpdate:modelValue": _cache[14] || (_cache[14] = $event => ((options.quality) = $event)),
                                      modelModifiers: { number: true },
                                      label: qualityLabel.value,
                                      type: "number",
                                      density: "compact",
                                      "hide-details": "",
                                      hint: qualityHint.value
                                    }, null, 8, ["modelValue", "label", "hint"])
                                  ]),
                                  _: 1
                                }),
                                _createVNode(_component_VCol, {
                                  cols: "12",
                                  sm: "6",
                                  md: "2"
                                }, {
                                  default: _withCtx(() => [
                                    _createVNode(_component_VSelect, {
                                      modelValue: options.preset,
                                      "onUpdate:modelValue": _cache[15] || (_cache[15] = $event => ((options.preset) = $event)),
                                      items: PRESET_OPTIONS,
                                      label: "速度预设",
                                      density: "compact",
                                      "hide-details": ""
                                    }, null, 8, ["modelValue"])
                                  ]),
                                  _: 1
                                }),
                                _createVNode(_component_VCol, {
                                  cols: "12",
                                  sm: "6",
                                  md: "3"
                                }, {
                                  default: _withCtx(() => [
                                    _createVNode(_component_VSelect, {
                                      modelValue: options.resolution,
                                      "onUpdate:modelValue": _cache[16] || (_cache[16] = $event => ((options.resolution) = $event)),
                                      items: RESOLUTION_OPTIONS,
                                      label: "分辨率",
                                      density: "compact",
                                      "hide-details": ""
                                    }, null, 8, ["modelValue"])
                                  ]),
                                  _: 1
                                }),
                                (selectedResolutionNeedsWidth.value)
                                  ? (_openBlock(), _createBlock(_component_VCol, {
                                      key: 0,
                                      cols: "12",
                                      sm: "6",
                                      md: "2"
                                    }, {
                                      default: _withCtx(() => [
                                        _createVNode(_component_VTextField, {
                                          modelValue: options.custom_width,
                                          "onUpdate:modelValue": _cache[17] || (_cache[17] = $event => ((options.custom_width) = $event)),
                                          modelModifiers: { number: true },
                                          label: "自定义宽度（px）",
                                          type: "number",
                                          density: "compact",
                                          "hide-details": "",
                                          min: "320",
                                          max: "7680"
                                        }, null, 8, ["modelValue"])
                                      ]),
                                      _: 1
                                    }))
                                  : _createCommentVNode("", true),
                                _createVNode(_component_VCol, {
                                  cols: "12",
                                  sm: "6",
                                  md: "3"
                                }, {
                                  default: _withCtx(() => [
                                    _createVNode(_component_VSelect, {
                                      modelValue: options.fps,
                                      "onUpdate:modelValue": _cache[18] || (_cache[18] = $event => ((options.fps) = $event)),
                                      items: FPS_OPTIONS,
                                      label: "目标帧率",
                                      density: "compact",
                                      "hide-details": ""
                                    }, null, 8, ["modelValue"])
                                  ]),
                                  _: 1
                                })
                              ]),
                              _: 1
                            }),
                            _createVNode(_component_VRow, {
                              dense: "",
                              class: "mt-1"
                            }, {
                              default: _withCtx(() => [
                                (selectedFpsNeedsCustom.value)
                                  ? (_openBlock(), _createBlock(_component_VCol, {
                                      key: 0,
                                      cols: "12",
                                      sm: "6",
                                      md: "2"
                                    }, {
                                      default: _withCtx(() => [
                                        _createVNode(_component_VTextField, {
                                          modelValue: options.fps_custom,
                                          "onUpdate:modelValue": _cache[19] || (_cache[19] = $event => ((options.fps_custom) = $event)),
                                          label: "自定义帧率",
                                          placeholder: "23.976 或 24000/1001",
                                          density: "compact",
                                          "hide-details": ""
                                        }, null, 8, ["modelValue"])
                                      ]),
                                      _: 1
                                    }))
                                  : _createCommentVNode("", true),
                                _createVNode(_component_VCol, {
                                  cols: "12",
                                  sm: "6",
                                  md: "3"
                                }, {
                                  default: _withCtx(() => [
                                    _createVNode(_component_VSelect, {
                                      modelValue: options.pixel_format,
                                      "onUpdate:modelValue": _cache[20] || (_cache[20] = $event => ((options.pixel_format) = $event)),
                                      items: PIXEL_FORMAT_OPTIONS,
                                      label: "像素位深",
                                      density: "compact",
                                      "hide-details": ""
                                    }, null, 8, ["modelValue"])
                                  ]),
                                  _: 1
                                }),
                                _createVNode(_component_VCol, {
                                  cols: "12",
                                  sm: "6",
                                  md: "3"
                                }, {
                                  default: _withCtx(() => [
                                    _createVNode(_component_VSelect, {
                                      modelValue: options.hdr,
                                      "onUpdate:modelValue": _cache[21] || (_cache[21] = $event => ((options.hdr) = $event)),
                                      items: HDR_OPTIONS,
                                      label: "HDR 处理",
                                      density: "compact",
                                      "hide-details": ""
                                    }, null, 8, ["modelValue"])
                                  ]),
                                  _: 1
                                })
                              ]),
                              _: 1
                            })
                          ], 64))
                        : _createCommentVNode("", true),
                      (copyVideo.value)
                        ? (_openBlock(), _createBlock(_component_VAlert, {
                            key: 3,
                            type: "info",
                            variant: "tonal",
                            density: "compact",
                            class: "mt-3"
                          }, {
                            default: _withCtx(() => [
                              _createElementVNode("div", _hoisted_38, [
                                _createVNode(_component_VIcon, {
                                  icon: "mdi-content-copy",
                                  size: "18",
                                  class: "me-1"
                                }),
                                _cache[64] || (_cache[64] = _createTextVNode(" 已选择复制原视频流：视频不重新编码，分辨率/帧率/位深/HDR/编码器等设置不会生效；音频、字幕与容器仍按下方设置处理。 ", -1))
                              ])
                            ]),
                            _: 1
                          }))
                        : _createCommentVNode("", true),
                      _createVNode(_component_VRow, {
                        dense: "",
                        class: "mt-1"
                      }, {
                        default: _withCtx(() => [
                          _createVNode(_component_VCol, {
                            cols: "12",
                            sm: "6",
                            md: "2"
                          }, {
                            default: _withCtx(() => [
                              _createVNode(_component_VSelect, {
                                modelValue: options.audio_codec,
                                "onUpdate:modelValue": _cache[22] || (_cache[22] = $event => ((options.audio_codec) = $event)),
                                items: AUDIO_CODEC_OPTIONS,
                                label: "音频编码",
                                density: "compact",
                                "hide-details": ""
                              }, null, 8, ["modelValue"])
                            ]),
                            _: 1
                          }),
                          _createVNode(_component_VCol, {
                            cols: "6",
                            sm: "3",
                            md: "2"
                          }, {
                            default: _withCtx(() => [
                              _createVNode(_component_VTextField, {
                                modelValue: options.audio_bitrate,
                                "onUpdate:modelValue": _cache[23] || (_cache[23] = $event => ((options.audio_bitrate) = $event)),
                                modelModifiers: { number: true },
                                label: "音频码率（kbps）",
                                type: "number",
                                density: "compact",
                                "hide-details": "",
                                min: "32",
                                max: "640"
                              }, null, 8, ["modelValue"])
                            ]),
                            _: 1
                          }),
                          _createVNode(_component_VCol, {
                            cols: "6",
                            sm: "3",
                            md: "2"
                          }, {
                            default: _withCtx(() => [
                              _createVNode(_component_VSelect, {
                                modelValue: options.audio_streams,
                                "onUpdate:modelValue": _cache[24] || (_cache[24] = $event => ((options.audio_streams) = $event)),
                                items: AUDIO_STREAM_OPTIONS,
                                label: "音轨",
                                density: "compact",
                                "hide-details": ""
                              }, null, 8, ["modelValue"])
                            ]),
                            _: 1
                          }),
                          _createVNode(_component_VCol, {
                            cols: "12",
                            sm: "6",
                            md: "3"
                          }, {
                            default: _withCtx(() => [
                              _createVNode(_component_VSelect, {
                                modelValue: options.subtitle_mode,
                                "onUpdate:modelValue": _cache[25] || (_cache[25] = $event => ((options.subtitle_mode) = $event)),
                                items: SUBTITLE_OPTIONS,
                                label: "字幕",
                                density: "compact",
                                "hide-details": ""
                              }, null, 8, ["modelValue"])
                            ]),
                            _: 1
                          })
                        ]),
                        _: 1
                      }),
                      _createVNode(_component_VExpansionPanels, {
                        variant: "accordion",
                        class: "mt-3"
                      }, {
                        default: _withCtx(() => [
                          _createVNode(_component_VExpansionPanel, null, {
                            default: _withCtx(() => [
                              _createVNode(_component_VExpansionPanelTitle, null, {
                                default: _withCtx(() => [
                                  _createVNode(_component_VIcon, {
                                    icon: "mdi-tune",
                                    size: "18",
                                    class: "me-2"
                                  }),
                                  _createTextVNode(" 高级选项：" + _toDisplayString(copyVideo.value ? '输出位置 / 安全开关' : '加速策略 / 输出位置 / 安全开关'), 1)
                                ]),
                                _: 1
                              }),
                              _createVNode(_component_VExpansionPanelText, null, {
                                default: _withCtx(() => [
                                  _createVNode(_component_VRow, { dense: "" }, {
                                    default: _withCtx(() => [
                                      (!copyVideo.value)
                                        ? (_openBlock(), _createBlock(_component_VCol, {
                                            key: 0,
                                            cols: "12",
                                            sm: "6",
                                            md: "3"
                                          }, {
                                            default: _withCtx(() => [
                                              _createVNode(_component_VSelect, {
                                                modelValue: options.acceleration,
                                                "onUpdate:modelValue": _cache[26] || (_cache[26] = $event => ((options.acceleration) = $event)),
                                                items: ACCELERATION_OPTIONS,
                                                label: "加速策略",
                                                density: "compact",
                                                "hide-details": ""
                                              }, null, 8, ["modelValue"])
                                            ]),
                                            _: 1
                                          }))
                                        : _createCommentVNode("", true),
                                      (!copyVideo.value)
                                        ? (_openBlock(), _createBlock(_component_VCol, {
                                            key: 1,
                                            cols: "12",
                                            sm: "6",
                                            md: "3"
                                          }, {
                                            default: _withCtx(() => [
                                              _createVNode(_component_VSelect, {
                                                modelValue: options.hw_decode,
                                                "onUpdate:modelValue": _cache[27] || (_cache[27] = $event => ((options.hw_decode) = $event)),
                                                items: HW_DECODE_OPTIONS,
                                                label: "硬件解码",
                                                density: "compact",
                                                "hide-details": ""
                                              }, null, 8, ["modelValue"])
                                            ]),
                                            _: 1
                                          }))
                                        : _createCommentVNode("", true),
                                      _createVNode(_component_VCol, {
                                        cols: "12",
                                        sm: "6",
                                        md: "3"
                                      }, {
                                        default: _withCtx(() => [
                                          _createVNode(_component_VSelect, {
                                            modelValue: options.output_mode,
                                            "onUpdate:modelValue": _cache[28] || (_cache[28] = $event => ((options.output_mode) = $event)),
                                            items: OUTPUT_MODE_OPTIONS,
                                            label: "输出位置",
                                            density: "compact",
                                            "hide-details": ""
                                          }, null, 8, ["modelValue"])
                                        ]),
                                        _: 1
                                      }),
                                      _createVNode(_component_VCol, {
                                        cols: "12",
                                        sm: "6",
                                        md: "3"
                                      }, {
                                        default: _withCtx(() => [
                                          _createVNode(_component_VTextField, {
                                            modelValue: options.filename_suffix,
                                            "onUpdate:modelValue": _cache[29] || (_cache[29] = $event => ((options.filename_suffix) = $event)),
                                            label: "文件名后缀",
                                            placeholder: "留空（原地替换，不追加后缀）",
                                            hint: "默认留空：同目录输出并开启“成功后删除源文件”时原地替换源文件；需保留源文件可填写 .transcoded",
                                            "persistent-hint": "",
                                            density: "compact"
                                          }, null, 8, ["modelValue"])
                                        ]),
                                        _: 1
                                      })
                                    ]),
                                    _: 1
                                  }),
                                  _createVNode(_component_VRow, {
                                    dense: "",
                                    class: "mt-1"
                                  }, {
                                    default: _withCtx(() => [
                                      (options.output_mode === 'directory')
                                        ? (_openBlock(), _createBlock(_component_VCol, {
                                            key: 0,
                                            cols: "12",
                                            md: "6"
                                          }, {
                                            default: _withCtx(() => [
                                              _createVNode(_component_VTextField, {
                                                modelValue: options.output_dir,
                                                "onUpdate:modelValue": _cache[30] || (_cache[30] = $event => ((options.output_dir) = $event)),
                                                label: "输出目录（绝对路径）",
                                                placeholder: "/medias/Transcoded",
                                                density: "compact",
                                                "hide-details": ""
                                              }, null, 8, ["modelValue"])
                                            ]),
                                            _: 1
                                          }))
                                        : _createCommentVNode("", true),
                                      _createVNode(_component_VCol, {
                                        cols: "12",
                                        sm: "6",
                                        md: "3"
                                      }, {
                                        default: _withCtx(() => [
                                          _createVNode(_component_VSwitch, {
                                            modelValue: options.overwrite_existing,
                                            "onUpdate:modelValue": _cache[31] || (_cache[31] = $event => ((options.overwrite_existing) = $event)),
                                            label: "覆盖同名输出",
                                            density: "compact",
                                            "hide-details": "",
                                            color: "warning"
                                          }, null, 8, ["modelValue"])
                                        ]),
                                        _: 1
                                      }),
                                      _createVNode(_component_VCol, {
                                        cols: "12",
                                        sm: "6",
                                        md: "3"
                                      }, {
                                        default: _withCtx(() => [
                                          _createVNode(_component_VSwitch, {
                                            modelValue: options.remove_source,
                                            "onUpdate:modelValue": _cache[32] || (_cache[32] = $event => ((options.remove_source) = $event)),
                                            label: "成功后删除源文件",
                                            density: "compact",
                                            "hide-details": "",
                                            color: "warning"
                                          }, null, 8, ["modelValue"])
                                        ]),
                                        _: 1
                                      })
                                    ]),
                                    _: 1
                                  }),
                                  (options.remove_source)
                                    ? (_openBlock(), _createBlock(_component_VAlert, {
                                        key: 0,
                                        type: "warning",
                                        variant: "tonal",
                                        density: "compact",
                                        class: "mt-2",
                                        text: inplaceReplace.value
                        ? '当前为默认的原地替换模式（文件名后缀留空 + 成功后删除源文件）：输出先写入临时文件，ffprobe 校验通过后原地替换源文件（文件名不变）；失败或取消会保留原片。'
                        : '将在输出文件通过 ffprobe 校验后删除源文件；此操作不可恢复，请确认已备份原片。'
                                      }, null, 8, ["text"]))
                                    : _createCommentVNode("", true),
                                  (suffixEmpty.value && !options.remove_source && options.output_mode === 'sibling')
                                    ? (_openBlock(), _createBlock(_component_VAlert, {
                                        key: 1,
                                        type: "warning",
                                        variant: "tonal",
                                        density: "compact",
                                        class: "mt-2",
                                        text: "同目录输出时文件名后缀不能为空。如需保持文件名不变，请开启“成功后删除源文件”以原地替换源文件。"
                                      }))
                                    : _createCommentVNode("", true)
                                ]),
                                _: 1
                              })
                            ]),
                            _: 1
                          })
                        ]),
                        _: 1
                      }),
                      _createVNode(_component_VAlert, {
                        type: "info",
                        variant: "tonal",
                        density: "compact",
                        class: "mt-3"
                      }, {
                        default: _withCtx(() => [
                          _createElementVNode("div", _hoisted_39, [
                            _createVNode(_component_VIcon, {
                              icon: "mdi-lightning-bolt-outline",
                              size: "18",
                              class: "me-1"
                            }),
                            _createTextVNode(" " + _toDisplayString(planHint.value), 1)
                          ]),
                          _cache[65] || (_cache[65] = _createElementVNode("div", { class: "text-caption mt-1" }, " 解析结果仅作预览；加入队列时插件会按当前参数重新校验并使用最新的硬件能力。 ", -1))
                        ]),
                        _: 1
                      }),
                      (inplaceReplace.value)
                        ? (_openBlock(), _createBlock(_component_VAlert, {
                            key: 4,
                            type: "warning",
                            variant: "tonal",
                            density: "compact",
                            class: "mt-3",
                            "data-testid": "inplace-default-warning"
                          }, {
                            default: _withCtx(() => [
                              _createElementVNode("div", _hoisted_40, [
                                _createVNode(_component_VIcon, {
                                  icon: "mdi-alert-outline",
                                  size: "18",
                                  class: "me-1"
                                }),
                                _cache[66] || (_cache[66] = _createElementVNode("span", null, " 默认原地替换：任务成功后会用转码输出替换源文件（先写临时文件并通过 ffprobe 校验，失败或取消保留原片）； 如需保留原片，请在“高级选项”中填写文件名后缀或关闭“成功后删除源文件”。 ", -1))
                              ])
                            ]),
                            _: 1
                          }))
                        : _createCommentVNode("", true),
                      (!providerEnabled.value)
                        ? (_openBlock(), _createBlock(_component_VAlert, {
                            key: 5,
                            type: "warning",
                            variant: "tonal",
                            density: "compact",
                            class: "mt-3"
                          }, {
                            default: _withCtx(() => [
                              _createElementVNode("div", _hoisted_41, [
                                _cache[68] || (_cache[68] = _createElementVNode("span", null, "插件尚未启用，无法加入转码队列。请先到配置页打开“启用插件”并保存。", -1)),
                                _createVNode(_component_VBtn, {
                                  size: "small",
                                  variant: "text",
                                  "prepend-icon": "mdi-cog-outline",
                                  onClick: _cache[33] || (_cache[33] = $event => (emit('switch')))
                                }, {
                                  default: _withCtx(() => [...(_cache[67] || (_cache[67] = [
                                    _createTextVNode(" 去配置页 ", -1)
                                  ]))]),
                                  _: 1
                                })
                              ])
                            ]),
                            _: 1
                          }))
                        : _createCommentVNode("", true),
                      _createElementVNode("div", _hoisted_42, [
                        _createVNode(_component_VBtn, {
                          variant: "text",
                          "prepend-icon": "mdi-restore",
                          onClick: resetOptions
                        }, {
                          default: _withCtx(() => [...(_cache[69] || (_cache[69] = [
                            _createTextVNode("恢复默认参数", -1)
                          ]))]),
                          _: 1
                        }),
                        _createVNode(_component_VSpacer),
                        _createVNode(_component_VBtn, {
                          color: "primary",
                          size: "large",
                          "prepend-icon": "mdi-play",
                          loading: submitting.value,
                          disabled: !canSubmit.value,
                          onClick: addJobs
                        }, {
                          default: _withCtx(() => [
                            _createTextVNode(_toDisplayString(providerEnabled.value ? `加入转码队列（${sourceCount.value}）` : '插件未启用'), 1)
                          ]),
                          _: 1
                        }, 8, ["loading", "disabled"])
                      ]),
                      (errors.create)
                        ? (_openBlock(), _createBlock(_component_VAlert, {
                            key: 6,
                            type: "error",
                            variant: "tonal",
                            density: "compact",
                            class: "mt-2"
                          }, {
                            default: _withCtx(() => [
                              _createTextVNode(_toDisplayString(errors.create), 1)
                            ]),
                            _: 1
                          }))
                        : _createCommentVNode("", true)
                    ]),
                    _: 1
                  })
                ]),
                _: 1
              })
            ]),
            _: 1
          }),
          _createVNode(_component_VWindowItem, { value: "jobs" }, {
            default: _withCtx(() => [
              _createVNode(_component_VCard, { variant: "outlined" }, {
                default: _withCtx(() => [
                  _createVNode(_component_VCardItem, null, {
                    prepend: _withCtx(() => [
                      _createVNode(_component_VIcon, {
                        icon: "mdi-progress-clock",
                        color: "primary"
                      })
                    ]),
                    append: _withCtx(() => [
                      _createElementVNode("div", _hoisted_43, [
                        _createVNode(_component_VChip, {
                          size: "small",
                          color: "info",
                          variant: "tonal"
                        }, {
                          default: _withCtx(() => [
                            _createTextVNode("等待 " + _toDisplayString(summary.queued), 1)
                          ]),
                          _: 1
                        }),
                        _createVNode(_component_VChip, {
                          size: "small",
                          color: "primary",
                          variant: "tonal"
                        }, {
                          default: _withCtx(() => [
                            _createTextVNode("运行 " + _toDisplayString(summary.running), 1)
                          ]),
                          _: 1
                        }),
                        _createVNode(_component_VChip, {
                          size: "small",
                          color: "success",
                          variant: "tonal"
                        }, {
                          default: _withCtx(() => [
                            _createTextVNode("完成 " + _toDisplayString(summary.completed), 1)
                          ]),
                          _: 1
                        }),
                        _createVNode(_component_VChip, {
                          size: "small",
                          color: "error",
                          variant: "tonal"
                        }, {
                          default: _withCtx(() => [
                            _createTextVNode("失败 " + _toDisplayString(summary.failed), 1)
                          ]),
                          _: 1
                        }),
                        _createVNode(_component_VBtn, {
                          variant: "text",
                          size: "small",
                          "prepend-icon": "mdi-broom",
                          class: "vt-clear-history",
                          "data-testid": "clear-history",
                          disabled: !finishedJobs.value.length,
                          onClick: requestClearFinished
                        }, {
                          default: _withCtx(() => [...(_cache[72] || (_cache[72] = [
                            _createTextVNode(" 清理历史 ", -1)
                          ]))]),
                          _: 1
                        }, 8, ["disabled"])
                      ])
                    ]),
                    default: _withCtx(() => [
                      _createVNode(_component_VCardTitle, { class: "text-subtitle-1" }, {
                        default: _withCtx(() => [...(_cache[71] || (_cache[71] = [
                          _createTextVNode("任务队列", -1)
                        ]))]),
                        _: 1
                      }),
                      _createVNode(_component_VCardSubtitle, null, {
                        default: _withCtx(() => [
                          _createTextVNode(" 运行中 " + _toDisplayString(queue.active) + " / " + _toDisplayString(queue.concurrency) + "；共 " + _toDisplayString(summary.total) + " 条记录 ", 1)
                        ]),
                        _: 1
                      })
                    ]),
                    _: 1
                  }),
                  _createVNode(_component_VDivider),
                  _createVNode(_component_VCardText, { class: "pa-0" }, {
                    default: _withCtx(() => [
                      _createElementVNode("div", _hoisted_44, [
                        _createVNode(_component_VBtn, {
                          size: "small",
                          variant: "tonal",
                          color: "warning",
                          "prepend-icon": "mdi-cancel",
                          class: "vt-batch-cancel",
                          "data-testid": "batch-cancel",
                          disabled: !canCancelSelected.value,
                          onClick: requestCancelSelected
                        }, {
                          default: _withCtx(() => [
                            _createTextVNode(" 取消所选（" + _toDisplayString(selectedCount.value) + "） ", 1)
                          ]),
                          _: 1
                        }, 8, ["disabled"]),
                        _createVNode(_component_VBtn, {
                          size: "small",
                          variant: "tonal",
                          color: "error",
                          "prepend-icon": "mdi-delete-sweep-outline",
                          class: "vt-batch-remove",
                          "data-testid": "batch-remove",
                          disabled: !canRemoveSelected.value,
                          onClick: requestRemoveSelected
                        }, {
                          default: _withCtx(() => [
                            _createTextVNode(" 删除所选（" + _toDisplayString(selectedCount.value) + "） ", 1)
                          ]),
                          _: 1
                        }, 8, ["disabled"]),
                        _createVNode(_component_VDivider, {
                          vertical: "",
                          class: "vt-queue-actions-divider"
                        }),
                        _createVNode(_component_VBtn, {
                          size: "small",
                          variant: "tonal",
                          color: "warning",
                          "prepend-icon": "mdi-stop-circle-outline",
                          class: "vt-cancel-all",
                          "data-testid": "cancel-all",
                          disabled: !canCancelAll.value,
                          onClick: requestCancelAll
                        }, {
                          default: _withCtx(() => [...(_cache[73] || (_cache[73] = [
                            _createTextVNode(" 取消全部 ", -1)
                          ]))]),
                          _: 1
                        }, 8, ["disabled"]),
                        _createVNode(_component_VBtn, {
                          size: "small",
                          variant: "tonal",
                          color: "error",
                          "prepend-icon": "mdi-delete-alert-outline",
                          class: "vt-remove-all",
                          "data-testid": "remove-all",
                          disabled: !canRemoveAll.value,
                          onClick: requestRemoveAll
                        }, {
                          default: _withCtx(() => [...(_cache[74] || (_cache[74] = [
                            _createTextVNode(" 删除全部 ", -1)
                          ]))]),
                          _: 1
                        }, 8, ["disabled"]),
                        _createVNode(_component_VBtn, {
                          size: "small",
                          variant: "text",
                          "prepend-icon": "mdi-close-box-multiple-outline",
                          class: "vt-clear-selection",
                          "data-testid": "clear-selection",
                          disabled: !hasSelection.value,
                          onClick: clearJobSelection
                        }, {
                          default: _withCtx(() => [...(_cache[75] || (_cache[75] = [
                            _createTextVNode(" 清除选择 ", -1)
                          ]))]),
                          _: 1
                        }, 8, ["disabled"]),
                        _createElementVNode("span", _hoisted_45, _toDisplayString(selectedCount.value ? `已选 ${selectedCount.value} 个任务` : '勾选任务后可批量操作'), 1)
                      ]),
                      (errors.jobs)
                        ? (_openBlock(), _createBlock(_component_VAlert, {
                            key: 0,
                            type: "warning",
                            variant: "tonal",
                            density: "compact",
                            class: "ma-3"
                          }, {
                            default: _withCtx(() => [
                              _createTextVNode(_toDisplayString(errors.jobs), 1)
                            ]),
                            _: 1
                          }))
                        : _createCommentVNode("", true),
                      (!jobs.value.length)
                        ? (_openBlock(), _createElementBlock("div", _hoisted_46, [
                            _createVNode(_component_VIcon, {
                              icon: "mdi-playlist-plus",
                              size: "36",
                              class: "text-medium-emphasis"
                            }),
                            _cache[76] || (_cache[76] = _createElementVNode("div", { class: "text-body-2 text-medium-emphasis mt-2" }, "暂无转码任务。选择文件并加入队列后，进度会显示在这里。", -1))
                          ]))
                        : (_openBlock(), _createElementBlock("div", _hoisted_47, [
                            _createVNode(_component_VTable, {
                              density: "compact",
                              hover: "",
                              class: "vt-jobs-table"
                            }, {
                              default: _withCtx(() => [
                                _createElementVNode("thead", null, [
                                  _createElementVNode("tr", null, [
                                    _createElementVNode("th", _hoisted_48, [
                                      _createVNode(_component_VCheckbox, {
                                        "model-value": pageAllSelected.value,
                                        indeterminate: pageSomeSelected.value,
                                        density: "compact",
                                        "hide-details": "",
                                        "aria-label": "选择当前页任务",
                                        class: "vt-select-page",
                                        "data-testid": "select-page",
                                        "onUpdate:modelValue": togglePageSelection
                                      }, null, 8, ["model-value", "indeterminate"])
                                    ]),
                                    _cache[77] || (_cache[77] = _createElementVNode("th", { class: "text-start" }, "文件", -1)),
                                    _cache[78] || (_cache[78] = _createElementVNode("th", {
                                      class: "text-start",
                                      style: {"width":"200px"}
                                    }, "状态 / 进度", -1)),
                                    _cache[79] || (_cache[79] = _createElementVNode("th", {
                                      class: "text-start",
                                      style: {"width":"180px"}
                                    }, "编码方案", -1)),
                                    _cache[80] || (_cache[80] = _createElementVNode("th", {
                                      class: "text-start",
                                      style: {"width":"150px"}
                                    }, "大小", -1)),
                                    _cache[81] || (_cache[81] = _createElementVNode("th", {
                                      class: "text-start",
                                      style: {"width":"150px"}
                                    }, "时间", -1)),
                                    _cache[82] || (_cache[82] = _createElementVNode("th", {
                                      class: "text-start",
                                      style: {"width":"150px"}
                                    }, "操作", -1))
                                  ])
                                ]),
                                _createElementVNode("tbody", null, [
                                  (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(pagedJobs.value, (job) => {
                                    return (_openBlock(), _createElementBlock("tr", {
                                      key: job.id,
                                      class: "vt-job-row",
                                      "data-job-id": job.id
                                    }, [
                                      _createElementVNode("td", _hoisted_50, [
                                        _createVNode(_component_VCheckbox, {
                                          "model-value": selectedSet.value.has(job.id),
                                          density: "compact",
                                          "hide-details": "",
                                          "aria-label": `选择 ${_unref(baseName)(job.source)}`,
                                          class: "vt-job-select",
                                          "data-job-id": job.id,
                                          "onUpdate:modelValue": value => toggleJobSelection(job.id, value)
                                        }, null, 8, ["model-value", "aria-label", "data-job-id", "onUpdate:modelValue"])
                                      ]),
                                      _createElementVNode("td", _hoisted_51, [
                                        _createElementVNode("div", _hoisted_52, _toDisplayString(_unref(baseName)(job.source)), 1),
                                        _createElementVNode("div", _hoisted_53, _toDisplayString(job.source), 1),
                                        (job.dest)
                                          ? (_openBlock(), _createElementBlock("div", _hoisted_54, "→ " + _toDisplayString(job.dest), 1))
                                          : _createCommentVNode("", true),
                                        (job.error)
                                          ? (_openBlock(), _createElementBlock("div", _hoisted_55, _toDisplayString(job.error), 1))
                                          : _createCommentVNode("", true),
                                        (jobWarnings(job).length)
                                          ? (_openBlock(), _createBlock(_component_VTooltip, {
                                              key: 2,
                                              location: "bottom"
                                            }, {
                                              activator: _withCtx(({ props: tooltipProps }) => [
                                                _createVNode(_component_VChip, _mergeProps({ ref_for: true }, tooltipProps, {
                                                  size: "x-small",
                                                  variant: "tonal",
                                                  color: "warning",
                                                  class: "mt-1",
                                                  "prepend-icon": "mdi-alert-outline"
                                                }), {
                                                  default: _withCtx(() => [
                                                    _createTextVNode(_toDisplayString(jobWarnings(job).length) + " 条警告 ", 1)
                                                  ]),
                                                  _: 2
                                                }, 1040)
                                              ]),
                                              default: _withCtx(() => [
                                                _createElementVNode("div", _hoisted_56, [
                                                  (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(jobWarnings(job), (warning, index) => {
                                                    return (_openBlock(), _createElementBlock("div", { key: index }, "• " + _toDisplayString(warning), 1))
                                                  }), 128))
                                                ])
                                              ]),
                                              _: 2
                                            }, 1024))
                                          : _createCommentVNode("", true)
                                      ]),
                                      _createElementVNode("td", null, [
                                        _createVNode(_component_VChip, {
                                          size: "small",
                                          variant: "tonal",
                                          color: jobStatusColor(job)
                                        }, {
                                          default: _withCtx(() => [
                                            _createTextVNode(_toDisplayString(job.status_text || job.status), 1)
                                          ]),
                                          _: 2
                                        }, 1032, ["color"]),
                                        _createVNode(_component_VProgressLinear, {
                                          "model-value": job.progress || 0,
                                          color: jobStatusColor(job),
                                          height: "6",
                                          rounded: "",
                                          class: "mt-2"
                                        }, null, 8, ["model-value", "color"]),
                                        _createElementVNode("div", _hoisted_57, [
                                          _createTextVNode(_toDisplayString(_unref(formatPercent)(job.progress)) + " ", 1),
                                          (job.status === 'running')
                                            ? (_openBlock(), _createElementBlock("span", _hoisted_58, [
                                                (job.speed)
                                                  ? (_openBlock(), _createElementBlock("span", _hoisted_59, " · " + _toDisplayString(job.speed.toFixed(2)) + "x", 1))
                                                  : _createCommentVNode("", true),
                                                (job.fps)
                                                  ? (_openBlock(), _createElementBlock("span", _hoisted_60, " · " + _toDisplayString(job.fps.toFixed(1)) + " fps", 1))
                                                  : _createCommentVNode("", true),
                                                (job.eta_seconds)
                                                  ? (_openBlock(), _createElementBlock("span", _hoisted_61, " · 剩余 " + _toDisplayString(_unref(formatEta)(job.eta_seconds)), 1))
                                                  : _createCommentVNode("", true)
                                              ]))
                                            : _createCommentVNode("", true)
                                        ])
                                      ]),
                                      _createElementVNode("td", null, [
                                        _createElementVNode("div", _hoisted_62, _toDisplayString(job.encoder_label || job.encoder || '-'), 1),
                                        _createElementVNode("div", _hoisted_63, _toDisplayString(job.hw_decode_label || '-') + " · " + _toDisplayString(job.bit_depth || '-') + "-bit ", 1),
                                        (job.attempt > 1)
                                          ? (_openBlock(), _createElementBlock("div", _hoisted_64, " 第 " + _toDisplayString(job.attempt) + " 次尝试 ", 1))
                                          : _createCommentVNode("", true)
                                      ]),
                                      _createElementVNode("td", _hoisted_65, [
                                        _createElementVNode("div", null, _toDisplayString(job.source_size_text || _unref(formatSize)(job.source_size)), 1),
                                        (job.output_size)
                                          ? (_openBlock(), _createElementBlock("div", _hoisted_66, " → " + _toDisplayString(job.output_size_text || _unref(formatSize)(job.output_size)), 1))
                                          : _createCommentVNode("", true)
                                      ]),
                                      _createElementVNode("td", _hoisted_67, [
                                        _createElementVNode("div", null, _toDisplayString(_unref(formatTime)(job.created_at)), 1),
                                        (job.elapsed)
                                          ? (_openBlock(), _createElementBlock("div", _hoisted_68, "耗时 " + _toDisplayString(_unref(formatDuration)(job.elapsed)), 1))
                                          : _createCommentVNode("", true)
                                      ]),
                                      _createElementVNode("td", null, [
                                        _createElementVNode("div", _hoisted_69, [
                                          (['queued', 'running'].includes(job.status))
                                            ? (_openBlock(), _createBlock(_component_VBtn, {
                                                key: 0,
                                                size: "x-small",
                                                variant: "tonal",
                                                color: "warning",
                                                class: "vt-row-cancel",
                                                "data-job-id": job.id,
                                                loading: actionJobId.value === job.id,
                                                onClick: $event => (jobAction('cancel', job))
                                              }, {
                                                default: _withCtx(() => [...(_cache[83] || (_cache[83] = [
                                                  _createTextVNode(" 取消 ", -1)
                                                ]))]),
                                                _: 1
                                              }, 8, ["data-job-id", "loading", "onClick"]))
                                            : _createCommentVNode("", true),
                                          (['failed', 'cancelled', 'completed'].includes(job.status))
                                            ? (_openBlock(), _createBlock(_component_VBtn, {
                                                key: 1,
                                                size: "x-small",
                                                variant: "tonal",
                                                color: "primary",
                                                class: "vt-row-retry",
                                                "data-job-id": job.id,
                                                loading: actionJobId.value === job.id,
                                                onClick: $event => (jobAction('retry', job))
                                              }, {
                                                default: _withCtx(() => [...(_cache[84] || (_cache[84] = [
                                                  _createTextVNode(" 重试 ", -1)
                                                ]))]),
                                                _: 1
                                              }, 8, ["data-job-id", "loading", "onClick"]))
                                            : _createCommentVNode("", true),
                                          (job.status !== 'running')
                                            ? (_openBlock(), _createBlock(_component_VBtn, {
                                                key: 2,
                                                size: "x-small",
                                                variant: "text",
                                                color: "error",
                                                class: "vt-row-remove",
                                                "data-job-id": job.id,
                                                loading: actionJobId.value === job.id,
                                                onClick: $event => (jobAction('remove', job))
                                              }, {
                                                default: _withCtx(() => [...(_cache[85] || (_cache[85] = [
                                                  _createTextVNode(" 移除 ", -1)
                                                ]))]),
                                                _: 1
                                              }, 8, ["data-job-id", "loading", "onClick"]))
                                            : _createCommentVNode("", true)
                                        ])
                                      ])
                                    ], 8, _hoisted_49))
                                  }), 128))
                                ])
                              ]),
                              _: 1
                            })
                          ])),
                      (jobs.value.length)
                        ? (_openBlock(), _createElementBlock("div", _hoisted_70, [
                            _createElementVNode("span", _hoisted_71, " 第 " + _toDisplayString(jobsPageStart.value) + "-" + _toDisplayString(jobsPageEnd.value) + " 条 / 共 " + _toDisplayString(jobs.value.length) + " 条 ", 1),
                            _createVNode(_component_VSpacer),
                            _createVNode(_component_VSelect, {
                              modelValue: jobsPerPage.value,
                              "onUpdate:modelValue": _cache[34] || (_cache[34] = $event => ((jobsPerPage).value = $event)),
                              items: PAGE_SIZE_OPTIONS,
                              label: "每页条数",
                              density: "compact",
                              "hide-details": "",
                              class: "vt-page-size"
                            }, null, 8, ["modelValue"]),
                            _createVNode(_component_VPagination, {
                              modelValue: jobsPage.value,
                              "onUpdate:modelValue": _cache[35] || (_cache[35] = $event => ((jobsPage).value = $event)),
                              length: jobsPageCount.value,
                              "total-visible": 7,
                              density: "compact",
                              class: "vt-queue-pagination"
                            }, null, 8, ["modelValue", "length"])
                          ]))
                        : _createCommentVNode("", true)
                    ]),
                    _: 1
                  })
                ]),
                _: 1
              })
            ]),
            _: 1
          })
        ]),
        _: 1
      }, 8, ["modelValue"]),
      _cache[86] || (_cache[86] = _createElementVNode("div", { class: "text-caption text-medium-emphasis vt-footer" }, " 提示：NVENC 只负责“编码”，源编码不支持 NVDEC 时插件会自动用 CPU 解码；显卡不支持的编码会自动回退 CPU。 ", -1))
    ]),
    _createVNode(FilePickerDialog, {
      modelValue: pickerOpen.value,
      "onUpdate:modelValue": _cache[37] || (_cache[37] = $event => ((pickerOpen).value = $event)),
      api: __props.api,
      "initial-path": pickerInitialPath.value,
      onConfirm: appendPickedPaths
    }, null, 8, ["modelValue", "api", "initial-path"]),
    _createVNode(ScanDialog, {
      modelValue: scanOpen.value,
      "onUpdate:modelValue": _cache[38] || (_cache[38] = $event => ((scanOpen).value = $event)),
      api: __props.api,
      "plugin-id": __props.pluginId,
      onAdd: appendScannedPaths
    }, null, 8, ["modelValue", "api", "plugin-id"]),
    _createVNode(ConfirmDialog, {
      "model-value": confirmDialog.open,
      title: confirmDialog.title,
      message: confirmDialog.message,
      items: confirmDialog.items,
      warnings: confirmDialog.warnings,
      "confirm-text": confirmDialog.confirmText,
      "confirm-color": confirmDialog.confirmColor,
      loading: confirmDialog.loading,
      error: confirmDialog.error,
      "onUpdate:modelValue": _cache[39] || (_cache[39] = value => { if (!value) closeConfirmDialog(); }),
      onCancel: closeConfirmDialog,
      onConfirm: submitConfirmDialog
    }, null, 8, ["model-value", "title", "message", "items", "warnings", "confirm-text", "confirm-color", "loading", "error"])
  ]))
}
}

};
const Page = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-3c8e1f7c"]]);

export { Page as default };
