"""Testes para o WhisperSTTProcessor (ASR offline gratuito para PT-BR)."""

from __future__ import annotations

import asyncio

from pipecat.frames.frames import InputAudioRawFrame, TranscriptionFrame

from ainex_core.bot import WhisperSTTProcessor

SAMPLE_RATE = 16000
FRAME_MS = 20
FRAME_SAMPLES = int(SAMPLE_RATE * FRAME_MS / 1000)  # 320 amostras por frame de 20ms


def _make_silence_frame() -> InputAudioRawFrame:
    """Gera um frame de áudio silencioso (PCM 16-bit)."""
    pcm = b"\x00\x00" * FRAME_SAMPLES
    return InputAudioRawFrame(audio=pcm, sample_rate=SAMPLE_RATE, num_channels=1)


def _make_tone_frame(
    freq_hz: float = 440.0, amplitude: float = 0.3
) -> InputAudioRawFrame:
    """Gera um frame com um tom senoidal (simula fala com energia acima do threshold)."""
    import numpy as np

    t = np.arange(FRAME_SAMPLES) / SAMPLE_RATE
    wave = (amplitude * np.sin(2 * np.pi * freq_hz * t)).astype(np.float32)
    pcm16 = (wave * 32767).astype(np.int16)
    return InputAudioRawFrame(
        audio=pcm16.tobytes(), sample_rate=SAMPLE_RATE, num_channels=1
    )


class _FrameCollector:
    """Wraps push_frame para capturar TranscriptionFrames emitidos pelo processador."""

    def __init__(self, processor: WhisperSTTProcessor):
        self._processor = processor
        self._original_push = processor.push_frame
        self.frames: list[TranscriptionFrame] = []

    def install(self):
        async def _capture(frame, direction=None):
            if isinstance(frame, TranscriptionFrame):
                self.frames.append(frame)
            return await self._original_push(frame, direction)

        self._processor.push_frame = _capture

    def uninstall(self):
        self._processor.push_frame = self._original_push


async def _run_frames(processor, frames):
    for f in frames:
        await processor.process_frame(f, None)


def test_silence_does_not_transcribe():
    """Áudio silencioso não deve gerar TranscriptionFrame."""
    processor = WhisperSTTProcessor(model_name="tiny", language="pt")
    collector = _FrameCollector(processor)
    collector.install()
    try:
        asyncio.run(
            _run_frames(
                processor,
                [_make_silence_frame() for _ in range(40)],
            )
        )
    finally:
        collector.uninstall()
    assert len(collector.frames) == 0


def test_too_short_audio_is_ignored():
    """Áudio muito curto (< 0.3s, abaixo de 15 frames) não deve gerar transcrição."""
    processor = WhisperSTTProcessor(model_name="tiny", language="pt")
    collector = _FrameCollector(processor)
    collector.install()
    try:
        frames = [_make_tone_frame() for _ in range(2)] + [
            _make_silence_frame() for _ in range(40)
        ]
        asyncio.run(_run_frames(processor, frames))
    finally:
        collector.uninstall()
    assert len(collector.frames) == 0


def test_transcription_frame_is_finalized():
    """Qualquer TranscriptionFrame emitido deve ter finalized=True."""
    processor = WhisperSTTProcessor(model_name="tiny", language="pt")
    collector = _FrameCollector(processor)
    collector.install()
    try:
        frames = [_make_tone_frame() for _ in range(15)] + [
            _make_silence_frame() for _ in range(40)
        ]
        asyncio.run(_run_frames(processor, frames))
    finally:
        collector.uninstall()
    for tf in collector.frames:
        assert tf.finalized is True


def test_processor_passthrough_non_audio_frames():
    """Frames que não são InputAudioRawFrame devem ser passados adiante inalterados."""
    processor = WhisperSTTProcessor(model_name="tiny", language="pt")
    captured: list[TranscriptionFrame] = []
    original_push = processor.push_frame

    async def _capture(frame, direction=None):
        captured.append(frame)
        return await original_push(frame, direction)

    processor.push_frame = _capture

    tf = TranscriptionFrame(
        text="teste", user_id="user-1", timestamp="2024-01-01T00:00:00Z", finalized=True
    )
    asyncio.run(processor.process_frame(tf, None))

    processor.push_frame = original_push
    assert captured == [tf]
