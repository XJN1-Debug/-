"""Generate synthetic clips and exercise trim, still image, crossfade and BGM.
No downloads, voices or real media required. Run: python smoke_test.py
"""
import tempfile
from pathlib import Path
from editor import ff, probe, render

with tempfile.TemporaryDirectory() as td:
    p = Path(td)
    ff("-f", "lavfi", "-i", "testsrc2=size=320x180:rate=30",
       "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
       "-t", "2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", p/"video.mp4")
    ff("-f", "lavfi", "-i", "color=blue:size=320x180",
       "-frames:v", "1", "-threads", "1", p/"still.png")
    ff("-f", "lavfi", "-i", "sine=frequency=220:sample_rate=48000", "-t", "1", p/"music.wav")
    out = render({"clips":[{"path":"video.mp4","start":0.5,"duration":1},
                            {"path":"still.png","duration":1}],
                  "music":"music.wav", "transition":"fade", "transition_seconds":0.3,
                  "output":"result.mp4"}, p)
    meta = probe(out)
    v = next(s for s in meta["streams"] if s["codec_type"] == "video")
    assert (v["width"], v["height"]) == (1920, 1080)
    assert any(s["codec_type"] == "audio" for s in meta["streams"])
    assert abs(float(meta["format"]["duration"]) - 1.7) < 0.15, meta
    print("Smoke test passed.")
