"""Validators on the translator's answer: which remarks must redo the batch and which only go to the log."""

from helper.translate import validate_dual


def test_clean_pairs_have_no_remarks():
    assert validate_dual([("Dobar dan.", "Добрый день."), ("Kako si?", "Как ты?")]) == []


def test_a_russian_line_in_serbian_cyrillic_is_fatal():
    # The live case: qwen returned the source transliterated into Cyrillic instead of
    # Russian. Serbian-only letters (ј, ћ) are what gives it away.
    remarks = validate_dual([("To je ovo za, da, za, za...", "То је ово за, да, за, за...")])

    assert [(remark.fatal, "ruski" in remark.text) for remark in remarks] == [(True, True)]


def test_serbian_left_in_latin_is_fatal():
    remarks = validate_dual([("Zdravo svima.", "Zdravo svima.")])

    assert [remark.fatal for remark in remarks] == [True]


def test_an_empty_russian_line_is_fatal():
    remarks = validate_dual([("Dobar dan.", "   ")])

    assert [(remark.text, remark.fatal) for remark in remarks] == [
        ("empty ruski fields: 1 of 1", True),
    ]


def test_a_missing_montenegrin_line_is_only_a_remark():
    # The overlay falls back to the translation alone: the mode degrades but the screen does not lie.
    remarks = validate_dual([("", "Добрый день.")])

    assert [(remark.text, remark.fatal) for remark in remarks] == [
        ("empty crnogorski fields: 1 of 1", False),
    ]


def test_montenegrin_style_is_only_a_remark():
    remarks = validate_dual([("kruh i tjedan", "Хлеб и неделя")])

    assert [remark.fatal for remark in remarks] == [False]
    assert remarks[0].text.startswith("Montenegrin: Croatian lexis")


def test_drift_is_only_a_remark():
    # Each utterance has stems of its own, so a shifted output is unmistakable.
    sources = [f"aaa{i} bbb{i} ccc{i} ddd{i}" for i in range(6)]
    # Every translation landed on its neighbour's place — the alignment is broken.
    pairs = [(shifted, "Перевод") for shifted in sources[1:] + sources[:1]]

    remarks = validate_dual(pairs, sources)

    assert [remark.fatal for remark in remarks] == [False]
    assert "drifted" in remarks[0].text


def test_every_field_is_measured_by_its_own_rule():
    # A Montenegrin line full of diacritics and lowercase Latin is normal — the leak
    # detector must never be pointed at it.
    remarks = validate_dual([("Djevojka lijepo čeka, njena ćerka dođe.", "Девушка красиво ждёт.")])

    assert remarks == []
