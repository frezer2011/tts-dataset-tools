"""Запускается через venv_clearvoice — ClearerVoice MossFormer2_SE_48K на одном файле."""
import sys, os, warnings
warnings.filterwarnings("ignore")

os.chdir(r"E:\tools")  # checkpoints/ должна быть здесь

in_path  = sys.argv[1]
out_path = sys.argv[2]

import numpy as np
import soundfile as sf
from clearvoice import ClearVoice

cv = ClearVoice(task="speech_enhancement", model_names=["MossFormer2_SE_48K"])
result = cv(input_path=in_path, online_write=False)

if isinstance(result, dict):
    wav = list(result.values())[0]
else:
    wav = result

wav = np.array(wav).squeeze()
if wav.ndim > 1:
    wav = wav[0]

sf.write(out_path, wav, 48000)
