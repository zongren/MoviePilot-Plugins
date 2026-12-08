// 视频转码插件前端公共工具：接口解包、路径处理、格式化。

const VIDEO_EXTENSIONS = [
  'mp4', 'mkv', 'ts', 'm2ts', 'mts', 'iso', 'rmvb', 'rm', 'avi', 'mov',
  'wmv', 'flv', 'webm', 'mpg', 'mpeg', 'm4v', '3gp', 'divx', 'vob', 'f4v',
  'asf', 'ogm', 'ogv', 'tp', 'trp', 'mxf', 'm2v',
];

// MoviePilot 的 axios 实例已经剥离了一层 response，这里兼容两种返回结构
function unwrapResponse(response) {
  if (!response) return response
  return response?.data?.data ?? response?.data ?? response
}

// 统一提取接口错误信息
function errorMessage(error, fallback = '操作失败') {
  if (!error) return fallback
  return error?.response?.data?.detail
    || error?.response?.data?.message
    || error?.data?.detail
    || error?.data?.message
    || error?.message
    || fallback
}

function asArray(value) {
  return Array.isArray(value) ? value : []
}

function asObject(value) {
  return value && typeof value === 'object' && !Array.isArray(value) ? value : {}
}

function asNumber(value, fallback = 0) {
  const number = Number(value);
  return Number.isFinite(number) ? number : fallback
}

function isVideoFile(name) {
  const text = String(name || '');
  const index = text.lastIndexOf('.');
  if (index < 0) return false
  return VIDEO_EXTENSIONS.includes(text.slice(index + 1).toLowerCase())
}

// 把多行文本解析为去空行的路径列表
function splitPathLines(text) {
  return String(text ?? '')
    .split('\n')
    .map(line => line.trim())
    .filter(Boolean)
}

function joinPath(dir, name) {
  const base = String(dir || '/').replace(/\/+$/, '');
  const leaf = String(name || '').replace(/^\/+/, '');
  if (!leaf) return base || '/'
  return `${base}/${leaf}`
}

function parentPath(path) {
  const text = String(path || '/').replace(/\/+$/, '');
  if (!text) return '/'
  const index = text.lastIndexOf('/');
  if (index <= 0) return '/'
  return text.slice(0, index)
}

function baseName(path) {
  const text = String(path || '').replace(/\/+$/, '');
  const index = text.lastIndexOf('/');
  return index < 0 ? text : text.slice(index + 1)
}

function formatSize(bytes) {
  const size = asNumber(bytes, 0);
  if (size <= 0) return '-'
  const units = ['B', 'KB', 'MB', 'GB', 'TB', 'PB'];
  let value = size;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toFixed(value >= 10 || unit === 0 ? 0 : 1)} ${units[unit]}`
}

function formatTime(timestamp) {
  const value = asNumber(timestamp, 0);
  if (value <= 0) return '-'
  const date = new Date(value * 1000);
  const pad = number => String(number).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} `
    + `${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
}

function formatDuration(seconds) {
  const value = asNumber(seconds, 0);
  if (value <= 0) return '-'
  const total = Math.round(value);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  if (hours) return `${hours}:${String(minutes).padStart(2, '0')}:${String(secs).padStart(2, '0')}`
  return `${minutes}:${String(secs).padStart(2, '0')}`
}

function formatEta(seconds) {
  const value = asNumber(seconds, 0);
  if (value <= 0) return '-'
  if (value < 60) return `${Math.ceil(value)} 秒`
  const minutes = Math.floor(value / 60);
  if (minutes < 60) return `${minutes} 分 ${Math.round(value % 60)} 秒`
  return `${Math.floor(minutes / 60)} 时 ${minutes % 60} 分`
}

function formatPercent(value) {
  const number = asNumber(value, 0);
  const fixed = number.toFixed(1);
  return `${fixed.endsWith('.0') ? fixed.slice(0, -2) : fixed}%`
}

// 把任务状态映射成 Vuetify 颜色
function statusColor(status) {
  return {
    queued: 'info',
    running: 'primary',
    completed: 'success',
    failed: 'error',
    cancelled: 'warning',
  }[status] || 'secondary'
}

const _export_sfc = (sfc, props) => {
  const target = sfc.__vccOpts || sfc;
  for (const [key, val] of props) {
    target[key] = val;
  }
  return target;
};

export { _export_sfc as _, formatTime as a, baseName as b, asArray as c, asNumber as d, errorMessage as e, formatSize as f, asObject as g, formatDuration as h, isVideoFile as i, joinPath as j, splitPathLines as k, formatPercent as l, formatEta as m, parentPath as p, statusColor as s, unwrapResponse as u };
