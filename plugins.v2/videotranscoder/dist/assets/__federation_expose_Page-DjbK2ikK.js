import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc, i as isVideoFile, p as parentPath, f as formatSize, a as formatTime, u as unwrapResponse, e as errorMessage, j as joinPath, b as baseName, c as asObject, d as asArray, g as asNumber, s as splitPathLines, h as formatPercent, k as formatEta, l as formatDuration, m as statusColor } from './_plugin-vue_export-helper-BKzAKDZw.js';

const {createTextVNode:_createTextVNode$1,resolveComponent:_resolveComponent$1,withCtx:_withCtx$1,createVNode:_createVNode$1,unref:_unref$1,createElementVNode:_createElementVNode$1,renderList:_renderList$1,Fragment:_Fragment$1,openBlock:_openBlock$1,createElementBlock:_createElementBlock$1,toDisplayString:_toDisplayString$1,createBlock:_createBlock$1,createCommentVNode:_createCommentVNode$1,withKeys:_withKeys,withModifiers:_withModifiers} = await importShared('vue');


const _hoisted_1$1 = { class: "vt-picker-nav" };
const _hoisted_2$1 = { class: "vt-picker-crumbs" };
const _hoisted_3$1 = { class: "vt-picker-filters" };
const _hoisted_4$1 = {
  key: 1,
  class: "vt-picker-empty text-medium-emphasis"
};
const _hoisted_5$1 = ["onClick"];
const _hoisted_6$1 = { class: "text-body-2" };
const _hoisted_7$1 = { class: "text-body-2" };
const _hoisted_8$1 = { class: "text-body-2" };
const _hoisted_9$1 = { class: "text-body-2" };

const {computed: computed$1,onMounted: onMounted$1,ref: ref$1,watch: watch$1} = await importShared('vue');

/**
 * 文件管理器风格的选择弹窗：
 * 通过 /storage/list 浏览服务端目录，可勾选视频文件或整个文件夹后回填到任务路径。
 * 选择文件夹时由后端递归展开其中的视频文件；也可以直接添加当前文件夹。
 */

const _sfc_main$1 = {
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

const storages = ref$1([{ title: '本地存储', value: 'local', icon: 'mdi-harddisk' }]);
const activeStorage = ref$1(props.storage || 'local');
const cwd = ref$1('/');
const cwdInput = ref$1('/');
const entries = ref$1([]);
const loading = ref$1(false);
const error = ref$1('');
const selected = ref$1([]);
const keyword = ref$1('');
const videoOnly = ref$1(true);
const isSmall = ref$1(false);

const visibleEntries = computed$1(() => {
  const text = keyword.value.trim().toLowerCase();
  return entries.value.filter(item => {
    if (!item || !item.name) return false
    const isDir = item.type === 'dir';
    if (!isDir && videoOnly.value && !isVideoFile(item.name)) return false
    if (text && !item.name.toLowerCase().includes(text)) return false
    return true
  })
});

const crumbs = computed$1(() => {
  const segments = String(cwd.value || '/').split('/').filter(Boolean);
  const list = [{ title: '根目录', path: '/' }];
  let current = '';
  for (const segment of segments) {
    current += `/${segment}`;
    list.push({ title: segment, path: current });
  }
  return list
});

const selectedCount = computed$1(() => selected.value.length);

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

watch$1(() => props.modelValue, opened => {
  if (!opened) return
  selected.value = [];
  keyword.value = '';
  updateSmallScreen();
  activeStorage.value = props.storage || 'local';
  loadStorages();
  openAt(props.initialPath);
});

onMounted$1(updateSmallScreen);

return (_ctx, _cache) => {
  const _component_VToolbarTitle = _resolveComponent$1("VToolbarTitle");
  const _component_VSpacer = _resolveComponent$1("VSpacer");
  const _component_VBtn = _resolveComponent$1("VBtn");
  const _component_VToolbar = _resolveComponent$1("VToolbar");
  const _component_VSelect = _resolveComponent$1("VSelect");
  const _component_VIcon = _resolveComponent$1("VIcon");
  const _component_VTextField = _resolveComponent$1("VTextField");
  const _component_VSwitch = _resolveComponent$1("VSwitch");
  const _component_VAlert = _resolveComponent$1("VAlert");
  const _component_VCardText = _resolveComponent$1("VCardText");
  const _component_VDivider = _resolveComponent$1("VDivider");
  const _component_VProgressLinear = _resolveComponent$1("VProgressLinear");
  const _component_VCheckbox = _resolveComponent$1("VCheckbox");
  const _component_VChip = _resolveComponent$1("VChip");
  const _component_VTable = _resolveComponent$1("VTable");
  const _component_VCardActions = _resolveComponent$1("VCardActions");
  const _component_VCard = _resolveComponent$1("VCard");
  const _component_VDialog = _resolveComponent$1("VDialog");

  return (_openBlock$1(), _createBlock$1(_component_VDialog, {
    "model-value": __props.modelValue,
    fullscreen: isSmall.value,
    "max-width": "72rem",
    scrollable: "",
    "onUpdate:modelValue": _cache[7] || (_cache[7] = value => emit('update:modelValue', value))
  }, {
    default: _withCtx$1(() => [
      _createVNode$1(_component_VCard, { class: "vt-file-picker" }, {
        default: _withCtx$1(() => [
          _createVNode$1(_component_VToolbar, {
            color: "primary",
            density: "comfortable"
          }, {
            default: _withCtx$1(() => [
              _createVNode$1(_component_VToolbarTitle, null, {
                default: _withCtx$1(() => [...(_cache[8] || (_cache[8] = [
                  _createTextVNode$1("选择视频文件或文件夹", -1)
                ]))]),
                _: 1
              }),
              _createVNode$1(_component_VSpacer),
              _createVNode$1(_component_VBtn, {
                icon: "mdi-close",
                variant: "text",
                onClick: close
              })
            ]),
            _: 1
          }),
          _createVNode$1(_component_VCardText, { class: "vt-picker-toolbar" }, {
            default: _withCtx$1(() => [
              _createElementVNode$1("div", _hoisted_1$1, [
                _createVNode$1(_component_VSelect, {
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
                _createVNode$1(_component_VBtn, {
                  icon: "mdi-arrow-up",
                  variant: "text",
                  title: "上级目录",
                  onClick: _cache[0] || (_cache[0] = $event => (openAt(_unref$1(parentPath)(cwd.value))))
                }),
                _createVNode$1(_component_VBtn, {
                  icon: "mdi-refresh",
                  variant: "text",
                  title: "刷新",
                  onClick: _cache[1] || (_cache[1] = $event => (openAt(cwd.value)))
                })
              ]),
              _createElementVNode$1("div", _hoisted_2$1, [
                (_openBlock$1(true), _createElementBlock$1(_Fragment$1, null, _renderList$1(crumbs.value, (crumb, index) => {
                  return (_openBlock$1(), _createElementBlock$1(_Fragment$1, {
                    key: crumb.path
                  }, [
                    _createVNode$1(_component_VBtn, {
                      variant: "text",
                      size: "small",
                      class: "text-none",
                      disabled: index === crumbs.value.length - 1,
                      onClick: $event => (openAt(crumb.path))
                    }, {
                      default: _withCtx$1(() => [
                        _createTextVNode$1(_toDisplayString$1(crumb.title), 1)
                      ]),
                      _: 2
                    }, 1032, ["disabled", "onClick"]),
                    (index < crumbs.value.length - 1)
                      ? (_openBlock$1(), _createBlock$1(_component_VIcon, {
                          key: 0,
                          size: "14",
                          icon: "mdi-chevron-right"
                        }))
                      : _createCommentVNode$1("", true)
                  ], 64))
                }), 128))
              ]),
              _createVNode$1(_component_VTextField, {
                modelValue: cwdInput.value,
                "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((cwdInput).value = $event)),
                density: "compact",
                "hide-details": "",
                label: "当前目录（可直接输入绝对路径）",
                "prepend-inner-icon": "mdi-folder-outline",
                onKeyup: _cache[4] || (_cache[4] = _withKeys($event => (openAt(cwdInput.value)), ["enter"]))
              }, {
                append: _withCtx$1(() => [
                  _createVNode$1(_component_VBtn, {
                    icon: "mdi-arrow-right",
                    variant: "text",
                    size: "small",
                    onClick: _cache[2] || (_cache[2] = $event => (openAt(cwdInput.value)))
                  })
                ]),
                _: 1
              }, 8, ["modelValue"]),
              _createElementVNode$1("div", _hoisted_3$1, [
                _createVNode$1(_component_VTextField, {
                  modelValue: keyword.value,
                  "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((keyword).value = $event)),
                  density: "compact",
                  "hide-details": "",
                  clearable: "",
                  label: "按名称过滤",
                  "prepend-inner-icon": "mdi-magnify",
                  class: "vt-keyword"
                }, null, 8, ["modelValue"]),
                _createVNode$1(_component_VSwitch, {
                  modelValue: videoOnly.value,
                  "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((videoOnly).value = $event)),
                  label: "仅显示视频文件",
                  density: "compact",
                  "hide-details": "",
                  color: "primary"
                }, null, 8, ["modelValue"]),
                _cache[9] || (_cache[9] = _createElementVNode$1("span", { class: "text-caption text-medium-emphasis" }, "文件夹会递归扫描其中的视频", -1))
              ]),
              (error.value)
                ? (_openBlock$1(), _createBlock$1(_component_VAlert, {
                    key: 0,
                    type: "warning",
                    variant: "tonal",
                    density: "compact",
                    class: "mt-2",
                    text: error.value
                  }, null, 8, ["text"]))
                : _createCommentVNode$1("", true)
            ]),
            _: 1
          }),
          _createVNode$1(_component_VDivider),
          _createVNode$1(_component_VCardText, { class: "vt-picker-list pa-0" }, {
            default: _withCtx$1(() => [
              (loading.value)
                ? (_openBlock$1(), _createBlock$1(_component_VProgressLinear, {
                    key: 0,
                    indeterminate: "",
                    color: "primary"
                  }))
                : _createCommentVNode$1("", true),
              (!loading.value && !visibleEntries.value.length)
                ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_4$1, " 当前目录没有可选项 "))
                : (_openBlock$1(), _createBlock$1(_component_VTable, {
                    key: 2,
                    density: "compact",
                    hover: "",
                    class: "vt-picker-table"
                  }, {
                    default: _withCtx$1(() => [
                      _cache[11] || (_cache[11] = _createElementVNode$1("thead", null, [
                        _createElementVNode$1("tr", null, [
                          _createElementVNode$1("th", {
                            class: "text-start",
                            style: {"width":"56px"}
                          }, "选择"),
                          _createElementVNode$1("th", { class: "text-start" }, "名称"),
                          _createElementVNode$1("th", {
                            class: "text-start",
                            style: {"width":"110px"}
                          }, "大小"),
                          _createElementVNode$1("th", {
                            class: "text-start",
                            style: {"width":"180px"}
                          }, "修改时间")
                        ])
                      ], -1)),
                      _createElementVNode$1("tbody", null, [
                        (_openBlock$1(true), _createElementBlock$1(_Fragment$1, null, _renderList$1(visibleEntries.value, (item) => {
                          return (_openBlock$1(), _createElementBlock$1("tr", {
                            key: itemPath(item)
                          }, [
                            _createElementVNode$1("td", null, [
                              _createVNode$1(_component_VCheckbox, {
                                "model-value": isSelected(item),
                                density: "compact",
                                "hide-details": "",
                                "onUpdate:modelValue": $event => (toggleEntry(item))
                              }, null, 8, ["model-value", "onUpdate:modelValue"])
                            ]),
                            _createElementVNode$1("td", null, [
                              _createElementVNode$1("div", {
                                class: "vt-entry-name",
                                onClick: $event => (item.type === 'dir' ? enterEntry(item) : toggleEntry(item))
                              }, [
                                _createVNode$1(_component_VIcon, {
                                  size: "18",
                                  icon: item.type === 'dir' ? 'mdi-folder' : 'mdi-file-video-outline',
                                  color: item.type === 'dir' ? 'warning' : 'primary'
                                }, null, 8, ["icon", "color"]),
                                _createElementVNode$1("span", _hoisted_6$1, _toDisplayString$1(item.name), 1),
                                (item.type === 'dir')
                                  ? (_openBlock$1(), _createBlock$1(_component_VChip, {
                                      key: 0,
                                      size: "x-small",
                                      variant: "tonal",
                                      color: "warning"
                                    }, {
                                      default: _withCtx$1(() => [...(_cache[10] || (_cache[10] = [
                                        _createTextVNode$1(" 递归 ", -1)
                                      ]))]),
                                      _: 1
                                    }))
                                  : _createCommentVNode$1("", true),
                                (item.type === 'dir')
                                  ? (_openBlock$1(), _createBlock$1(_component_VBtn, {
                                      key: 1,
                                      size: "x-small",
                                      variant: "text",
                                      icon: "mdi-arrow-right",
                                      onClick: _withModifiers($event => (enterEntry(item)), ["stop"])
                                    }, null, 8, ["onClick"]))
                                  : _createCommentVNode$1("", true)
                              ], 8, _hoisted_5$1)
                            ]),
                            _createElementVNode$1("td", _hoisted_7$1, _toDisplayString$1(item.type === 'dir' ? '-' : _unref$1(formatSize)(item.size)), 1),
                            _createElementVNode$1("td", _hoisted_8$1, _toDisplayString$1(_unref$1(formatTime)(item.modify_time)), 1)
                          ]))
                        }), 128))
                      ])
                    ]),
                    _: 1
                  }))
            ]),
            _: 1
          }),
          _createVNode$1(_component_VDivider),
          _createVNode$1(_component_VCardActions, { class: "vt-picker-actions" }, {
            default: _withCtx$1(() => [
              _createElementVNode$1("span", _hoisted_9$1, "已选 " + _toDisplayString$1(selectedCount.value) + " 项", 1),
              _createVNode$1(_component_VBtn, {
                variant: "text",
                size: "small",
                onClick: selectVisible
              }, {
                default: _withCtx$1(() => [...(_cache[12] || (_cache[12] = [
                  _createTextVNode$1("全选本页", -1)
                ]))]),
                _: 1
              }),
              _createVNode$1(_component_VBtn, {
                variant: "text",
                size: "small",
                disabled: !selectedCount.value,
                onClick: clearSelection
              }, {
                default: _withCtx$1(() => [...(_cache[13] || (_cache[13] = [
                  _createTextVNode$1("清空", -1)
                ]))]),
                _: 1
              }, 8, ["disabled"]),
              _createVNode$1(_component_VSpacer),
              _createVNode$1(_component_VBtn, {
                variant: "text",
                "prepend-icon": "mdi-folder-plus-outline",
                onClick: addCurrentFolder
              }, {
                default: _withCtx$1(() => [...(_cache[14] || (_cache[14] = [
                  _createTextVNode$1(" 添加当前文件夹 ", -1)
                ]))]),
                _: 1
              }),
              _createVNode$1(_component_VBtn, {
                variant: "text",
                onClick: close
              }, {
                default: _withCtx$1(() => [...(_cache[15] || (_cache[15] = [
                  _createTextVNode$1("取消", -1)
                ]))]),
                _: 1
              }),
              _createVNode$1(_component_VBtn, {
                color: "primary",
                "prepend-icon": "mdi-check",
                disabled: !selectedCount.value,
                onClick: confirmSelection
              }, {
                default: _withCtx$1(() => [...(_cache[16] || (_cache[16] = [
                  _createTextVNode$1(" 添加所选 ", -1)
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
const FilePickerDialog = /*#__PURE__*/_export_sfc(_sfc_main$1, [['__scopeId',"data-v-abcebe62"]]);

const {resolveComponent:_resolveComponent,createVNode:_createVNode,createElementVNode:_createElementVNode,toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,withCtx:_withCtx,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,unref:_unref,createElementBlock:_createElementBlock,Fragment:_Fragment,renderList:_renderList,mergeProps:_mergeProps} = await importShared('vue');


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
const _hoisted_40 = {
  class: "d-flex align-center flex-wrap",
  style: {"gap":"8px"}
};
const _hoisted_41 = { class: "vt-submit-row" };
const _hoisted_42 = { class: "vt-queue-chips" };
const _hoisted_43 = {
  key: 1,
  class: "vt-empty"
};
const _hoisted_44 = {
  key: 2,
  class: "vt-table-wrap"
};
const _hoisted_45 = { class: "vt-path-cell" };
const _hoisted_46 = { class: "text-body-2" };
const _hoisted_47 = { class: "vt-path text-caption" };
const _hoisted_48 = {
  key: 0,
  class: "vt-path text-caption text-medium-emphasis"
};
const _hoisted_49 = {
  key: 1,
  class: "text-caption text-error mt-1"
};
const _hoisted_50 = { class: "vt-tooltip-list" };
const _hoisted_51 = { class: "text-caption text-medium-emphasis mt-1" };
const _hoisted_52 = { key: 0 };
const _hoisted_53 = { key: 0 };
const _hoisted_54 = { key: 1 };
const _hoisted_55 = { key: 2 };
const _hoisted_56 = { class: "text-body-2" };
const _hoisted_57 = { class: "text-caption text-medium-emphasis" };
const _hoisted_58 = {
  key: 0,
  class: "text-caption text-warning"
};
const _hoisted_59 = { class: "text-body-2" };
const _hoisted_60 = {
  key: 0,
  class: "text-caption text-success"
};
const _hoisted_61 = { class: "text-caption" };
const _hoisted_62 = {
  key: 0,
  class: "text-medium-emphasis"
};
const _hoisted_63 = { class: "vt-row-actions" };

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
  filename_suffix: '.transcoded',
  remove_source: false,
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
const autoRefresh = ref(true);
const refreshing = ref(false);

const errors = reactive({ caps: '', jobs: '', probe: '', create: '', action: '' });
const notice = ref(null);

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
// 文件名后缀为空 + 成功后删除源文件 + 同目录 = 原地替换源文件（同名）
const inplaceReplace = computed(() => (
  options.remove_source
  && options.output_mode === 'sibling'
  && !String(options.filename_suffix || '').trim()
));
const canSubmit = computed(() => providerEnabled.value && paths.value.length > 0 && !submitting.value);
computed(() => jobs.value.some(job => ['queued', 'running'].includes(job.status)));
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

// ---------------------------------------------------------------- 行操作
async function jobAction(kind, job) {
  if (!job?.id || actionJobId.value) return
  const displayName = baseName(job.source);
  if (kind === 'cancel' && !window.confirm(`确定停止「${displayName}」的转码进程吗？`)) return
  if (kind === 'remove' && !window.confirm('确定移除该任务记录吗？不会删除已生成的文件。')) return
  actionJobId.value = job.id;
  errors.action = '';
  notice.value = null;
  try {
    const body = await apiPost(`${basePath.value}/job/${kind}`, { job_id: job.id });
    if (!body || body.success === false) throw new Error(body?.message || '操作失败')
    notice.value = { type: 'success', text: body.message || '操作成功' };
    await loadJobs(true);
  } catch (error) {
    errors.action = errorMessage(error, '操作失败');
  } finally {
    actionJobId.value = '';
  }
}

async function clearFinished() {
  if (!window.confirm('确定清理所有已完成/失败/取消的任务记录吗？不会删除文件。')) return
  errors.action = '';
  try {
    const body = await apiPost(`${basePath.value}/jobs/clear`, {});
    if (!body || body.success === false) throw new Error(body?.message || '清理失败')
    notice.value = { type: 'success', text: body.message || '已清理历史任务' };
    await loadJobs(true);
  } catch (error) {
    errors.action = errorMessage(error, '清理失败');
  }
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
  const _component_VCardTitle = _resolveComponent("VCardTitle");
  const _component_VCardSubtitle = _resolveComponent("VCardSubtitle");
  const _component_VCardItem = _resolveComponent("VCardItem");
  const _component_VProgressLinear = _resolveComponent("VProgressLinear");
  const _component_VCol = _resolveComponent("VCol");
  const _component_VTooltip = _resolveComponent("VTooltip");
  const _component_VRow = _resolveComponent("VRow");
  const _component_VCardText = _resolveComponent("VCardText");
  const _component_VCard = _resolveComponent("VCard");
  const _component_VTextarea = _resolveComponent("VTextarea");
  const _component_VTable = _resolveComponent("VTable");
  const _component_VSelect = _resolveComponent("VSelect");
  const _component_VTextField = _resolveComponent("VTextField");
  const _component_VExpansionPanelTitle = _resolveComponent("VExpansionPanelTitle");
  const _component_VExpansionPanelText = _resolveComponent("VExpansionPanelText");
  const _component_VExpansionPanel = _resolveComponent("VExpansionPanel");
  const _component_VExpansionPanels = _resolveComponent("VExpansionPanels");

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
        _cache[35] || (_cache[35] = _createElementVNode("div", { class: "text-h6 ms-3" }, "视频转码", -1)),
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
          default: _withCtx(() => [...(_cache[33] || (_cache[33] = [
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
              default: _withCtx(() => [...(_cache[34] || (_cache[34] = [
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
            default: _withCtx(() => [...(_cache[36] || (_cache[36] = [
              _createTextVNode(" 插件尚未启用：请到“配置”页启用并保存，然后刷新本页。 ", -1)
            ]))]),
            _: 1
          }))
        : _createCommentVNode("", true),
      _createVNode(_component_VCard, {
        variant: "outlined",
        class: "mb-4 vt-cap-card"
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
                onClick: _cache[4] || (_cache[4] = $event => (loadCapabilities(true)))
              }, {
                default: _withCtx(() => [...(_cache[39] || (_cache[39] = [
                  _createTextVNode(" 重新检测 ", -1)
                ]))]),
                _: 1
              }, 8, ["loading", "disabled"])
            ]),
            default: _withCtx(() => [
              _createVNode(_component_VCardTitle, { class: "text-subtitle-1" }, {
                default: _withCtx(() => [...(_cache[37] || (_cache[37] = [
                  _createTextVNode("运行环境与硬件加速", -1)
                ]))]),
                _: 1
              }),
              _createVNode(_component_VCardSubtitle, null, {
                default: _withCtx(() => [...(_cache[38] || (_cache[38] = [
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
                        onClick: _cache[5] || (_cache[5] = $event => (loadCapabilities(false)))
                      }, {
                        default: _withCtx(() => [...(_cache[40] || (_cache[40] = [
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
                        _cache[41] || (_cache[41] = _createElementVNode("span", { class: "vt-kv-label" }, "ffmpeg", -1)),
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
                        _cache[42] || (_cache[42] = _createElementVNode("span", { class: "vt-kv-label" }, "ffprobe", -1)),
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
                        _cache[43] || (_cache[43] = _createElementVNode("span", { class: "vt-kv-label" }, "硬件解码", -1)),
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
                        _cache[44] || (_cache[44] = _createElementVNode("span", { class: "vt-kv-label" }, "检测时间", -1)),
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
                        _cache[45] || (_cache[45] = _createElementVNode("span", { class: "vt-kv-label" }, "NVIDIA GPU", -1)),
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
                        _cache[46] || (_cache[46] = _createElementVNode("span", { class: "vt-kv-label" }, "NVENC 编码", -1)),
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
                        _cache[47] || (_cache[47] = _createElementVNode("span", { class: "vt-kv-label" }, "CPU 编码", -1)),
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
      }),
      _createVNode(_component_VCard, {
        variant: "outlined",
        class: "mb-4"
      }, {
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
                default: _withCtx(() => [...(_cache[48] || (_cache[48] = [
                  _createTextVNode("新建转码任务", -1)
                ]))]),
                _: 1
              }),
              _createVNode(_component_VCardSubtitle, null, {
                default: _withCtx(() => [
                  _createTextVNode(" 选择视频文件或文件夹，设置目标编码/分辨率/帧率后加入后台队列。文件夹会递归展开其中的视频。 当前已输入 " + _toDisplayString(sourceCount.value) + " 条路径。 ", 1)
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
                "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((pathsText).value = $event)),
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
                  onClick: _cache[7] || (_cache[7] = $event => (pickerOpen.value = true))
                }, {
                  default: _withCtx(() => [...(_cache[49] || (_cache[49] = [
                    _createTextVNode(" 选择视频/文件夹 ", -1)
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
                  default: _withCtx(() => [...(_cache[50] || (_cache[50] = [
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
                  default: _withCtx(() => [...(_cache[51] || (_cache[51] = [
                    _createTextVNode(" 清空 ", -1)
                  ]))]),
                  _: 1
                }, 8, ["disabled"]),
                _createVNode(_component_VSpacer),
                _cache[52] || (_cache[52] = _createElementVNode("span", { class: "text-caption text-medium-emphasis" }, " 支持视频文件或文件夹（递归处理其中的视频）；路径必须位于插件“允许的根目录”内 ", -1))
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
                        _cache[55] || (_cache[55] = _createElementVNode("thead", null, [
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
                                              default: _withCtx(() => [...(_cache[53] || (_cache[53] = [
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
                                              default: _withCtx(() => [...(_cache[54] || (_cache[54] = [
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
              _cache[61] || (_cache[61] = _createElementVNode("div", { class: "vt-section-title" }, "输出参数", -1)),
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
                        "onUpdate:modelValue": _cache[8] || (_cache[8] = $event => ((options.container) = $event)),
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
                        "onUpdate:modelValue": _cache[9] || (_cache[9] = $event => ((options.video_mode) = $event)),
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
                            "onUpdate:modelValue": _cache[10] || (_cache[10] = $event => ((options.codec) = $event)),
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
                            "onUpdate:modelValue": _cache[11] || (_cache[11] = $event => ((options.quality_mode) = $event)),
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
                              "onUpdate:modelValue": _cache[12] || (_cache[12] = $event => ((options.quality) = $event)),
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
                              "onUpdate:modelValue": _cache[13] || (_cache[13] = $event => ((options.preset) = $event)),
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
                              "onUpdate:modelValue": _cache[14] || (_cache[14] = $event => ((options.resolution) = $event)),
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
                                  "onUpdate:modelValue": _cache[15] || (_cache[15] = $event => ((options.custom_width) = $event)),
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
                              "onUpdate:modelValue": _cache[16] || (_cache[16] = $event => ((options.fps) = $event)),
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
                                  "onUpdate:modelValue": _cache[17] || (_cache[17] = $event => ((options.fps_custom) = $event)),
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
                              "onUpdate:modelValue": _cache[18] || (_cache[18] = $event => ((options.pixel_format) = $event)),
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
                              "onUpdate:modelValue": _cache[19] || (_cache[19] = $event => ((options.hdr) = $event)),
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
                        _cache[56] || (_cache[56] = _createTextVNode(" 已选择复制原视频流：视频不重新编码，分辨率/帧率/位深/HDR/编码器等设置不会生效；音频、字幕与容器仍按下方设置处理。 ", -1))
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
                        "onUpdate:modelValue": _cache[20] || (_cache[20] = $event => ((options.audio_codec) = $event)),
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
                        "onUpdate:modelValue": _cache[21] || (_cache[21] = $event => ((options.audio_bitrate) = $event)),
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
                        "onUpdate:modelValue": _cache[22] || (_cache[22] = $event => ((options.audio_streams) = $event)),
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
                        "onUpdate:modelValue": _cache[23] || (_cache[23] = $event => ((options.subtitle_mode) = $event)),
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
                                        "onUpdate:modelValue": _cache[24] || (_cache[24] = $event => ((options.acceleration) = $event)),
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
                                        "onUpdate:modelValue": _cache[25] || (_cache[25] = $event => ((options.hw_decode) = $event)),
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
                                    "onUpdate:modelValue": _cache[26] || (_cache[26] = $event => ((options.output_mode) = $event)),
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
                                    "onUpdate:modelValue": _cache[27] || (_cache[27] = $event => ((options.filename_suffix) = $event)),
                                    label: "文件名后缀",
                                    placeholder: ".transcoded",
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
                              (options.output_mode === 'directory')
                                ? (_openBlock(), _createBlock(_component_VCol, {
                                    key: 0,
                                    cols: "12",
                                    md: "6"
                                  }, {
                                    default: _withCtx(() => [
                                      _createVNode(_component_VTextField, {
                                        modelValue: options.output_dir,
                                        "onUpdate:modelValue": _cache[28] || (_cache[28] = $event => ((options.output_dir) = $event)),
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
                                    "onUpdate:modelValue": _cache[29] || (_cache[29] = $event => ((options.overwrite_existing) = $event)),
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
                                    "onUpdate:modelValue": _cache[30] || (_cache[30] = $event => ((options.remove_source) = $event)),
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
                    ? '文件名后缀为空：输出会先写入临时文件，ffprobe 校验通过后原地替换源文件（文件名不变）；失败或取消会保留原片。'
                    : '将在输出文件通过 ffprobe 校验后删除源文件；此操作不可恢复，请确认已备份原片。'
                              }, null, 8, ["text"]))
                            : _createCommentVNode("", true),
                          (!options.filename_suffix && !options.remove_source && options.output_mode === 'sibling')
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
                  _cache[57] || (_cache[57] = _createElementVNode("div", { class: "text-caption mt-1" }, " 解析结果仅作预览；加入队列时插件会按当前参数重新校验并使用最新的硬件能力。 ", -1))
                ]),
                _: 1
              }),
              (!providerEnabled.value)
                ? (_openBlock(), _createBlock(_component_VAlert, {
                    key: 4,
                    type: "warning",
                    variant: "tonal",
                    density: "compact",
                    class: "mt-3"
                  }, {
                    default: _withCtx(() => [
                      _createElementVNode("div", _hoisted_40, [
                        _cache[59] || (_cache[59] = _createElementVNode("span", null, "插件尚未启用，无法加入转码队列。请先到配置页打开“启用插件”并保存。", -1)),
                        _createVNode(_component_VBtn, {
                          size: "small",
                          variant: "text",
                          "prepend-icon": "mdi-cog-outline",
                          onClick: _cache[31] || (_cache[31] = $event => (emit('switch')))
                        }, {
                          default: _withCtx(() => [...(_cache[58] || (_cache[58] = [
                            _createTextVNode(" 去配置页 ", -1)
                          ]))]),
                          _: 1
                        })
                      ])
                    ]),
                    _: 1
                  }))
                : _createCommentVNode("", true),
              _createElementVNode("div", _hoisted_41, [
                _createVNode(_component_VBtn, {
                  variant: "text",
                  "prepend-icon": "mdi-restore",
                  onClick: resetOptions
                }, {
                  default: _withCtx(() => [...(_cache[60] || (_cache[60] = [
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
                    key: 5,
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
      }),
      _createVNode(_component_VCard, {
        variant: "outlined",
        class: "mb-4"
      }, {
        default: _withCtx(() => [
          _createVNode(_component_VCardItem, null, {
            prepend: _withCtx(() => [
              _createVNode(_component_VIcon, {
                icon: "mdi-progress-clock",
                color: "primary"
              })
            ]),
            append: _withCtx(() => [
              _createElementVNode("div", _hoisted_42, [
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
                  onClick: clearFinished
                }, {
                  default: _withCtx(() => [...(_cache[63] || (_cache[63] = [
                    _createTextVNode("清理历史", -1)
                  ]))]),
                  _: 1
                })
              ])
            ]),
            default: _withCtx(() => [
              _createVNode(_component_VCardTitle, { class: "text-subtitle-1" }, {
                default: _withCtx(() => [...(_cache[62] || (_cache[62] = [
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
                ? (_openBlock(), _createElementBlock("div", _hoisted_43, [
                    _createVNode(_component_VIcon, {
                      icon: "mdi-playlist-plus",
                      size: "36",
                      class: "text-medium-emphasis"
                    }),
                    _cache[64] || (_cache[64] = _createElementVNode("div", { class: "text-body-2 text-medium-emphasis mt-2" }, "暂无转码任务。选择文件并加入队列后，进度会显示在这里。", -1))
                  ]))
                : (_openBlock(), _createElementBlock("div", _hoisted_44, [
                    _createVNode(_component_VTable, {
                      density: "compact",
                      hover: "",
                      class: "vt-jobs-table"
                    }, {
                      default: _withCtx(() => [
                        _cache[68] || (_cache[68] = _createElementVNode("thead", null, [
                          _createElementVNode("tr", null, [
                            _createElementVNode("th", { class: "text-start" }, "文件"),
                            _createElementVNode("th", {
                              class: "text-start",
                              style: {"width":"200px"}
                            }, "状态 / 进度"),
                            _createElementVNode("th", {
                              class: "text-start",
                              style: {"width":"180px"}
                            }, "编码方案"),
                            _createElementVNode("th", {
                              class: "text-start",
                              style: {"width":"150px"}
                            }, "大小"),
                            _createElementVNode("th", {
                              class: "text-start",
                              style: {"width":"150px"}
                            }, "时间"),
                            _createElementVNode("th", {
                              class: "text-start",
                              style: {"width":"150px"}
                            }, "操作")
                          ])
                        ], -1)),
                        _createElementVNode("tbody", null, [
                          (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(jobs.value, (job) => {
                            return (_openBlock(), _createElementBlock("tr", {
                              key: job.id
                            }, [
                              _createElementVNode("td", _hoisted_45, [
                                _createElementVNode("div", _hoisted_46, _toDisplayString(_unref(baseName)(job.source)), 1),
                                _createElementVNode("div", _hoisted_47, _toDisplayString(job.source), 1),
                                (job.dest)
                                  ? (_openBlock(), _createElementBlock("div", _hoisted_48, "→ " + _toDisplayString(job.dest), 1))
                                  : _createCommentVNode("", true),
                                (job.error)
                                  ? (_openBlock(), _createElementBlock("div", _hoisted_49, _toDisplayString(job.error), 1))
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
                                        _createElementVNode("div", _hoisted_50, [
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
                                _createElementVNode("div", _hoisted_51, [
                                  _createTextVNode(_toDisplayString(_unref(formatPercent)(job.progress)) + " ", 1),
                                  (job.status === 'running')
                                    ? (_openBlock(), _createElementBlock("span", _hoisted_52, [
                                        (job.speed)
                                          ? (_openBlock(), _createElementBlock("span", _hoisted_53, " · " + _toDisplayString(job.speed.toFixed(2)) + "x", 1))
                                          : _createCommentVNode("", true),
                                        (job.fps)
                                          ? (_openBlock(), _createElementBlock("span", _hoisted_54, " · " + _toDisplayString(job.fps.toFixed(1)) + " fps", 1))
                                          : _createCommentVNode("", true),
                                        (job.eta_seconds)
                                          ? (_openBlock(), _createElementBlock("span", _hoisted_55, " · 剩余 " + _toDisplayString(_unref(formatEta)(job.eta_seconds)), 1))
                                          : _createCommentVNode("", true)
                                      ]))
                                    : _createCommentVNode("", true)
                                ])
                              ]),
                              _createElementVNode("td", null, [
                                _createElementVNode("div", _hoisted_56, _toDisplayString(job.encoder_label || job.encoder || '-'), 1),
                                _createElementVNode("div", _hoisted_57, _toDisplayString(job.hw_decode_label || '-') + " · " + _toDisplayString(job.bit_depth || '-') + "-bit ", 1),
                                (job.attempt > 1)
                                  ? (_openBlock(), _createElementBlock("div", _hoisted_58, " 第 " + _toDisplayString(job.attempt) + " 次尝试 ", 1))
                                  : _createCommentVNode("", true)
                              ]),
                              _createElementVNode("td", _hoisted_59, [
                                _createElementVNode("div", null, _toDisplayString(job.source_size_text || _unref(formatSize)(job.source_size)), 1),
                                (job.output_size)
                                  ? (_openBlock(), _createElementBlock("div", _hoisted_60, " → " + _toDisplayString(job.output_size_text || _unref(formatSize)(job.output_size)), 1))
                                  : _createCommentVNode("", true)
                              ]),
                              _createElementVNode("td", _hoisted_61, [
                                _createElementVNode("div", null, _toDisplayString(_unref(formatTime)(job.created_at)), 1),
                                (job.elapsed)
                                  ? (_openBlock(), _createElementBlock("div", _hoisted_62, "耗时 " + _toDisplayString(_unref(formatDuration)(job.elapsed)), 1))
                                  : _createCommentVNode("", true)
                              ]),
                              _createElementVNode("td", null, [
                                _createElementVNode("div", _hoisted_63, [
                                  (['queued', 'running'].includes(job.status))
                                    ? (_openBlock(), _createBlock(_component_VBtn, {
                                        key: 0,
                                        size: "x-small",
                                        variant: "tonal",
                                        color: "warning",
                                        loading: actionJobId.value === job.id,
                                        onClick: $event => (jobAction('cancel', job))
                                      }, {
                                        default: _withCtx(() => [...(_cache[65] || (_cache[65] = [
                                          _createTextVNode(" 取消 ", -1)
                                        ]))]),
                                        _: 1
                                      }, 8, ["loading", "onClick"]))
                                    : _createCommentVNode("", true),
                                  (['failed', 'cancelled', 'completed'].includes(job.status))
                                    ? (_openBlock(), _createBlock(_component_VBtn, {
                                        key: 1,
                                        size: "x-small",
                                        variant: "tonal",
                                        color: "primary",
                                        loading: actionJobId.value === job.id,
                                        onClick: $event => (jobAction('retry', job))
                                      }, {
                                        default: _withCtx(() => [...(_cache[66] || (_cache[66] = [
                                          _createTextVNode(" 重试 ", -1)
                                        ]))]),
                                        _: 1
                                      }, 8, ["loading", "onClick"]))
                                    : _createCommentVNode("", true),
                                  (job.status !== 'running')
                                    ? (_openBlock(), _createBlock(_component_VBtn, {
                                        key: 2,
                                        size: "x-small",
                                        variant: "text",
                                        color: "error",
                                        loading: actionJobId.value === job.id,
                                        onClick: $event => (jobAction('remove', job))
                                      }, {
                                        default: _withCtx(() => [...(_cache[67] || (_cache[67] = [
                                          _createTextVNode(" 移除 ", -1)
                                        ]))]),
                                        _: 1
                                      }, 8, ["loading", "onClick"]))
                                    : _createCommentVNode("", true)
                                ])
                              ])
                            ]))
                          }), 128))
                        ])
                      ]),
                      _: 1
                    })
                  ]))
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      _cache[69] || (_cache[69] = _createElementVNode("div", { class: "text-caption text-medium-emphasis vt-footer" }, " 提示：NVENC 只负责“编码”，源编码不支持 NVDEC 时插件会自动用 CPU 解码；显卡不支持的编码会自动回退 CPU。 ", -1))
    ]),
    _createVNode(FilePickerDialog, {
      modelValue: pickerOpen.value,
      "onUpdate:modelValue": _cache[32] || (_cache[32] = $event => ((pickerOpen).value = $event)),
      api: __props.api,
      "initial-path": pickerInitialPath.value,
      onConfirm: appendPickedPaths
    }, null, 8, ["modelValue", "api", "initial-path"])
  ]))
}
}

};
const Page = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-516f5f2f"]]);

export { Page as default };
