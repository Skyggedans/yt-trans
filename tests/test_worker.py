"""Recognition worker without a graphics card: detector windows, the language decision, argument parsing."""

import io
import json
import sys
import types

import numpy as np
import pytest

from helper import language
from helper.asr import worker

SR = language.SAMPLE_RATE
WINDOW = language.WINDOW_SAMPLES


class Model:
    """WhisperModel for _detect: answers with distributions in turn and remembers what it heard."""

    def __init__(self, *answers) -> None:
        self.answers = list(answers)
        # Lengths of the excerpts given to detect_language, in order.
        self.heard: list[int] = []

    def detect_language(self, audio=None, features=None, vad_filter=False, **kwargs):
        assert vad_filter is True
        self.heard.append(audio.size)
        answer = self.answers.pop(0)

        if isinstance(answer, Exception):
            raise answer

        return answer[0][0], answer[0][1], answer


@pytest.fixture
def vad(monkeypatch):
    """VAD without silero: speech is the non-zero samples of the excerpt."""
    import faster_whisper.vad

    def speech(audio, vad_options=None, sampling_rate=16000, **kwargs):
        voiced = int(np.count_nonzero(audio))

        return [{"start": 0, "end": voiced}] if voiced else []

    monkeypatch.setattr(faster_whisper.vad, "get_speech_timestamps", speech)


def recording(seconds: float, speech: list[float]) -> np.ndarray:
    """Silence of length seconds; at the start of each window as many seconds of "speech" as in speech."""
    audio = np.zeros(int(seconds * SR), dtype="<f4")

    for offset, voiced in zip(language.probe_offsets(audio.size), speech):
        audio[offset : offset + int(voiced * SR)] = 0.1

    return audio


def test_detect_hears_only_windows_with_speech(vad):
    model = Model(*[[("sr", 0.9), ("en", 0.1)]] * 6)

    detection = worker._detect(model, recording(20 * 60, [30, 30, 30, 2, 0, 30, 30, 30]))

    assert model.heard == [WINDOW] * 6
    assert (detection.votes, detection.probed) == (6, 8)
    assert detection.language == "sr"
    assert [w[2] for w in detection.windows] == [30.0, 30.0, 30.0, 2.0, 0.0, 30.0, 30.0, 30.0]


def test_window_where_the_detector_fails_does_not_vote(vad):
    # No Serbian-family share: the outcome does not depend on BCMS_FLOOR and its calibration (task 12).
    model = Model(RuntimeError("CUDA"), *[[("en", 0.95), ("de", 0.05)]] * 7)

    detection = worker._detect(model, recording(20 * 60, [30] * 8))

    assert (detection.votes, detection.probed) == (7, 8)
    assert detection.windows[0] == (None, 0.0, 30.0)
    assert detection.language == "en"


def test_short_audio_is_one_window_on_the_same_path(vad):
    audio = np.full(20 * SR, 0.1, dtype="<f4")
    model = Model([("hr", 0.45), ("sr", 0.40), ("en", 0.15)])

    detection = worker._detect(model, audio)

    assert model.heard == [audio.size]
    assert detection.probed == 1
    # The family, not the top label: today this path returned hr 0.45.
    assert detection.language == "sr"
    assert detection.confidence == pytest.approx(0.85)


def test_audio_between_30_and_37_5_seconds_gives_whole_windows(vad):
    model = Model(*[[("sr", 0.9), ("en", 0.1)]] * 4)

    detection = worker._detect(model, np.full(int(31.25 * SR), 0.1, dtype="<f4"))

    assert model.heard == [WINDOW] * 4
    assert detection.probed == 4


def test_no_votes_means_one_pass_over_the_whole_file(vad):
    audio = recording(20 * 60, [2] * 8)
    # Ten seconds of speech in the intro, outside the windows: the windows start at second 120.
    audio[: 10 * SR] = 0.1
    model = Model([("sr", 0.8), ("en", 0.2)])

    detection = worker._detect(model, audio)

    assert model.heard == [audio.size]
    assert (detection.votes, detection.probed) == (1, 9)
    assert detection.windows[-1] == ("sr", pytest.approx(0.8), 26.0)
    assert detection.language == "sr"


def test_silent_file_gets_no_vote_and_no_model_call(vad):
    model = Model()

    detection = worker._detect(model, np.zeros(20 * 60 * SR, dtype="<f4"))

    assert model.heard == []
    assert (detection.language, detection.votes, detection.probed) == (None, 0, 9)
    assert detection.windows[-1] == (None, 0.0, 0.0)


def test_short_silent_audio_makes_no_extra_pass(vad):
    model = Model()

    detection = worker._detect(model, np.zeros(10 * SR, dtype="<f4"))

    assert model.heard == []
    assert (detection.votes, detection.probed) == (0, 1)


SERBIAN = language.Detection(
    language="sr", confidence=0.97, bcms_share=0.97, floor=False, votes=8, probed=8,
    windows=(("sr", 0.97, 25.0),) * 8,
)
ENGLISH = language.Detection(
    language="en", confidence=0.95, bcms_share=0.05, floor=False, votes=8, probed=8,
    windows=(("en", 0.95, 25.0),) * 8,
)
SILENCE = language.Detection(
    language=None, confidence=None, bcms_share=0.0, floor=False, votes=0, probed=9,
    windows=((None, 0.0, 0.0),) * 9,
)
AUDIO = np.zeros(5 * SR, dtype="<f4")


def detector_says(monkeypatch, detection) -> list[int]:
    """_detect answers with a ready Detection; the list holds the lengths of the recordings it was called on."""
    heard: list[int] = []

    def detect(model, audio):
        heard.append(audio.size)

        return detection

    monkeypatch.setattr(worker, "_detect", detect)

    return heard


def test_detector_runs_even_with_a_pin(whisper, monkeypatch):
    heard = detector_says(monkeypatch, ENGLISH)

    result = worker.transcribe(AUDIO, language="sr")

    assert heard == [AUDIO.size]
    assert whisper.kwargs["language"] == "sr"
    assert result["language"] == "sr"
    assert result["verdict"]["reason"] == "pin"
    assert result["verdict"]["detected"] == "en"
    assert result["verdict"]["note"] == "in the settings sr, by speech en"


def test_speech_outweighs_the_youtube_label(whisper, monkeypatch):
    detector_says(monkeypatch, SERBIAN)

    result = worker.transcribe(AUDIO, language="auto", hint="en-US")

    assert whisper.kwargs["language"] == "sr"
    assert (result["verdict"]["declared"], result["verdict"]["declaredBy"]) == ("en", "metadata")
    assert result["verdict"]["mismatch"] is True


@pytest.mark.parametrize(
    ("hint", "decoded", "reason"),
    [(None, "sr", "fallback"), ("en-US", "en", "hint"), ("xx-YY", "sr", "fallback")],
)
def test_without_speech_whisper_never_gets_an_empty_language(whisper, monkeypatch, hint, decoded, reason):
    detector_says(monkeypatch, SILENCE)

    result = worker.transcribe(AUDIO, language="auto", hint=hint)

    assert whisper.kwargs["language"] == decoded
    assert result["language"] == decoded
    assert result["verdict"]["reason"] == reason
    assert result["verdict"]["detected"] is None


def test_result_carries_the_verdict_and_the_windows(whisper, monkeypatch):
    detector_says(monkeypatch, SERBIAN)

    result = worker.transcribe(AUDIO, language="auto")

    assert set(result) == {
        "language", "verdict", "detection", "duration", "model", "prompt", "recovered", "cues",
    }
    assert result["detection"] == {
        "bcmsShare": 0.97,
        "votes": 8,
        "probed": 8,
        "windows": [["sr", 0.97, 25.0]] * 8,
    }
    json.dumps(result)


# ── a window the batched mode looped on ──────────────────────────────────
#
# The batched mode has no temperature fallback: a looped window is decoded once and stays
# a loop. The daemon drops the looped sentences, and with them up to thirty seconds of the
# dialogue the loop replaced. The worker decodes such a window again — see _recover_loops.

LOOP = "Evo ih, evo ih, evo ih, evo ih, evo ih, evo ih, evo ih, evo ih."
LONG = np.zeros(60 * SR, dtype="<f4")


def looped(whisper, start=10.0, end=40.0) -> None:
    """The batched pass heard the whole window as a loop: the metrics of a real one."""
    whisper.segments = [
        whisper.segment(start, end, LOOP, no_speech_prob=0.55, avg_logprob=-0.2, compression_ratio=3.1)
    ]


def test_looped_window_is_decoded_again(whisper, monkeypatch):
    detector_says(monkeypatch, SERBIAN)
    looped(whisper)
    whisper.retry = [
        whisper.segment(0.4, 2.5, "Stvarno si preteo."),
        whisper.segment(2.6, 5.0, "Ne, ljudi izlaze."),
    ]

    result = worker.transcribe(LONG, language="auto")

    # The loop is gone, the dialogue behind it is on the screen, and the times are the video's:
    # the window began at 10.0, the second pass was given a moment on each side.
    assert [(c["start"], c["end"], c["text"]) for c in result["cues"]] == [
        (pytest.approx(0.4 + 9.8), pytest.approx(2.5 + 9.8), "Stvarno si preteo."),
        (pytest.approx(2.6 + 9.8), pytest.approx(5.0 + 9.8), "Ne, ljudi izlaze."),
    ]
    assert result["recovered"] == [{"start": 10.0, "end": 40.0, "cues": 2}]


def test_the_second_pass_drops_the_seed_and_asks_for_the_fallback(whisper, monkeypatch):
    detector_says(monkeypatch, SERBIAN)
    looped(whisper)
    whisper.retry = [whisper.segment(0.0, 2.0, "Dobar dan.")]

    worker.transcribe(LONG, language="auto", prompt_names=["Kamiondžije"])

    samples, kwargs = whisper.retries[0]
    assert samples == int((40.0 + worker.LOOP_RETRY_PAD_SECONDS) * SR) - int(
        (10.0 - worker.LOOP_RETRY_PAD_SECONDS) * SR
    )
    # The seed is what a looped window repeats, and the temperature fallback is what the
    # batched mode lacks: both are the point of the second pass.
    assert kwargs["initial_prompt"] is None
    assert kwargs["temperature"] == list(worker.LOOP_RETRY_TEMPERATURES)
    assert len(kwargs["temperature"]) > 1
    assert kwargs["condition_on_previous_text"] is False
    assert kwargs["language"] == "sr"
    assert kwargs["vad_filter"] is True


def test_a_second_pass_that_loops_again_is_thrown_away(whisper, monkeypatch):
    detector_says(monkeypatch, SERBIAN)
    looped(whisper)
    whisper.retry = [whisper.segment(0.0, 30.0, LOOP, compression_ratio=3.2)]

    result = worker.transcribe(LONG, language="auto")

    # As before the second pass: the daemon drops the loop, and the window stays a hole.
    assert [c["text"] for c in result["cues"]] == [LOOP]
    assert result["recovered"] == []


def test_a_second_pass_that_hears_only_silence_is_thrown_away(whisper, monkeypatch):
    detector_says(monkeypatch, SERBIAN)
    looped(whisper)
    whisper.retry = [whisper.segment(0.0, 30.0, "Hvala.", no_speech_prob=0.95, avg_logprob=-1.4)]

    result = worker.transcribe(LONG, language="auto")

    assert [c["text"] for c in result["cues"]] == [LOOP]
    assert result["recovered"] == []


def test_a_failed_second_pass_costs_only_the_window(whisper, monkeypatch):
    detector_says(monkeypatch, SERBIAN)
    looped(whisper)
    whisper.retry_error = RuntimeError("CUDA out of memory")

    result = worker.transcribe(LONG, language="auto")

    assert [c["text"] for c in result["cues"]] == [LOOP]
    assert result["recovered"] == []


def test_windows_without_a_loop_are_not_decoded_again(whisper, monkeypatch):
    detector_says(monkeypatch, SERBIAN)
    whisper.segments = [whisper.segment(10.0, 40.0, "Dobar dan.", compression_ratio=1.4)]

    result = worker.transcribe(LONG, language="auto")

    assert whisper.retries == []
    assert result["recovered"] == []


def test_the_second_pass_is_capped(whisper, monkeypatch):
    detector_says(monkeypatch, SERBIAN)
    monkeypatch.setattr(worker, "LOOP_RETRY_LIMIT", 2)
    whisper.segments = [
        whisper.segment(i * 30.0, i * 30.0 + 30.0, LOOP, compression_ratio=3.1) for i in range(4)
    ]
    whisper.retry = [whisper.segment(0.0, 2.0, "Dobar dan.")]

    result = worker.transcribe(np.zeros(120 * SR, dtype="<f4"), language="auto")

    # Two windows were decoded again; the rest stay loops, and the daemon drops them as before.
    assert len(whisper.retries) == 2
    assert sum(c["text"] == LOOP for c in result["cues"]) == 2
    assert len(result["recovered"]) == 2


def test_unknown_pin_fails_before_the_model_loads(monkeypatch):
    import faster_whisper

    monkeypatch.setattr(faster_whisper, "WhisperModel", lambda *a, **k: pytest.fail("too early to load the model"))

    with pytest.raises(language.UnknownLanguage):
        worker.transcribe(AUDIO, language="serbian")


def test_parser_keeps_the_cli_contract():
    args = worker.build_parser().parse_args([])

    # helper/measure.py does not pass --language and counts on sr.
    assert args.language == "sr"
    assert args.hint is None
    assert (args.model, args.compute_type, args.batch_size) == (worker.DEFAULT_MODEL, "float16", 16)
    assert (args.no_vad, args.prompt_names, args.hotwords, args.pcm) == (False, None, None, None)


def test_main_refuses_an_unknown_pin_before_reading_audio(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["helper.asr.worker", "--language", "serbian"])
    monkeypatch.setattr(worker, "transcribe", lambda *a, **k: pytest.fail("must not reach recognition"))

    assert worker.main() == 2
    assert json.loads(capsys.readouterr().out) == {
        "error": 'unknown language "serbian": [asr] language in config.toml',
        "permanent": True,
    }


def test_main_forwards_the_youtube_hint_to_transcribe(monkeypatch):
    seen: dict = {}

    def transcribe(audio, **kwargs):
        seen.update(kwargs)

        return {"prompt": None, "cues": []}

    monkeypatch.setattr(sys, "argv", ["helper.asr.worker", "--hint", "sr"])
    monkeypatch.setattr(worker, "transcribe", transcribe)
    monkeypatch.setattr(
        sys,
        "stdin",
        types.SimpleNamespace(buffer=io.BytesIO(np.zeros(2 * SR, dtype="<f4").tobytes())),
    )

    assert worker.main() == 0
    assert seen["hint"] == "sr"
