from functools import lru_cache

from faster_whisper import WhisperModel

from . import config

# Whisper writes Chinese in whichever script it likes; show it in the one the
# person reads, going by the app's language when they recorded.
_SCRIPT = {"zh-TW": "s2twp", "zh-CN": "t2s"}


@lru_cache(maxsize=1)
def _model() -> WhisperModel:
    # int8 on CPU; nobody is waiting at 3 AM.
    return WhisperModel(config.WHISPER_MODEL, device="cpu", compute_type="int8")


@lru_cache(maxsize=2)
def _converter(conversion: str):
    import opencc  # only the nap needs it

    return opencc.OpenCC(conversion)


def transcribe(path: str, locale: str | None = None) -> tuple[str, float, str]:
    """Return (transcript, audio duration in seconds, language Whisper heard)."""
    segments, info = _model().transcribe(path, vad_filter=True, beam_size=1)
    parts = [s.text.strip() for s in segments]  # a generator: read it once
    # Chinese has no spaces between words, so its segments join without one.
    text = ("" if info.language == "zh" else " ").join(parts).strip()
    if info.language == "zh":
        if conversion := _SCRIPT.get(locale or ""):
            text = _converter(conversion).convert(text)
    return text, float(info.duration), info.language
