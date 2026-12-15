# 本地 FFmpeg 视频剪辑工具 v1.0

Windows 优先的中文桌面剪辑工具。用 Python + Tkinter 组织项目，用 FFmpeg 在本机渲染。GitHub 只保存程序，不需要上传任何素材，也不使用 GitHub Actions。

## 安装（Windows 10/11）

1. **请安装 Python 3.14.11（64 位）**：[官方安装页面](https://www.python.org/downloads/release/python-31411/)。安装时勾选 Add Python to PATH，并保留 Python Launcher 和 Tkinter。项目的自动字幕依赖需要兼容的 Windows 二进制包；当前 Python 3.15 环境未找到所需的 onnxruntime 安装包。Python 3.14 有对应的 Windows x64 预编译包。可以保留电脑上已有的 Python 3.15，不必卸载。
2. 在 PowerShell 中运行 `winget install --id Gyan.FFmpeg -e`，或从 [FFmpeg 下载页](https://ffmpeg.org/download.html) 安装完整 Windows 构建（需要 libx264、libass/subtitles、xfade）。重开终端，验证 `ffmpeg -version` 和 `ffprobe -version`。
3. 在仓库页面选择 Code → Download ZIP，解压到本地文件夹；也可以运行 `git clone https://github.com/XJN1-Debug/-.git ffmpeg-editor`。
4. 双击 setup.bat。脚本固定使用 Python 3.14，并重建项目自己的 .venv 环境；安装完成后双击 start.bat 启动桌面工具。若没有 Python 3.14，脚本会打开官方安装页面并停止。
5. 不需要字幕识别或 Edge 配音时，可以不安装 requirements.txt，直接使用已装好的 Python 运行 `py -3 app.py`（FFmpeg 仍需安装）。

## 使用

- 添加视频和图片，按列表顺序拼接；双击片段编辑起始秒数、持续秒数、录音文件或口播文案；可上移/下移。
- 图片默认 3 秒，有口播时自动延长。视频可填写起点与时长，留空时使用剩余片段。
- 在高级 JSON 配置区选择转场、分辨率、字幕、配音、背景音乐等。用按钮选择背景音乐、字幕文件、输出文件；修改字幕文件后需将 subtitles 设为 manual。
- 点击开始剪辑 / 导出。可以保存 JSON 项目以便复用。
- 默认输出 output/result.mp4；已有同名文件时默认拒绝覆盖。设置 overwrite 为 true 才允许覆盖。
- 命令行：`python editor.py example.json`。示例素材路径只是占位，请先替换为自己的实际文件。路径相对于配置文件所在目录。

## 参数

| 参数 | 含义 |
|---|---|
| resolution | 1080p（1920×1080）或 4k（3840×2160） |
| orientation | landscape 横屏 / portrait 竖屏 |
| transition | none、fade、wipeleft、wiperight、slideleft、slideright、dissolve |
| transition_seconds | 转场重叠时长，0–5 秒；短片段自动缩短 |
| source_volume / music_volume / voice_volume | 原声、背景音乐和口播音量，1=原始音量，0=静音 |
| music | 背景音乐路径，短音乐循环播放 |
| tts | windows 本地 SAPI 或 edge 在线配音 |
| voice | 可选语音名称；windows 默认挑选已安装的中文 SAPI 语音，edge 默认 zh-CN-XiaoxiaoNeural |
| subtitles | none 不加字幕 / auto 本地语音识别 / manual 导入 UTF-8 SRT |
| subtitle_file | manual 模式的 SRT 路径 |
| whisper_model | small 为默认，可改 tiny、base 等多语言模型或本地模型目录 |
| language | zh 中文、en 英文、空字符串自动识别 |
| subtitle_font | 默认 Microsoft YaHei；需在电脑上安装相应字体 |
| burn_subtitles | true 将字幕烧录进视频，同时保存同名 SRT；false 仅输出 SRT |
| output | MP4 输出路径 |
| overwrite | 是否允许覆盖同名输出（默认 false） |

## 口播、字幕与隐私

Windows 离线口播使用系统 System.Speech/SAPI；需要系统安装可被 SAPI 识别的中文语音。若默认中文声音不可用，可安装语音或指定实际已安装的语音名；也可直接导入录音文件。PowerShell 执行策略可能限制脚本，按本机安全策略处理，不建议全局关闭保护。

选择 edge 时，口播文案将发送到在线语音服务，需联网；视频和图片不上传。自动字幕使用 faster-whisper 的 CPU int8 模式，第一次运行需要下载模型，之后可使用缓存离线识别。字幕依据混合前语音音轨生成，不受后加背景音乐干扰；识别结果仍需人工校对。转场会重叠音频，所以请给相邻片段的口播留出足够空白，避免两句同时说话。

默认横屏 30fps、H.264/AAC MP4；不同尺寸素材等比缩放并补黑边，非自动画面构图。4K 在低性能电脑上可能较慢，临时文件需要足够磁盘空间。程序不提供实时预览、逐帧时间轴、语义自动选镜或 AI 视频生成。部分视频格式依赖本机 FFmpeg 解码能力。

仓库目前为公开仓库。请把素材放在本地 assets/ 或其他本地文件夹，输出放在 output/，这些目录已加入 .gitignore。剪辑配置可保存为 local-project.json，避免误提交私人路径和文案；示例 JSON 不含私人素材。忽略规则不能移除已提交的文件。

## 验证与排查

`python smoke_test.py` 使用 FFmpeg 合成测试素材，检查视频裁剪、图片拼接、淡入淡出转场、背景音乐和 1080p 导出，无需下载模型或上传素材。Windows 配音、自动字幕与 4K 需另外进行本机测试。

- 找不到 FFmpeg：重开终端，检查 PATH。
- 字幕滤镜不存在：使用支持 libass 的完整 FFmpeg 构建。
- 口播超过视频时长：延长片段或缩短文案。
- 转场导致成片缩短：总时长为各片段时长之和减去重叠时长。
- 4K 渲染失败或内存不足：先尝试 1080p、缩短素材或关闭转场。
- 更多文档：[FFmpeg filters](https://ffmpeg.org/ffmpeg-filters.html)、[faster-whisper](https://github.com/SYSTRAN/faster-whisper)、[edge-tts](https://github.com/rany2/edge-tts)。
