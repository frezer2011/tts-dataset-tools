"""NVIDIA Audio Effects SDK — denoiser+dereverb на одном файле.
Использует: dereverb_denoiser_48k.trtpkg (убирает шум и эхо/реверб).
Аргументы: in_path out_path [intensity 0.0-1.0, default=1.0]
"""
import sys, os, ctypes, numpy as np, soundfile as sf, librosa

SDK_DIR   = r"C:\Program Files\NVIDIA Corporation\NVIDIA Audio Effects SDK"
MODEL_DIR = os.path.join(SDK_DIR, "models")
SDK_DLL   = os.path.join(SDK_DIR, "NVAudioEffects.dll")

# Добавляем SDK в PATH чтобы подтянулись зависимые DLL
os.add_dll_directory(SDK_DIR)
dll = ctypes.CDLL(SDK_DLL)

# Типы
NvAFX_Handle   = ctypes.c_void_p
NvAFX_Status   = ctypes.c_int
c_float_p      = ctypes.POINTER(ctypes.c_float)
c_float_pp     = ctypes.POINTER(c_float_p)

# Прототипы функций
dll.NvAFX_CreateEffect.argtypes  = [ctypes.c_char_p, ctypes.POINTER(NvAFX_Handle)]
dll.NvAFX_CreateEffect.restype   = NvAFX_Status
dll.NvAFX_SetString.argtypes     = [NvAFX_Handle, ctypes.c_char_p, ctypes.c_char_p]
dll.NvAFX_SetString.restype      = NvAFX_Status
dll.NvAFX_SetFloat.argtypes      = [NvAFX_Handle, ctypes.c_char_p, ctypes.c_float]
dll.NvAFX_SetFloat.restype       = NvAFX_Status
dll.NvAFX_SetU32.argtypes        = [NvAFX_Handle, ctypes.c_char_p, ctypes.c_uint32]
dll.NvAFX_SetU32.restype         = NvAFX_Status
dll.NvAFX_GetU32.argtypes        = [NvAFX_Handle, ctypes.c_char_p, ctypes.POINTER(ctypes.c_uint32)]
dll.NvAFX_GetU32.restype         = NvAFX_Status
dll.NvAFX_Load.argtypes          = [NvAFX_Handle]
dll.NvAFX_Load.restype           = NvAFX_Status
dll.NvAFX_Run.argtypes           = [NvAFX_Handle, c_float_pp, c_float_pp, ctypes.c_uint32, ctypes.c_uint32]
dll.NvAFX_Run.restype            = NvAFX_Status
dll.NvAFX_DestroyEffect.argtypes = [NvAFX_Handle]
dll.NvAFX_DestroyEffect.restype  = NvAFX_Status

TARGET_SR = 48000

def check(status, name=""):
    if status != 0:
        raise RuntimeError(f"NvAFX error {status} in {name}")


def process(in_path, out_path, intensity=1.0):
    # Читаем и конвертируем в 48k mono
    audio, sr = sf.read(in_path, dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    if sr != TARGET_SR:
        audio = librosa.resample(audio, orig_sr=sr, target_sr=TARGET_SR)

    # Создаём эффект dereverb_denoiser
    handle = NvAFX_Handle()
    check(dll.NvAFX_CreateEffect(b"denoiser", ctypes.byref(handle)), "CreateEffect")

    model_path = os.path.join(MODEL_DIR, "denoiser_48k.trtpkg").encode()
    check(dll.NvAFX_SetString(handle, b"model_path", model_path), "SetString model")
    check(dll.NvAFX_SetFloat(handle, b"intensity_ratio", ctypes.c_float(intensity)), "SetFloat intensity")
    check(dll.NvAFX_Load(handle), "Load")

    # Узнаём размер фрейма
    frame_size = ctypes.c_uint32(0)
    check(dll.NvAFX_GetU32(handle, b"num_input_samples_per_frame", ctypes.byref(frame_size)), "GetU32 frame")
    frame_size = frame_size.value

    # Повторяем начало аудио как прогрев — модель не срезает начало фразы
    warmup = frame_size * 8
    prefix = np.tile(audio[:frame_size], 8)
    audio = np.concatenate([prefix, audio])

    # Дополняем до кратного frame_size
    pad = (-len(audio)) % frame_size
    if pad:
        audio = np.append(audio, np.zeros(pad, dtype=np.float32))

    out_audio = np.zeros_like(audio)

    for i in range(0, len(audio), frame_size):
        in_chunk  = audio[i:i+frame_size].copy()
        out_chunk = np.zeros(frame_size, dtype=np.float32)

        in_ptr  = in_chunk.ctypes.data_as(c_float_p)
        out_ptr = out_chunk.ctypes.data_as(c_float_p)

        in_pp  = ctypes.cast(ctypes.byref(in_ptr),  c_float_pp)
        out_pp = ctypes.cast(ctypes.byref(out_ptr), c_float_pp)

        check(dll.NvAFX_Run(handle, in_pp, out_pp, frame_size, 1), "Run")
        out_audio[i:i+frame_size] = out_chunk

    dll.NvAFX_DestroyEffect(handle)

    # Убираем паддинг и warmup
    out_audio = out_audio[warmup:]
    if pad:
        out_audio = out_audio[:-pad]
    sf.write(out_path, out_audio, TARGET_SR)


if __name__ == "__main__":
    in_path   = sys.argv[1]
    out_path  = sys.argv[2]
    intensity = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
    process(in_path, out_path, intensity)
    print(f"OK: {os.path.basename(out_path)}")
