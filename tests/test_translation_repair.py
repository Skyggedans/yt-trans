"""A batch whose Russian line came back broken is redone in smaller pieces, and only then marked failed."""

from helper import jobs
from helper.jobs import JobCue

VIDEO = "repair000001"
# Serbian Cyrillic: the leak detector's fatal case.
BROKEN = "То је ово за, да, за, за..."


def job_with(manager, sources):
    job = manager.get_or_create(VIDEO, "ru", True)
    job.cues = [
        JobCue(index=i, start=2.0 * i, end=2.0 * i + 2, src=src)
        for i, src in enumerate(sources)
    ]

    return job


async def translate(runner, lease, job):
    async with lease.acquire(0) as held:
        await runner._translate(job, held)


async def test_a_batch_that_came_back_in_serbian_is_split_until_it_translates(
    manager, pipeline, monkeypatch
):
    calls = []

    def translate_dual(batch, model, **kwargs):
        calls.append(len(batch.cues))

        if len(batch.cues) > 4:
            return [(f"cnr {cue}", BROKEN) for cue in batch.cues]

        return [(f"cnr {cue}", f"Перевод {n}") for n, cue in enumerate(batch.cues, 1)]

    monkeypatch.setattr(jobs, "translate_dual", translate_dual)
    job = job_with(manager, [f"Dobar dan {i}." for i in range(8)])

    await translate(pipeline.runner, pipeline.lease, job)

    # Eight cues is one batch; it came back broken and was redone as two halves.
    assert calls == [8, 4, 4]
    assert all(cue.lines and not cue.failed for cue in job.cues)
    assert [cue.lines for cue in job.cues] == [[f"Перевод {n}"] for n in (1, 2, 3, 4)] * 2


async def test_a_cue_that_stays_broken_alone_is_marked_failed(
    manager, pipeline, monkeypatch
):
    calls = []

    def translate_dual(batch, model, **kwargs):
        calls.append(len(batch.cues))

        return [
            (f"cnr {cue}", BROKEN if "Kume" in cue else "Перевод") for cue in batch.cues
        ]

    monkeypatch.setattr(jobs, "translate_dual", translate_dual)
    job = job_with(manager, ["Dobar dan.", "Kume, ovo je za, za, za."])

    await translate(pipeline.runner, pipeline.lease, job)

    # The pair failed as a whole; each cue then got an attempt of its own, and the broken
    # one is marked failed with the source text instead of a wrong Russian line.
    assert calls == [2, 1, 1]
    good, bad = job.cues
    assert (good.lines, good.failed) == (["Перевод"], False)
    assert (bad.lines, bad.failed) == ([bad.src], True)


async def test_a_montenegrin_style_remark_does_not_redo_the_batch(
    manager, pipeline, monkeypatch
):
    calls = []

    def translate_dual(batch, model, **kwargs):
        calls.append(len(batch.cues))
        # Croatian lexis trips the Montenegrin check; the Russian line is fine.
        return [(f"kruh i tjedan {cue}", "Перевод") for cue in batch.cues]

    monkeypatch.setattr(jobs, "translate_dual", translate_dual)
    job = job_with(manager, ["Dobar dan.", "Kako si?", "Šta ima?"])

    await translate(pipeline.runner, pipeline.lease, job)

    assert calls == [3]
    assert all(cue.lines and not cue.failed for cue in job.cues)
