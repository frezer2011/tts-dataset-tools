"""BS-RoFormer vocal extractor. Interface: bsroformer_worker.py in_path out_path"""
import sys, os, tempfile, shutil
import soundfile as sf
import numpy as np
import librosa
from audio_separator.separator import Separator

in_path   = sys.argv[1]
out_path  = sys.argv[2]
TARGET_SR = 22050

tmp_dir = tempfile.mkdtemp(prefix="bsr_")
try:
    sep = Separator(
        output_dir=tmp_dir,
        output_format="wav",
        log_level=30,
    )
    sep.load_model("model_bs_roformer_ep_317_sdr_12.9755.ckpt")
    outputs = sep.separate(in_path)

    vocals = next((f for f in outputs if "(Vocals)" in f), None)
    if not vocals:
        raise RuntimeError(f"No vocals in output: {outputs}")
    vocals_path = os.path.join(tmp_dir, vocals)

    audio, sr = sf.read(vocals_path, dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    if sr != TARGET_SR:
        audio = librosa.resample(audio, orig_sr=sr, target_sr=TARGET_SR)

    sf.write(out_path, audio, TARGET_SR)
    print(f"OK: {os.path.basename(out_path)}")
finally:
    shutil.rmtree(tmp_dir, ignore_errors=True)
