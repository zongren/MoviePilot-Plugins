# 视频转码（VideoTranscoder）

把指定视频/文件夹转码或压缩到目标容器、编码、分辨率、帧率与质量；也可以复制原视频流，
只转码音频/字幕或更换容器；支持扫描媒体库或文件夹并按分辨率/码率/帧率等条件筛选后批量
加入转码队列。优先使用 NVIDIA NVENC/NVDEC，显卡不支持的编码自动回退 CPU，
并在管理页展示实际检测结果与回退原因。

插件适配 MoviePilot V2（Vue 联邦渲染），管理页按「运行环境与硬件加速」「新建转码任务」
「任务队列」三个标签页组织，完成文件选择（支持按修改时间排序）、参数设置、队列进度
（分页与批量操作）、取消/重试与硬件能力检测。

## 功能

- **目标参数**：容器（MKV/MP4）、视频编码（H.264 / H.265 / AV1 / VP9）、
  CRF/CQ 或平均码率、速度预设、分辨率（含自定义宽度）、帧率（含 23.976/29.97/
  自定义分数）、音频编码/码率/音轨、字幕复制或移除、8/10-bit、HDR 保留或转 SDR。
- **NVIDIA 硬件加速**：
  - NVENC 硬件编码（H.264/H.265/AV1，按显卡实际支持情况）；
  - NVDEC 硬件解码（`-hwaccel cuda`，解码失败自动回退 CPU 解码）；
  - `auto` 模式下 NVENC 失败自动回退 CPU 软编码，任务记录中保留每次尝试与原因。
- **按文件/文件夹选择**：复用 MoviePilot 文件管理器选择视频文件或整个文件夹，支持一次
  添加多个文件；选择文件夹时递归扫描其中的视频文件，单次最多处理 200 个文件；同目录内仍有原片时
  会跳过插件生成的 `*.transcoded.*` 输出避免重复转码，原片已被删除时（例如开启了
  “成功后删除源文件”）该输出会作为普通视频处理。文件选择弹窗支持点击表头按名称、
  大小或修改时间排序（按修改时间默认最新在前）。
- **媒体库筛选**：可直接扫描 MoviePilot 媒体库目录（自动读取，兼容 v2/v3 目录配置）或手动
  选择任意文件夹（递归），按分辨率（如只看 4K / ≥1080p）、整体平均码率（Mbps）、帧率、
  编码、HDR 与路径关键词筛选视频；扫描在后台并发 ffprobe 执行，可查看进度/取消，
  结果按所选媒体库/目录分组展示、每组可单独全选，支持勾选/全选后一键加入「新建转码任务」
  的目标文件列表；结果表新增修改时间列，可点击表头在分组内按修改时间（或名称/大小）排序。
- **复制视频流**：视频流可以原样复制、不重新编码，适合只把音频转成 AAC/AC3、调整音轨/字幕
  或更换容器；复制模式下分辨率/帧率/位深/HDR/编码器等重编码参数不会生效并给出提示。
- **默认原地替换**：默认参数为「文件名后缀」留空并开启「成功后删除源文件」，即输出先在
  同目录写入临时文件，ffprobe 校验通过后原子替换源文件，失败或取消时保留原片；如需
  保留原片，可填写文件名后缀（如 `.transcoded`）或关闭「成功后删除源文件」。
- **任务队列**：后台线程执行，实时进度/速度/fps/ETA，支持取消、重试、清理历史、多选后
  批量取消/删除以及取消全部/删除全部，危险操作统一使用自定义确认弹窗；
  任务记录持久化，插件重启后可重试；队列表格支持分页（每页 10/20/50/100 条可调）。
- **标签页布局**：管理页分为「运行环境与硬件加速」「新建转码任务」「任务队列」三个标签页，
  环境信息、建任务与队列进度互不干扰。
- **能力检测**：检测 ffmpeg/ffprobe 版本、GPU、NVENC 编码器与真实 10-bit 支持；
  不只读取 `ffmpeg -encoders`（它只代表编译时支持，不代表显卡支持）。

## 环境要求

- MoviePilot `>= 2.10.0`（Vue 联邦渲染）。
- 容器内可执行的 `ffmpeg`/`ffprobe`（默认取 `PATH`）。
- 使用 GPU 时额外需要：
  - 宿主机 NVIDIA 驱动 + NVIDIA Container Toolkit；
  - 容器已透传 GPU（`--gpus all` 或 compose `gpus: all`）；
  - 容器内 ffmpeg 编译了 NVENC/NVDEC（MoviePilot 官方镜像自带的静态 ffmpeg
    **不包含** NVENC，需要自行安装或挂载）。

## 安装

在 MoviePilot 插件市场添加本仓库：

```text
https://github.com/zongren/MoviePilot-Plugins
```

安装「视频转码（VideoTranscoder）」后，在插件配置页保存并启用。

> 本仓库是 MoviePilot V2 插件市场结构：插件源码位于
> `plugins.v2/videotranscoder/`，市场元数据位于根目录 `package.v2.json`。

## 使用

1. **配置页**设置默认参数、ffmpeg/ffprobe 路径、允许的根目录、媒体库扫描根目录（可选）、
   输出目录与安全开关。
2. **管理页**（分为「运行环境与硬件加速」「新建转码任务」「任务队列」三个标签页）：
   - 点击「选择视频/文件夹」从 MoviePilot 文件管理器选择视频文件或整个文件夹（也可直接在
     输入框中填写绝对路径，每行一个）；列表可点击表头按名称/大小/修改时间排序；
   - 点击「媒体库筛选」扫描媒体库或指定文件夹，按分辨率/码率/帧率等条件筛选后，勾选并
     批量加入目标文件列表（详见下文「媒体库筛选」）；
   - 点击「解析信息 / 预览方案」查看源信息与预计编码方案；
   - 按需调整输出参数（可覆盖插件默认值），点击「加入转码队列」；
   - 在「任务队列」标签页查看进度、速度、编码器与警告，可取消/重试/移除，也可勾选多个
     任务后批量取消/删除，或一键取消全部/删除全部；任务较多时按分页浏览（每页条数可调）。
3. 默认「文件名后缀」为空且开启「成功后删除源文件」，任务成功后会在源文件同目录用输出
   文件原地替换源文件（容器不同时同名换扩展名）；如需保留原片，请填写文件名后缀（如
   `.transcoded`）或关闭「成功后删除源文件」，也可在高级选项中指定输出目录。文件夹任务
   会为每个视频文件分别生成一个任务，可在队列中查看与取消。

## 媒体库筛选

管理页「新建转码任务」卡片中的「媒体库筛选」按钮会打开扫描弹窗：

- **扫描目录**：自动列出 MoviePilot 的全部媒体库目录（本地存储，兼容 v2 的
  `app.helper.directory` 与 v3 的 `app.application.directory`）；多个媒体库指向同一目录时
  会分别列出并标注共享关系（例如 Anime_Movies 与 Movies 都使用 `/medias/Movies`），
  扫描时同一路径只探测一次、结果合并为一组。
  读不到时回退到配置页的「允许的根目录」；也可点击「选择其他文件夹」手动添加任意目录或
  视频文件。配置页可额外填写「媒体库扫描根目录」，用于补充或覆盖自动检测结果。
- **筛选条件**：
  - 分辨率范围：`480p / 720p / 1080p / 1440p(2K) / 2160p(4K)`，按“长边或短边”综合判定，
    3840x1600 这类宽银幕 4K 会归为 4K，1440x1080（4:3 1080p）归为 1080p；
  - 码率范围（Mbps）：按容器整体平均码率（含音频；缺失时回退视频流码率）；
  - 帧率范围（fps）：无法读取帧率的文件不会匹配帧率条件；
  - 编码（H.264/HEVC/AV1/VP9/其他）、仅 HDR、路径关键词（不区分大小写）；
  - 快捷预设：「4K 及以上」「4K 高码率（≥10Mbps）」「1080p 及以上」「高帧率（≥50fps）」。
- **扫描与结果**：后台线程 + 多路 ffprobe 并发探测（默认 4 路），实时显示已扫描/总数与
  匹配数，可随时取消；单次最多扫描 20000 个视频、最多返回 2000 个匹配（超出会提示，可
  缩小扫描目录或用关键词/筛选条件缩小范围）。结果按所选媒体库/目录分组展示，组内按
  “分辨率等级 → 码率”降序，并列出探测失败的文件样本；可点击表头在分组内按修改时间、
  名称或大小排序（默认保持后端排序，不影响分组顺序）。
- **加入转码列表**：结果可按组全选或逐行勾选、全局全选/清空，点击「添加所选（N）到转码列表」
  后文件路径会追加到「新建转码任务」的目标路径列表，再按当前输出参数点击「加入转码队列」
  即可转码。路径仍需位于「允许的根目录」内，否则加入队列时会被拒绝。

> 扫描只读取文件名与 ffprobe 元数据（分辨率/帧率/码率/时长/编码），不会修改或删除任何文件。
> 同一插件实例内重复扫描会复用内存中的探测缓存（只改筛选条件时几乎瞬时完成），插件重启后
> 缓存清空。

## 硬件加速说明

### 决策顺序

1. 根据目标编码选择编码器：H.264/HEVC/AV1 优先 NVENC；VP9 没有 NVENC，始终 CPU。
2. 按源位深决定目标位深：源为 10-bit 且目标为 HEVC/AV1 时，`auto` 位深会保留 10-bit；
   若显卡不支持该编码的 10-bit NVENC，`auto` 会回退 CPU 以保留位深。
3. `auto` 模式下若 NVENC 不可用（ffmpeg 未编译、GPU 未透传、显卡不支持）则使用
   `libx264`/`libx265`/`libsvtav1`/`libvpx-vp9`。
4. 运行期依次尝试：首选方案（可能含 NVDEC）→ 关闭 NVDEC 重试 → 回退 CPU 编码
   （仅 `auto`）。每次失败的原因都会写入任务警告。

### GTX 1080 Ti / Pascal 能力（本机）

| 能力 | 支持情况 |
| --- | --- |
| H.264 NVENC | ✅ 8-bit |
| HEVC NVENC | ✅ 8-bit / 10-bit（Main10） |
| AV1 NVENC | ❌（需 Ada/RTX 40 系或更新） |
| VP9 NVENC | ❌（NVIDIA 从未提供 VP9 编码器） |
| NVDEC | ✅ H.264、HEVC 8/10/12-bit、VP9 |
| AV1 解码 | ❌（需 Ampere/RTX 30 系或更新） |
| H.264 10-bit | ❌（NVIDIA 仅 Blackwell 起支持 H.264 High10 编码） |

因此：

- **H.264 / HEVC 8-bit / HEVC 10-bit 可以用 GPU**；
- **AV1、VP9 目标编码只能用 CPU**；
- **AV1 源视频**在 Pascal 上只能 CPU 解码，但之后仍可用 NVENC 编码；
- **HDR 保留**建议选 HEVC 10-bit（GPU 可用）；**HDR→SDR** 的色调映射在 CPU 上执行，
  之后仍可用 NVENC 编码；
- **H.264 目标**始终为 8-bit；HDR 内容会丢失 HDR 信息。

> 插件使用极小的真实测试编码探测能力，因此不同驱动/显卡的结果以管理页显示为准；
> 上表仅用于解释常见限制。

### 代际速查

| 架构 | HEVC 8/10-bit 编码 | AV1 编码 | AV1 解码 | VP9 编码 |
| --- | --- | --- | --- | --- |
| Pascal（GTX 10 系） | ✅ / ✅ | ❌ | ❌ | ❌ |
| Turing（RTX 20 / GTX 16） | ✅ / ✅ | ❌ | ❌ | ❌ |
| Ampere（RTX 30 / A 系） | ✅ / ✅ | ❌ | ✅ | ❌ |
| Ada（RTX 40 / L40） | ✅ / ✅ | ✅ | ✅ | ❌ |

## 在当前 MoviePilot 容器启用 NVENC

当前环境的情况（2026-11 检查）：

- MoviePilot 容器（`jxxghp/moviepilot-v2:2.15.6`）**没有透传 GPU**，容器里也没有
  `/dev/nvidia*`；
- 容器自带 `/usr/local/bin/ffmpeg 8.1.1` 是 `mwader/static-ffmpeg` 静态构建，
  **不包含 NVENC/CUDA**；
- 宿主机已安装 NVIDIA Container Toolkit，GPU 为 GTX 1080 Ti，驱动 550.163.01。

所以目前插件会显示「GPU 不可见 / 无 NVENC」，自动使用 CPU。要启用 GPU：

### 1. 给容器透传 GPU

`docker-compose.yml`（Compose ≥ 2.30 推荐写法）：

```yaml
services:
  moviepilot:
    image: jxxghp/moviepilot-v2:2.15.6
    gpus: all
    environment:
      - NVIDIA_DRIVER_CAPABILITIES=compute,video,utility
```

旧版 Compose 用：

```yaml
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]
```

`NVIDIA_DRIVER_CAPABILITIES` 里的 `video` 很关键；缺少时 `nvidia-smi` 可用，但
ffmpeg 会报 `Cannot load libnvidia-encode.so.1`。`runtime: nvidia` 不需要。
修改 compose 后执行 `docker compose up -d moviepilot` 让容器带上 GPU；容器重建后
再安装下面的 ffmpeg（否则 apt 安装会随重建丢失）。

### 2. 使用带 NVENC 的 ffmpeg

驱动 550 对应 NVENC API 12.2，推荐 **jellyfin-ffmpeg8 8.1.3（bookworm）**；不要使用
BtbN 的 8.x/9.x 静态构建，它们按 NVENC 13.x 编译，需要驱动 570+/610+，会报
`Driver does not support the required nvenc API version`。

最省事的方式是使用其 **portable 静态构建**（`ffmpeg`、`ffprobe` 两个独立二进制，
不依赖容器内 libav/glibc），放到宿主机持久目录并只读挂载：

```bash
mkdir -p /bunker/dockers/storage/moviepilot-v2/jellyfin-ffmpeg
curl -fL -o /tmp/jellyfin-ffmpeg.tar.xz \
  https://github.com/jellyfin/jellyfin-ffmpeg/releases/download/v8.1.3-2/jellyfin-ffmpeg_8.1.3-2_portable_linux64-gpl.tar.xz
tar -xJf /tmp/jellyfin-ffmpeg.tar.xz -C /bunker/dockers/storage/moviepilot-v2/jellyfin-ffmpeg
chmod 755 /bunker/dockers/storage/moviepilot-v2/jellyfin-ffmpeg/ffmpeg \
           /bunker/dockers/storage/moviepilot-v2/jellyfin-ffmpeg/ffprobe
# compose 增加：
#   - /bunker/dockers/storage/moviepilot-v2/jellyfin-ffmpeg:/usr/lib/jellyfin-ffmpeg:ro
```

然后在插件配置中填写 `/usr/lib/jellyfin-ffmpeg/ffmpeg` 与
`/usr/lib/jellyfin-ffmpeg/ffprobe`。静态二进制不需要 `LD_LIBRARY_PATH`。

也可以使用下面的 `.deb` 安装方式（apt 会安装依赖，并在容器系统目录中安装）。

在容器内安装：

```bash
docker exec -u 0 -it moviepilot bash -lc '
  cd /tmp &&
  curl -fLO https://github.com/jellyfin/jellyfin-ffmpeg/releases/download/v8.1.3-2/jellyfin-ffmpeg8_8.1.3-2-bookworm_amd64.deb &&
  apt-get update &&
  apt-get install -y ./jellyfin-ffmpeg8_8.1.3-2-bookworm_amd64.deb'
```

然后在插件配置中填写：

```text
ffmpeg 路径：/usr/lib/jellyfin-ffmpeg/ffmpeg
ffprobe 路径：/usr/lib/jellyfin-ffmpeg/ffprobe
```

该包的二进制 RPATH 指向 `/usr/lib/jellyfin-ffmpeg/lib`，不需要额外设置
`LD_LIBRARY_PATH`。也可以把 `/usr/local/bin/ffmpeg`、`ffprobe` 软链到这两个路径，
让其他插件也用上 NVENC。

如果使用便携版并解压到其他目录，二进制可能找不到同目录的 `libav*`；此时可以写一个
包装脚本并把它填到插件的 ffmpeg 路径：

```sh
#!/bin/sh
export LD_LIBRARY_PATH=/opt/jellyfin-ffmpeg/lib
exec /opt/jellyfin-ffmpeg/ffmpeg "$@"
```

### 3. 验证

```bash
docker exec moviepilot nvidia-smi
docker exec moviepilot /usr/lib/jellyfin-ffmpeg/ffmpeg -hide_banner -hwaccels | grep cuda
docker exec moviepilot /usr/lib/jellyfin-ffmpeg/ffmpeg -hide_banner -encoders | grep nvenc
```

然后在插件管理页点「重新检测」，应看到 GPU 名称与 H.264/HEVC NVENC 可用。

> **持久化**：`apt-get install` 写入容器可写层，`docker compose up --force-recreate`
> 或镜像升级后会丢失。长期方案是构建派生镜像，或把整个
> `/usr/lib/jellyfin-ffmpeg/` 目录挂载进容器；不要只挂载单个二进制（它依赖同目录
> `lib/`）。MoviePilot 自带 ffmpeg 不会在启动时自动下载。

### 并发

GeForce 显卡的 NVENC 并发会话数由驱动限制（驱动 550 大约 8 路，实际以测试为准），
而且每路转码本身会占满一个会话；插件默认「同时转码任务数」为 1，建议保持 1–2。

## 参数说明

| 参数 | 说明 |
| --- | --- |
| 视频处理 | `重新编码`：按目标编码/质量转码；`复制原视频流`：视频流原样复制、不重编码，适合只转码音频/字幕或换容器 |
| 加速策略 | `auto` 优先 GPU 并自动回退；`nvenc` 强制 GPU（失败报错）；`cpu` 仅 CPU；复制视频流时不生效 |
| 硬件解码 | `auto` 时 ffmpeg 支持 CUDA 就用 `-hwaccel cuda`；NVDEC 不支持源编码时 ffmpeg 会自动软解 |
| 容器 | MKV 兼容性最好；MP4 对播放器更友好 |
| 视频编码 | H.264 / H.265 / AV1 / VP9；VP9 仅 MKV |
| 质量模式 | CRF/CQ：x264/x265 0–51，AV1/VP9 0–63，值越小质量越高；码率：kbps |
| 速度预设 | 很快/快/中等/慢/很慢，分别映射到 CPU preset、SVT-AV1 preset、NVENC p2–p7 |
| 分辨率 | 保持/2160p/1440p/1080p/720p/480p/自定义宽度；等比缩放、不放大、自动偶数；仅重新编码时生效 |
| 帧率 | 保持/60/59.94/50/30/29.97/25/24/23.976/自定义分数；仅重新编码时生效 |
| 位深 | 自动保持源位深；HEVC/AV1 支持 10-bit；H.264/VP9 固定 8-bit；仅重新编码时生效 |
| HDR | 保留（10-bit HEVC/AV1）或 HDR→SDR（CPU zscale/tonemap，较慢）；仅重新编码时生效 |
| 音频 | 复制/AAC/AC3/EAC3/Opus/FLAC；MP4 遇到 DTS/TrueHD 等不兼容音频时自动转 AAC |
| 字幕 | 复制/移除；MP4 会把文本字幕转 `mov_text`，位图字幕（PGS 等）会跳过；MKV 不支持的字幕编码（如 MP4 常见的 `mov_text`）会自动转成 SRT 再封装 |
| 输出位置 | 源文件同目录 / 指定目录；指定目录必须在“允许的根目录”内 |
| 文件名后缀 | 默认留空；同目录输出且留空时必须开启「成功后删除源文件」（此时原地替换源文件）；填写后输出为 `原名+后缀.容器` |
| 覆盖同名输出 | 默认关闭；关闭时自动追加 ` (2)` 等序号 |
| 成功后删除源文件 | 默认开启；输出通过 ffprobe 校验后才删除（后缀留空时即原子替换源文件） |

> 选择「复制原视频流」时，视频编码、质量/码率、速度预设、分辨率、帧率、位深、HDR 与
> 加速策略都不会生效，插件会在任务警告中提示被忽略的设置。

### 容器/流兼容性

- **MKV**：H.264/HEVC/AV1/VP9 均可；复制字幕（含 PGS）与字体附件。
- **MP4**：H.264/HEVC/AV1；文本字幕转 `mov_text`，位图字幕跳过；音频复制仅限
  AAC/AC3/EAC3/MP3/ALAC，其他自动转 AAC；启用 `+faststart`。
- **HDR**：保留 HDR 需要 10-bit HEVC/AV1；H.264 会丢失 HDR。Dolby Vision 动态元数据
  无法通过普通重编码保留。
- **旋转**：重新编码时自动应用旋转并清除旋转标记；复制视频流时保留源旋转标记。
- **复制视频流**：容器兼容性取决于源视频编码；例如把 VP9/VP8 复制到 MP4 会提示兼容性较差，
  建议改用 MKV 或重新编码。MP4 下不兼容的音频编码仍会自动转 AAC。

## 输出与安全

- 默认**原地替换源文件**：文件名后缀留空 + 成功后删除源文件 = 先用临时文件写入并校验，
  再原子替换源文件；如希望保留原片，请填写后缀（如 `.transcoded`）或关闭删除源文件开关。
  填写后缀时输出文件名 = 源文件名 + 后缀 + 目标容器后缀，重名自动加序号。
- **允许的根目录**（默认 `/medias`）是安全阀：源文件、输出目录都必须位于其中。
  本机 MoviePilot 把 `/tank/medias` 映射为 `/medias`，因此管理页中应使用
  `/medias/...` 路径。
- 输出先写入同目录临时文件，ffmpeg 成功且 ffprobe 能读到视频流后才原子替换为目标文件。
- 只有开启「成功后删除源文件」才会删除原片（默认开启）；删除动作在输出校验之后执行。
- **原地替换源文件**：输出位置为「源文件同目录」、文件名后缀留空、并开启「成功后删除源文件」
  时，输出名与源文件相同；插件先写同目录临时文件，ffmpeg 成功且 ffprobe 校验通过后原子替换
  源文件，因此失败或取消时不会破坏原片。目标容器不同时（如 MKV→MP4）文件名主干不变、
  扩展名改为目标容器，成功后删除原源文件。
- 任务记录最多保留「保留历史任务数」条，可在管理页手动清理。
- 按文件夹添加时，只有**同目录内仍存在原片**才会跳过文件名以当前「文件名后缀」结尾的
  转码输出；原片已删除时该输出会被正常识别为视频（避免文件夹里明明有视频却提示“没有找到视频文件”）。

## 插件 API

注册在 `/api/v1/plugin/VideoTranscoder/...`，认证方式 `bear`：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/capabilities` | ffmpeg/GPU/NVENC 能力（缓存 10 分钟） |
| POST | `/capabilities/refresh` | 强制重新检测 |
| POST | `/probe` | `{paths, options}`，`paths` 支持文件或文件夹，读取视频信息并预览方案 |
| GET | `/jobs` | 任务列表、进度与统计 |
| POST | `/jobs/add` | `{paths, options}`，`paths` 支持文件或文件夹，加入队列 |
| POST | `/job/cancel` | `{job_id}` |
| POST | `/job/retry` | `{job_id}` |
| POST | `/job/remove` | `{job_id}`（不删除文件） |
| POST | `/jobs/cancel` | `{job_ids}` 批量取消，或 `{all: true}` 取消全部排队/运行中任务 |
| POST | `/jobs/remove` | `{job_ids}` 批量移除记录，或 `{all: true}` 移除全部非运行中记录（不删除文件） |
| POST | `/jobs/clear` | 清理已结束记录 |
| GET | `/scan/roots` | 媒体库扫描目录（自动检测 + 配置项 + 允许的根目录回退） |
| POST | `/scan/start` | `{roots, filters}`，后台开始扫描，返回 `scan_id` |
| POST | `/scan/status` | `{scan_id, include_rows}`，扫描进度、统计与结果行 |
| POST | `/scan/cancel` | `{scan_id}`，取消正在运行的扫描 |

## 故障排查

| 现象 | 处理 |
| --- | --- |
| 管理页显示「未检测到容器内可见的 NVIDIA GPU」 | 给容器加 `gpus: all` + `NVIDIA_DRIVER_CAPABILITIES=compute,video,utility` |
| `当前 ffmpeg 构建未包含 h264_nvenc/hevc_nvenc` | 容器内 ffmpeg 没有 NVENC，安装 jellyfin-ffmpeg8 并在插件里配置路径 |
| `Cannot load libnvidia-encode.so.1` | 缺少 `NVIDIA_DRIVER_CAPABILITIES` 中的 `video`，或 GPU 未透传 |
| `Driver does not support the required nvenc API version` | ffmpeg 与驱动不匹配；驱动 550 用 jellyfin-ffmpeg8，不用 BtbN 8.x |
| `No capable devices found`（AV1） | 显卡（Pascal/Turing/Ampere）不支持 AV1 编码；用 HEVC/H.264 或 CPU |
| `10 bit encode not supported` | H.264 不支持 10-bit；改 HEVC 或选择 8-bit |
| 任务一直等待 | 检查插件是否启用、并发数、源文件是否还在允许根目录内 |
| 转码失败但源文件正常 | 查看任务警告/尝试历史；`auto` 会尝试 2–3 个方案，全部失败才标记失败 |
| 完成后磁盘空间不足 | 输出前会检查至少 512 MB 可用空间；大文件请预留足够空间 |

> 注意：`ffmpeg -encoders` 列出 NVENC 编码器只代表**编译时**支持，不代表显卡支持；
> 插件用真实测试编码决定是否启用 NVENC，因此首次能力检测可能需要 1–3 秒。

## 开发与测试

```bash
# 后端单元测试（标准库 unittest，不需要 MoviePilot/GPU）
python3 plugins.v2/videotranscoder/tests/test_config.py
python3 plugins.v2/videotranscoder/tests/test_media.py
python3 plugins.v2/videotranscoder/tests/test_scanner.py
python3 plugins.v2/videotranscoder/tests/test_hardware.py
python3 plugins.v2/videotranscoder/tests/test_plan.py
python3 plugins.v2/videotranscoder/tests/test_transcoder.py
python3 plugins.v2/videotranscoder/tests/test_plugin.py

# 前端构建与组件测试
cd plugins.v2/videotranscoder
npm install
npm run build
npm test
```

测试使用假 ffmpeg 脚本模拟 `-progress` 输出与失败重试，不依赖 GPU；`test_plugin.py`
通过 `app.*` 桩模块验证插件装载、表单与 API。

## 更新日志

- **v1.2.3**：
  1. 默认参数改为「文件名后缀」留空并开启「成功后删除源文件」，即默认原地替换源文件
     （仍先写临时文件、ffprobe 校验通过后原子替换，失败或取消保留原片）；
  2. 任务队列支持多选后批量取消/删除，以及取消全部/删除全部；取消、移除、清理历史等
     危险操作确认改用自定义弹窗（不再使用浏览器确认框），运行中的任务不会被删除；
  3. 文件选择弹窗支持点击表头按修改时间/名称/大小排序；媒体库筛选结果新增修改时间列，
     支持在分组内点击表头按修改时间等列排序，分组顺序与选择状态保持不变。
- **v1.2.2**：
  1. 修复 MP4 源（`mov_text` 字幕）转 MKV 失败的问题：MKV 不支持复制 mov_text，插件现在会把
     这类字幕自动转成 SRT 再封装，不兼容的位图字幕跳过并给出提示；失败日志会优先展示根因行
     （例如字幕编码不兼容），不再只有连锁报错；
  2. 媒体库筛选保留全部媒体库目录：多个媒体库共用同一目录时分别列出并标注共享关系
     （如 Anime_Movies / Movies），扫描时同一路径只探测一次；扫描结果按所选媒体库/目录分组
     展示，每组可单独全选，同路径媒体库合并显示（`Anime_Movies / Movies`）。
- **v1.2.1**：管理页改为三个标签页（运行环境与硬件加速 / 新建转码任务 / 任务队列），
  任务队列支持分页（每页 10/20/50/100 条可调，显示当前区间与总条数），历史任务较多时
  浏览更清晰。
- **v1.2.0**：
  1. 新增「媒体库筛选」：扫描 MoviePilot 媒体库目录或任意文件夹（递归），按分辨率
     （如只看 4K / ≥1080p）、整体平均码率（Mbps）、帧率、编码、HDR 与路径关键词筛选视频；
     后台多路 ffprobe 并发探测，实时进度、可取消，单次最多扫描 20000 个文件、返回 2000 个匹配；
  2. 筛选结果支持勾选/全选后一键加入「新建转码任务」的目标文件列表；
  3. 媒体库目录自动读取（兼容 MoviePilot v2/v3 目录配置），读不到时回退「允许的根目录」，
     也可在配置页或弹窗中手动添加扫描目录。
- **v1.1.4**：支持「成功后删除源文件」+ 文件名后缀留空的原地替换模式——输出先写入临时文件，ffprobe 校验通过后原子替换源文件（文件名不变），失败或取消时保留原片。
- **v1.1.3**：修复文件夹递归在“原片已删除、只剩 `*.transcoded.mkv` 输出”的目录里提示“目录内没有找到视频文件”的问题——现在仅当同目录仍存在原片时才跳过转码输出，原片不存在时输出会作为普通视频参与扫描/预览/转码。
- **v1.1.2**：修复复制视频流/保留字幕时任务进度一直显示 0% 或停住的问题——ffmpeg 拷贝字幕与字体附件时 `out_time` 会停在最后一条字幕或报告 `N/A`，现改为按已处理的视频帧数估算进度、速度与剩余时间（同时在任务警告中不再受影响）。
- **v1.1.1**：插件作者与仓库地址更新为 zongren（https://github.com/zongren/MoviePilot-Plugins）。
- **v1.1.0**：
  1. 支持选择文件夹，递归展开其中的所有视频文件加入转码队列（单次最多 200 个，自动跳过
     `*.transcoded.*` 等已转码输出，文件夹与文件同时选择会自动去重）；
  2. 新增「复制原视频流」模式，视频不重新编码，可只转码音频/字幕或更换容器；
  3. 任务记录与方案预览展示复制视频流状态，复制时忽略并提示不生效的重编码参数。
- **v1.0.1**：修复 10-bit 源在“位深自动”时提示 8-bit 的误导；插件未启用时在提交按钮旁明确提示原因并提供配置页入口。
- **v1.0.0**：首个版本。按文件转码/压缩（容器、编码、质量、分辨率、帧率、音频、
  字幕、HDR）；NVENC/NVDEC 自动加速与 CPU 回退；能力真实探测；后台队列、进度、
  取消/重试、通知与持久化；Vue 管理页与配置文件选择。
