"""Local FFmpeg video editor. Python 3.10+; FFmpeg and ffprobe on PATH."""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

FPS = 30
IMAGES = {".jpg", ".jpeg", ".png", ".bmp"}
TRANSITIONS = {"none", "fade", "wipeleft", "wiperight", "slideleft", "slideright", "dissolve"}
RESOLUTIONS = {"1080p": (1920, 1080), "4k": (3840, 2160)}
DEFAULT = {
    "resolution": "1080p", "orientation": "landscape", "transition": "fade",
    "transition_seconds": 0.5, "source_volume": 0.65, "music": "",
    "music_volume": 0.12, "voice_volume": 1.0, "tts": "windows",
    "voice": "", "subtitles": "none", "subtitle_file": "",
    "whisper_model": "small", "language": "zh", "subtitle_font": "Microsoft YaHei",
    "burn_subtitles": True, "output": "output/result.mp4", "overwrite": False,
    "clips": []
}


def run(args, cwd=None):
    result = subprocess.run([str(a) for a in args], cwd=cwd, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, encoding="utf-8", errors="replace")
    if result.returncode:
        raise RuntimeError(f"{args[0]} 执行失败 ({result.returncode}):\n{result.stderr[-4000:] or result.stdout[-4000:]}")


def ff(*args, cwd=None):
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *args], cwd)


def probe(path):
    raw = subprocess.check_output(["ffprobe", "-v", "error", "-show_streams",
                                   "-show_format", "-of", "json", str(path)])
    return json.loads(raw)


def duration(meta, kind=None):
    candidates = [s.get("duration") for s in meta["streams"] if s["codec_type"] == kind]
    candidates.append(meta.get("format", {}).get("duration"))
    for x in candidates:
        try:
            d = float(x)
            if math.isfinite(d) and d > 0:
                return d
        except (TypeError, ValueError):
            pass
    raise ValueError("无法读取素材时长")


def seconds(x, name, minimum=0, maximum=None):
    v = float(x)
    if not math.isfinite(v) or v < minimum or (maximum is not None and v > maximum):
        raise ValueError(f"{name} 超出范围: {x}")
    return v


def frames(x):
    return max(1, round(x * FPS))


def ts(n):
    return f"{n / FPS:.9f}"


def existing(base, x):
    p = (base / str(x)).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"找不到素材: {p}")
    return p


def encoder():
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
            "-pix_fmt", "yuv420p", "-threads", "4"]


def intermediate():
    return encoder() + ["-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2"]


def make_voice(text, cfg, folder, i):
    mode = cfg["tts"]
    if mode == "edge":
        import edge_tts
        p = folder / f"voice{i}.mp3"
        edge_tts.Communicate(text, cfg["voice"] or "zh-CN-XiaoxiaoNeural").save_sync(str(p))
        return p
    if mode != "windows" or os.name != "nt":
        raise ValueError("Windows 离线配音仅支持 Windows；其他系统可选 edge 或导入录音。")
    p = folder / f"voice{i}.wav"
    txt = folder / f"voice{i}.txt"
    txt.write_text(text, encoding="utf-8-sig")
    script = folder / "voice.ps1"
    script.write_text(
        "param([string]$InputText,[string]$OutputWav,[string]$VoiceName)\n"
        "$ErrorActionPreference='Stop'\n"
        "Add-Type -AssemblyName System.Speech\n"
        "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer\n"
        "try {\n"
        " if ($VoiceName) { $s.SelectVoice($VoiceName) } else {\n"
        "  $v=$s.GetInstalledVoices() | Where-Object {$_.Enabled -and $_.VoiceInfo.Culture.Name -like 'zh-*'} | Select-Object -First 1\n"
        "  if (!$v) { throw 'Install a Chinese Windows SAPI voice, specify an installed voice name, or use Edge TTS.' }\n"
        "  $s.SelectVoice($v.VoiceInfo.Name)\n"
        " }\n"
        " $s.SetOutputToWaveFile($OutputWav)\n"
        " $s.Speak([IO.File]::ReadAllText($InputText))\n"
        "} finally { $s.Dispose() }\n", encoding="utf-8-sig")
    cmd = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "RemoteSigned", "-File", script, "-InputText", txt, "-OutputWav", p]
    if cfg["voice"]:
        cmd += ["-VoiceName", cfg["voice"]]
    run(cmd)
    return p


def normalize(clip, cfg, base, folder, i, w, h, log):
    path = existing(base, clip["path"])
    image = path.suffix.lower() in IMAGES
    meta = probe(path)
    if not any(s["codec_type"] == "video" for s in meta["streams"]):
        raise ValueError(f"素材没有视频轨: {path}")
    start = seconds(clip.get("start", 0), "起始时间")
    if image and start != 0:
        raise ValueError("图片起始时间必须为 0")
    available = None if image else duration(meta, "video") - start
    if not image and available < 1 / FPS:
        raise ValueError(f"起始时间超出视频: {path}")
    requested = clip.get("duration")
    d = seconds(requested if requested is not None else (3 if image else available),
                "片段时长", 1 / FPS)
    if available is not None and d > available + 0.001:
        raise ValueError(f"裁剪时长超出素材: {path}，剩余 {available:.2f} 秒")
    n = frames(d)
    if available is not None:
        n = min(n, max(1, math.floor(available * FPS + 0.001)))
    voice = None
    if clip.get("voice_file"):
        voice = existing(base, clip["voice_file"])
    elif str(clip.get("narration", "")).strip():
        log("生成口播: " + path.name)
        voice = make_voice(str(clip["narration"]), cfg, folder, i)
    if voice:
        vd = duration(probe(voice), "audio")
        required = math.ceil((vd + 0.15) * FPS)
        if image:
            n = max(n, required)
        elif required > n:
            raise ValueError(f"口播长于片段 {path.name}，请增加时长或缩短文案。")
    d = ts(n)
    src_audio = not image and any(s["codec_type"] == "audio" for s in meta["streams"])
    args = (["-loop", "1", "-framerate", str(FPS), "-i", path] if image else
            ["-ss", str(start), "-i", path])
    if not src_audio:
        args += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    source_index = 0 if src_audio else 1
    audio = (f"[{source_index}:a:0]aresample=48000,aformat=channel_layouts=stereo,"
             f"asetpts=PTS-STARTPTS,volume={cfg['source_volume']},apad,atrim=duration={d}[a0]")
    if voice:
        vi = 1 if src_audio else 2
        args += ["-i", voice]
        audio += (f";[{vi}:a:0]aresample=48000,aformat=channel_layouts=stereo,"
                  f"asetpts=PTS-STARTPTS,volume={cfg['voice_volume']},apad,atrim=duration={d}[a1];"
                  "[a0][a1]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95:level=false[a]")
        amap = "[a]"
    else:
        amap = "[a0]"
    vf = (f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
          f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps={FPS},"
          f"format=yuv420p,tpad=stop_mode=clone:stop_duration={d},setpts=PTS-STARTPTS")
    out = folder / f"clip{i}.mkv"
    log(f"处理片段 {i+1}: {path.name} ({float(d):.2f}s)")
    ff(*args, "-filter_threads", "2", "-filter_complex_threads", "1", "-vf", vf,
       "-filter_complex", audio, "-map", "0:v:0", "-map", amap,
       "-t", d, *intermediate(), out)
    return out, n


def merge(parts, cfg, folder, log):
    # Pairwise merges keep the number of simultaneously decoded 4K streams bounded.
    current, count = parts[0]
    for i, (p, n) in enumerate(parts[1:], 1):
        transition = cfg["transition"]
        overlap = min(round(cfg["transition_seconds"] * FPS), count - 1, n - 1)
        if transition == "none" or overlap < 1:
            overlap = 0
            filt = ("[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1[v][a]")
        else:
            filt = (
                "[0:v]setpts=PTS-STARTPTS,fps=30[v0];"
                "[1:v]setpts=PTS-STARTPTS,fps=30[v1];"
                f"[v0][v1]xfade=transition={transition}:duration={ts(overlap)}:"
                f"offset={ts(count-overlap)}[v];"
                f"[0:a][1:a]acrossfade=d={ts(overlap)}[a]")
        count += n - overlap
        out = folder / f"merged{i}.mkv"
        log(f"拼接 {i+1}/{len(parts)}")
        ff("-i", current, "-i", p, "-filter_complex_threads", "1",
           "-filter_complex", filt, "-map", "[v]", "-map", "[a]",
           "-t", ts(count), *intermediate(), out)
        current = out
    return current, count


def srt_time(sec):
    ms = max(0, round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def captions(cfg, base, folder, dry, total, log):
    path = folder / "captions.srt"
    if cfg["subtitles"] == "none":
        return None
    if cfg["subtitles"] == "manual":
        original = existing(base, cfg["subtitle_file"])
        path.write_text(original.read_text(encoding="utf-8-sig"), encoding="utf-8")
        return path
    from faster_whisper import WhisperModel
    log("本地识别字幕（首次使用需下载模型）")
    wav = folder / "speech.wav"
    ff("-i", dry, "-vn", "-ar", "16000", "-ac", "1", wav)
    model = WhisperModel(cfg["whisper_model"], device="cpu", compute_type="int8")
    segments, _ = model.transcribe(str(wav), language=cfg["language"] or None,
                                   vad_filter=True, beam_size=5)
    lines = []
    for seg in segments:
        end = min(total / FPS, seg.end)
        if seg.text.strip() and seg.start < end:
            lines.append(f"{len(lines)+1}\n{srt_time(seg.start)} --> {srt_time(end)}\n{seg.text.strip()}\n")
    if not lines:
        log("未识别到语音，跳过字幕。")
        return None
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def render(config, base=Path.cwd(), log=print):
    cfg = {**DEFAULT, **config}
    base = Path(base).resolve()
    for exe in ("ffmpeg", "ffprobe"):
        if not shutil.which(exe):
            raise RuntimeError(f"未找到 {exe}，请安装 FFmpeg 并加入 PATH。")
    if cfg["resolution"] not in RESOLUTIONS or cfg["orientation"] not in ("landscape", "portrait"):
        raise ValueError("分辨率/画面方向无效")
    if cfg["transition"] not in TRANSITIONS or cfg["subtitles"] not in ("none", "auto", "manual"):
        raise ValueError("转场或字幕模式无效")
    if cfg["tts"] not in ("windows", "edge"):
        raise ValueError("配音模式无效")
    for k in ("source_volume", "music_volume", "voice_volume"):
        cfg[k] = seconds(cfg[k], k, 0, 3)
    cfg["transition_seconds"] = seconds(cfg["transition_seconds"], "转场时长", 0, 5)
    if not cfg["clips"]:
        raise ValueError("请至少添加一个素材。")
    w, h = RESOLUTIONS[cfg["resolution"]]
    if cfg["orientation"] == "portrait":
        w, h = h, w
    out = (base / cfg["output"]).resolve()
    if out.suffix.lower() != ".mp4":
        raise ValueError("输出文件必须是 .mp4")
    source_paths = [existing(base, c["path"]) for c in cfg["clips"]]
    extra_paths = [existing(base, c["voice_file"]) for c in cfg["clips"] if c.get("voice_file")]
    if cfg["music"]:
        extra_paths.append(existing(base, cfg["music"]))
    if cfg["subtitles"] == "manual":
        extra_paths.append(existing(base, cfg["subtitle_file"]))
    if out in source_paths + extra_paths or out.with_suffix(".srt") in source_paths + extra_paths:
        raise ValueError("不能覆盖输入素材")
    if out.exists() and not cfg["overwrite"]:
        raise FileExistsError(f"输出已存在: {out}；改名或启用 overwrite")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ffedit-", dir=out.parent) as td:
        folder = Path(td)
        parts = [normalize(c, cfg, base, folder, i, w, h, log)
                 for i, c in enumerate(cfg["clips"])]
        dry, total = merge(parts, cfg, folder, log)
        subtitle = captions(cfg, base, folder, dry, total, log)
        if subtitle and out.with_suffix(".srt").exists() and not cfg["overwrite"]:
            raise FileExistsError("同名字幕已存在，请改输出名或启用 overwrite")
        args = ["-i", dry]
        if cfg["music"]:
            args += ["-stream_loop", "-1", "-i", existing(base, cfg["music"]),
                     "-filter_complex_threads", "1", "-filter_complex",
                     f"[1:a:0]aresample=48000,aformat=channel_layouts=stereo,volume={cfg['music_volume']}[m];"
                     "[0:a:0][m]amix=inputs=2:duration=first:normalize=0,"
                     "alimiter=limit=0.95:level=false[a]", "-map", "[a]"]
        else:
            args += ["-map", "0:a:0"]
        args += ["-map", "0:v:0"]
        if subtitle and cfg["burn_subtitles"]:
            font = cfg["subtitle_font"]
            if any(ch in font for ch in "'\\:;,[]"):
                raise ValueError("字体名称包含不支持的字符")
            args += ["-vf", f"subtitles=captions.srt:force_style='FontName={font},FontSize=18,Outline=2,MarginV=20'", *encoder()]
        else:
            args += ["-c:v", "copy"]
        target = folder / "final.mp4"
        log("导出 MP4: " + str(out))
        ff(*args, "-c:a", "aac", "-b:a", "192k", "-t", ts(total),
           "-movflags", "+faststart", target, cwd=folder)
        os.replace(target, out)
        if subtitle:
            shutil.copyfile(subtitle, out.with_suffix(".srt"))
    log("完成: " + str(out))
    return out


def main():
    parser = argparse.ArgumentParser(description="本地 FFmpeg 视频剪辑")
    parser.add_argument("config", type=Path, help="JSON 剪辑配置")
    args = parser.parse_args()
    render(json.loads(args.config.read_text(encoding="utf-8-sig")), args.config.resolve().parent)


if __name__ == "__main__":
    main()
