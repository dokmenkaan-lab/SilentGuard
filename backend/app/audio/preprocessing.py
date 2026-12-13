"""Shared audio loading, validation, and 16 kHz mono preprocessing."""
from __future__ import annotations

import io
import math
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

TARGET_SAMPLE_RATE = 16000
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

_TEXT_PREFIXES = (b"<html", b"<!doctype", b"<?xml", b"{", b"[")


class AudioValidationError(ValueError):
    """Raised when uploaded audio is malformed, oversized, or unsupported."""


def validate_and_decode_audio(raw_bytes: bytes, max_bytes: int = MAX_UPLOAD_BYTES) -> tuple[np.ndarray, int]:
    """Validate raw audio bytes and decode to mono float32 waveform at original sample rate."""
    if not raw_bytes:
        raise AudioValidationError("Empty audio payload.")
    if len(raw_bytes) > max_bytes:
        raise AudioValidationError(f"Audio file exceeds {max_bytes // (1024 * 1024)} MB limit.")

    head = raw_bytes[:64].lstrip().lower()
    if any(head.startswith(p) for p in _TEXT_PREFIXES):
        raise AudioValidationError("Rejected non-audio text/HTML/JSON payload masquerading as audio.")

    try:
        data, sr = sf.read(io.BytesIO(raw_bytes), dtype="float32", always_2d=True)
    except Exception as exc:
        raise AudioValidationError(f"Unsupported or corrupted audio format: {exc}") from exc

    if data.size == 0 or sr <= 0:
        raise AudioValidationError("Decoded audio contains zero samples.")

    mono = np.mean(data, axis=1).astype(np.float32)
    return mono, int(sr)


def resample_to_16k(waveform: np.ndarray, orig_sr: int) -> np.ndarray:
    """Resample mono float32 waveform to 16 kHz for YAMNet."""
    if orig_sr == TARGET_SAMPLE_RATE:
        out = waveform.astype(np.float32, copy=False)
    else:
        g = math.gcd(orig_sr, TARGET_SAMPLE_RATE)
        up = TARGET_SAMPLE_RATE // g
        down = orig_sr // g
        out = resample_poly(waveform, up, down).astype(np.float32)
    return np.clip(out, -1.0, 1.0)


def preprocess_audio_bytes(raw_bytes: bytes) -> tuple[np.ndarray, dict]:
    """Decode, validate, and resample audio bytes to 16 kHz mono."""
    mono, orig_sr = validate_and_decode_audio(raw_bytes)
    wav_16k = resample_to_16k(mono, orig_sr)
    rms = float(np.sqrt(np.mean(np.square(wav_16k)))) if wav_16k.size else 0.0
    duration_sec = float(wav_16k.size / TARGET_SAMPLE_RATE)
    meta = {
        "orig_sample_rate": orig_sr,
        "target_sample_rate": TARGET_SAMPLE_RATE,
        "duration_sec": round(duration_sec, 3),
        "rms": round(rms, 6),
        "is_silence": rms < 1e-4,
    }
    return wav_16k, meta


def load_audio_file(path: str) -> tuple[np.ndarray, dict]:
    """Load an audio file from disk using the identical byte-validation pipeline."""
    with open(path, "rb") as f:
        return preprocess_audio_bytes(f.read())
