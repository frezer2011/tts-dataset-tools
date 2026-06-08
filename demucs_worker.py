"""Запускается через venv_enhance — demucs на GPU."""
import sys
import numpy as np
import soundfile as sf
import torch
import scipy.signal as sps
from demucs.pretrained import get_model
from demucs.apply import apply_model

in_path, out_path = sys.argv[1], sys.argv[2]
TARGET_SR = 22050

model = get_model("htdemucs_ft")
model.eval()

audio_np, sr = sf.read(in_path, dtype="float32")


def run_pass(audio_np, sr):
    a = audio_np
    if a.ndim == 1:
        a = np.stack([a, a])
    else:
        a = a.T
    if sr != model.samplerate:
        new_len = int(a.shape[1] * model.samplerate / sr)
        a = np.stack([sps.resample(ch, new_len) for ch in a])
    t = torch.from_numpy(a).float()
    with torch.no_grad():
        sources = apply_model(model, t.unsqueeze(0), device="cuda", shifts=1)[0]
    vocals_idx = model.sources.index("vocals")
    return sources[vocals_idx].mean(0).numpy(), model.samplerate


vocals, sr_d = run_pass(audio_np, sr)

sos = sps.butter(4, [80 / (sr_d / 2), 7500 / (sr_d / 2)], btype="band", output="sos")
vocals = sps.sosfilt(sos, vocals)

target_len = int(len(vocals) * TARGET_SR / sr_d)
vocals = sps.resample(vocals, target_len)
sf.write(out_path, vocals, TARGET_SR)
