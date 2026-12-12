"""Procedural cartoon SFX synthesizer (0 THB, zero external audio files, NO BGM).

Inspired by the proven numpy/scipy SFX recipes from tum2d_engine/ep15_wrong_wave/mix_audio.py.
"""
from __future__ import annotations

import numpy as np

SR = 44100


def _tone(freq: float, dur: float, amp: float, decay: float) -> np.ndarray:
    t = np.linspace(0.0, dur, int(SR * dur), endpoint=False)
    return amp * (np.sin(2 * np.pi * freq * t) + 0.30 * np.sin(4 * np.pi * freq * t)) * np.exp(-t * decay)


def _marimba_ring_burst(amp: float = 0.17) -> np.ndarray:
    notes = [
        (1046.5, 0.10),
        (1318.5, 0.10),
        (1568.0, 0.10),
        (2093.0, 0.16),
        (1568.0, 0.10),
        (2093.0, 0.22),
    ]
    segs = []
    for f, d in notes:
        t = np.linspace(0.0, d, int(SR * d), endpoint=False)
        env = np.minimum(1.0, t / 0.006) * np.exp(-t * 14.0)
        w = (0.72 * np.sin(2 * np.pi * f * t) + 0.28 * np.sin(6 * np.pi * f * t)) * env
        vib = 0.15 * np.sin(2 * np.pi * 155.0 * t)
        segs.append(amp * (w + vib))
    return np.concatenate(segs)


def synthesize_sfx(kind: str, dur: float, seed: int = 2026) -> np.ndarray:
    """Return a mono float64 waveform of length `dur` seconds at 44.1 kHz."""
    rng = np.random.default_rng(seed)
    n = int(SR * max(0.8, dur))
    out = np.zeros(n, dtype=np.float64)

    def put(sig: np.ndarray, pos_sec: float) -> None:
        idx = int(pos_sec * SR)
        if 0 <= idx < n:
            e = min(n, idx + len(sig))
            out[idx:e] += sig[: e - idx]

    if kind == "sparkle_shock":
        put(_tone(1174.7, 0.14, 0.13, 14), 0.02)
        put(_tone(1568.0, 0.18, 0.13, 12), 0.12)
        flip = max(0.8, dur * 0.55)
        ts = np.linspace(0, 0.18, int(SR * 0.18), endpoint=False)
        scratch = (
            0.16
            * np.sign(np.sin(2 * np.pi * np.cumsum(np.linspace(900, 210, len(ts))) / SR))
            * np.exp(-ts * 8)
        )
        put(scratch, flip)
        tb = np.linspace(0, 0.26, int(SR * 0.26), endpoint=False)
        boom = 0.24 * np.sin(2 * np.pi * np.cumsum(np.linspace(170, 48, len(tb))) / SR) * np.exp(-tb * 10)
        put(boom, flip + 0.05)

    elif kind == "slap_punch":
        sw_pos = max(0.4, dur * 0.40)
        ts = np.linspace(0, 0.15, int(SR * 0.15), endpoint=False)
        swoosh = 0.12 * rng.standard_normal(len(ts)) * np.sin(np.pi * ts / 0.15)
        put(swoosh, sw_pos)
        slap_pos = max(0.8, dur * 0.65)
        tl = np.linspace(0, 0.075, int(SR * 0.075), endpoint=False)
        slap = 0.26 * rng.standard_normal(len(tl)) * np.exp(-tl * 55)
        slap += 0.18 * np.sin(2 * np.pi * 240 * tl) * np.exp(-tl * 45)
        put(slap, slap_pos)

    elif kind == "pop_cool":
        put(_tone(987.8, 0.09, 0.13, 18), 0.12)
        put(_tone(1318.5, 0.12, 0.13, 16), 0.21)

    elif kind == "phone_ring":
        put(_marimba_ring_burst(0.17), min(0.45, dur * 0.2))
        if dur > 2.2:
            put(_marimba_ring_burst(0.15), min(1.55, dur * 0.52))

    elif kind == "elevator_ding":
        put(_tone(1568.0, 0.30, 0.15, 7), 0.10)
        put(_tone(2349.3, 0.24, 0.10, 9), 0.10)
        put(_tone(1318.5, 0.12, 0.13, 16), max(0.6, dur * 0.74))
        put(_tone(1760.0, 0.18, 0.13, 12), max(0.72, dur * 0.74 + 0.10))

    elif kind == "record_scratch":
        pos = max(0.3, dur * 0.45)
        ts = np.linspace(0, 0.22, int(SR * 0.22), endpoint=False)
        freq_sweep = np.concatenate([np.linspace(1100, 180, len(ts) // 2), np.linspace(180, 750, len(ts) - len(ts) // 2)])
        scratch = 0.18 * np.sign(np.sin(2 * np.pi * np.cumsum(freq_sweep) / SR)) * np.exp(-ts * 7)
        put(scratch, pos)

    elif kind == "swoosh_zoom":
        ts = np.linspace(0, 0.22, int(SR * 0.22), endpoint=False)
        noise = rng.standard_normal(len(ts))
        # Simple low-pass smoothing for airy whoosh
        kernel = np.ones(18) / 18.0
        whoosh = np.convolve(noise, kernel, mode="same") * np.sin(np.pi * ts / 0.22) * 0.24
        put(whoosh, 0.04)

    elif kind == "awkward_chime":
        put(_tone(659.25, 0.16, 0.12, 12), 0.15)
        put(_tone(622.25, 0.26, 0.13, 8), 0.32)

    elif kind == "dramatic_boom":
        pos = max(0.25, dur * 0.35)
        tb = np.linspace(0, 0.42, int(SR * 0.42), endpoint=False)
        boom = 0.30 * np.sin(2 * np.pi * np.cumsum(np.linspace(190, 42, len(tb))) / SR) * np.exp(-tb * 6.5)
        put(boom, pos)

    elif kind == "notification_ping":
        # Classic Thai chat app double-pop notification!
        put(_tone(1396.9, 0.10, 0.16, 20), 0.18)
        put(_tone(1760.0, 0.16, 0.16, 14), 0.27)
        if dur > 2.0:
            put(_tone(1396.9, 0.09, 0.14, 20), dur * 0.62)
            put(_tone(1760.0, 0.15, 0.14, 14), dur * 0.62 + 0.09)

    else:
        put(_tone(1174.7, 0.12, 0.12, 16), 0.08)

    return out
