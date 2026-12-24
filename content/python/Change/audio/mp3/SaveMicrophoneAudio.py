import os
import sys
import threading
from datetime import datetime
from shutil import which

import numpy as np
import sounddevice as sd
from pydub import AudioSegment

# ==== 可调参数 ====
SAMPLE_RATE = 16000          # 采样率，语音 16k 足够
CHANNELS = 1                 # 单声道
BLOCK_SIZE = 1024
DTYPE = "int16"

# True : 每次保存后清空缓存，下一段从此刻重新开始
# False: 每次都保存「程序启动 -> 当前」的全部音频
RESET_AFTER_SAVE = True
# =================


def sanitize(name: str) -> str:
    """去掉文件名中非法的字符"""
    for ch in '<>:"/\\|?*\n\r\t':
        name = name.replace(ch, "_")
    name = name.strip().strip(".")
    return name[:80] or "recording"


def main():
    if which("ffmpeg") is None:
        print("⚠️  未检测到 ffmpeg，pydub 导出 mp3 会失败。")
        print("   Windows: 下载 ffmpeg 加入 PATH")
        print("   macOS:   brew install ffmpeg")
        print("   Linux:   sudo apt install ffmpeg\n")

    chunks = []
    lock = threading.Lock()

    def callback(indata, frames, time_info, status):
        if status:
            print(f"[录音警告] {status}", file=sys.stderr)
        with lock:
            chunks.append(indata.copy())

    stream = sd.InputStream(
        samplerate=SAMPLE_RATE,
        channels=CHANNELS,
        dtype=DTYPE,
        blocksize=BLOCK_SIZE,
        callback=callback,
    )

    start_dt = datetime.now()
    stream.start()
    print(f"🎙️  开始录音 @ {start_dt.strftime('%Y-%m-%d %H:%M:%S')}  "
          f"({SAMPLE_RATE} Hz, 单声道)")
    print("   输入任意内容并回车 → 保存 mp3；输入 :exit 退出；Ctrl+C 中断\n")

    try:
        while True:
            try:
                user_input = input(">>> ")
            except EOFError:
                break

            if user_input.strip() == ":exit":
                print("👋 退出")
                break
            if not user_input.strip():
                continue

            end_dt = datetime.now()

            # 取出已录制的音频数据
            with lock:
                data = (np.concatenate(chunks, axis=0)
                        if chunks else
                        np.zeros((0, CHANNELS), dtype=np.int16))

            audio = AudioSegment(
                data.tobytes(),
                frame_rate=SAMPLE_RATE,
                sample_width=np.dtype(DTYPE).itemsize,
                channels=CHANNELS,
            )

            filename = (
                f"{start_dt.strftime('%Y-%m-%d-%H-%M-%S')}_"
                f"{end_dt.strftime('%Y-%m-%d-%H-%M-%S')}_"
                f"{sanitize(user_input)}.mp3"
            )
            audio.export(filename, format="mp3")
            print(f"💾 已保存：{os.path.abspath(filename)}  "
                  f"(时长 {len(audio)/1000:.1f} 秒)\n")

            if RESET_AFTER_SAVE:
                with lock:
                    chunks.clear()
                start_dt = datetime.now()

    except KeyboardInterrupt:
        print("\n⏹️  已中断")
    finally:
        try:
            stream.stop()
            stream.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()