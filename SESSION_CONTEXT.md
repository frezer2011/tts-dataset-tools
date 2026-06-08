# SESSION CONTEXT — E:\tools

Последнее обновление: 2026-06-09

---

## Структура проекта

| Папка | Назначение |
|-------|-----------|
| `E:\tools\` | Скрипты, venv-окружения, инструменты |
| `E:\datasets\raw\рутуб\` | Сырые скачанные аудио с Rutube |
| `E:\datasets\ready\рутуб\` | Обработанные сегменты датасета |
| `E:\datasets\_tmp\` | Временные файлы пайплайна |

---

## Виртуальные окружения

| Venv | Назначение | Torch |
|------|-----------|-------|
| `venv_enhance` | Demucs htdemucs_ft | cu124 |
| `venv_clearvoice` | ClearVoice MossFormer2_SE_48K | cu124 |
| `venv_audiosep` | audio-separator + BS-RoFormer | cu124 |
| `venv_voicefixer` | VoiceFixer 0.1.3 | cu124 |
| `venv_omnivoice` | OmniVoice TTS (обучение) | — |

---

## Пайплайн (E:\datasets\pipeline.py)

Порядок обработки одного файла:
1. **ffmpeg** → WAV 22050 Hz mono
2. **BS-RoFormer** (`bsroformer_worker.py`) — выделение вокала из смеси (заменил Demucs)
3. **ClearVoice MossFormer2_SE_48K** (`clearvoice_worker.py`) — шумоподавление
4. **Silero VAD** — нарезка на фразы 2–15 сек
5. **faster-whisper large-v3** — транскрипция
6. **ruaccent** — восстановление буквы ё
7. **Omogre** — расстановка ударений (50% сегментов)
8. **JSONL** — запись датасета

Откат на Demucs: в `pipeline.py` строки 75-78, раскомментировать старые константы.

---

## Инструменты (E:\datasets\)

| Файл | Назначение |
|------|-----------|
| `pipeline.py` | Основной пайплайн обработки |
| `rutube_ui.py` | GUI скачивание + обработка с Rutube |
| `audio_review.py` | Прослушивание/удаление сегментов датасета |
| `refilter.py` | Повторная фильтрация JSONL |

---

## Инструменты (E:\tools\)

| Файл | Назначение |
|------|-----------|
| `nvafx_ui.py` | NVIDIA Audio Effects SDK UI (денойз/деревербация) |
| `nvafx_worker.py` | Воркер для NvAFX (ctypes) |
| `bsroformer_ui.py` | BS-RoFormer UI — разделение голос/фон на папке |
| `bsroformer_worker.py` | Воркер BS-RoFormer для pipeline.py |
| `voicefixer_ui.py` | VoiceFixer UI — генеративное восстановление голоса |
| `demucs_worker.py` | Старый воркер Demucs (резерв, не удалять) |
| `clearvoice_worker.py` | ClearVoice воркер |

---

## Модели

| Модель | Путь / Кэш | Назначение |
|--------|-----------|-----------|
| BS-RoFormer ep317 sdr12.9755 | `/tmp/audio-separator-models/` | Разделение вокал/фон |
| htdemucs_ft | `~/.cache/torch/hub/` | Резерв (Demucs) |
| MossFormer2_SE_48K | `venv_clearvoice` кэш | Шумоподавление |
| faster-whisper large-v3 | `E:\tools\faster-whisper-large-v3` | Транскрипция |
| NvAFX denoiser/dereverb_denoiser | `C:\Program Files\NVIDIA...\models\` | NVIDIA SDK очистка |
| VoiceFixer | `~/.cache/voicefixer/` | Генеративное восстановление |

---

## Датасет (состояние на 2026-06-09)

- **Файлов:** 21 840
- **Общая длительность:** 29 часов 53 минуты
- **Источники:** Rutube (мультфильмы, фильмы, сериалы, игры)
- **Пропущено/ошибок:** 5 358 (нет файла на диске — старые пути)

---

## Обработка очереди Rutube

Текущий статус через `rutube_ui.py`:
- 36 плейлистов + 102 фильма в очереди
- Каждый фильм → отдельная папка в `ready\рутуб\mixed_films\`
- `processed_urls.txt` в каждой out-папке отслеживает обработанные видео

---

## Планы / Будущие направления

- **Обучение TTS**: запустить после накопления достаточного датасета (цель: 50+ часов)
- **Закадровые переводчики**: Гаврилов, Михалёв и др. — через VoiceFilter отделять переводчика от оригинального голоса актёра. Инструмент не написан.
- **VoiceFixer**: тестируем как дополнительный шаг постобработки

---

## Важные детали

- GPU: RTX 3060 12GB, CUDA 12.4 (драйвер 13.2)
- `ctranslate2.get_cuda_device_count()` — проверка GPU (не torch.cuda)
- `TQDM_DISABLE=1` — обязательно для pythonw.exe приложений (иначе audio-separator возвращает [])
- audio-separator пишет только в ASCII пути — Separator(output_dir=ascii_path)
- processed_urls.txt читать с `encoding="utf-8-sig"` (PowerShell добавляет BOM)
- nvafx_ui и bsroformer_ui сохраняют в `_temp` / `_bsr_temp` — Подтвердить заменяет оригиналы
