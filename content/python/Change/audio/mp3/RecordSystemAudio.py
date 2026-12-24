import os
import sys
import threading
from datetime import datetime
from shutil import which

import numpy as np
import soundcard as sc
from pydub import AudioSegment

# ==== 可调参数 ====
SAMPLE_RATE = 48000
CHANNELS = 2
RESET_AFTER_SAVE = True
# =================


def sanitize(name: str) -> str:
    for ch in '<>:"/\\|?*\n\r\t':
        name = name.replace(ch, "_")
    return name.strip().strip(".")[:80] or "recording"


def main():
    if which("ffmpeg") is None:
        print("⚠️  未检测到 ffmpeg，导出 mp3 会失败。请先安装 ffmpeg。")

    # 关键一步：获取默认扬声器对应的“环回麦克风”
    try:
        default_speaker = sc.default_speaker()
        # include_loopback=True 会返回一个代表扬声器输出的虚拟麦克风
        loopback_mic = sc.get_microphone(
            default_speaker.name, include_loopback=True
        )
        if loopback_mic is None:
            raise RuntimeError("未找到环回设备")
    except Exception as e:
        print(f"❌ 无法初始化环回录音设备: {e}")
        print("   请确认系统有正在使用的默认输出设备（扬声器/耳机）。")
        return

    print(f"✅ 已连接环回音频源: {loopback_mic.name}")
    print(f"   （对应输出设备: {default_speaker.name}）")

    chunks = []
    lock = threading.Lock()
    stop_event = threading.Event()

    def recorder_worker():
        # 使用 soundcard 的 recorder 上下文进行持续录制
        with loopback_mic.recorder(samplerate=SAMPLE_RATE, channels=CHANNELS) as rec:
            while not stop_event.is_set():
                # 每次录一小块，持续累积
                data = rec.record(numframes=SAMPLE_RATE // 10)  # 约 100ms
                if data is not None and len(data) > 0:
                    with lock:
                        chunks.append(data.copy())

    recorder_thread = threading.Thread(target=recorder_worker, daemon=True)
    recorder_thread.start()

    start_dt = datetime.now()
    print(f"🎙️  开始录制系统声音 @ {start_dt.strftime('%Y-%m-%d %H:%M:%S')}")
    print("   输入任意内容并回车 → 保存 mp3；输入 :exit 退出；Ctrl+C 中断\n")

    try:
        while True:
            try:
                user_input = input(">>> ")
            except EOFError:
                break
            if user_input.strip() == ":exit":
                break
            if not user_input.strip():
                continue

            end_dt = datetime.now()

            with lock:
                if not chunks:
                    print("⚠️  这段时间没有录到音频（系统可能没有播放声音）。")
                    if RESET_AFTER_SAVE:
                        chunks.clear()
                        start_dt = datetime.now()
                    continue
                data = np.concatenate(chunks, axis=0)

            # soundcard 返回的是 float32 [-1, 1]，pydub 需要 int16
            audio_int16 = (data * 32767).astype(np.int16)
            audio = AudioSegment(
                audio_int16.tobytes(),
                frame_rate=SAMPLE_RATE,
                sample_width=2,  # int16 是 2 字节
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
        stop_event.set()
        recorder_thread.join(timeout=2)


if __name__ == "__main__":
    main()