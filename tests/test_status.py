"""helper/status.py: what the daemon is doing, as the status command shows it."""

from helper import status


def test_every_stage_reads_as_a_word():
    assert status.describe({"stage": "asr"}) == ("recognizing", "")
    assert status.describe({"stage": "fetching"}) == ("downloading", "")
    assert status.describe(
        {"stage": "translating", "total": 683, "translated": 12}
    ) == ("translating", "12/683")
    # Waiting for the card is not work: the word says what it waits for.
    assert status.describe({"stage": "queued", "waiting": "gpu"}) == ("queued (gpu)", "")
    assert status.describe({"stage": "queued"}) == ("queued", "")


def test_work_stands_above_the_line():
    jobs = [
        {"videoId": "queuedxxxxx", "stage": "queued", "waiting": "gpu"},
        {"videoId": "workingxxxx", "stage": "asr"},
        {"videoId": "donexxxxxxx", "stage": "done"},
    ]

    lines = status.rows(jobs)
    found = [line for line in lines if "xxxx" in line]

    assert found[0].startswith("recognizing")
    assert found[1].startswith("queued (gpu)")


def test_done_is_left_out_until_it_is_asked_for():
    jobs = [
        {"videoId": "done0000000", "stage": "done"},
        {"videoId": "working0000", "stage": "translating", "total": 2, "translated": 1},
    ]

    lines = status.rows(jobs)

    assert any("working0000" in line for line in lines)
    assert not any("done0000000" in line for line in lines)
    assert any("done0000000" in line for line in status.rows(jobs, show_all=True))


def test_the_status_asks_where_the_daemon_listens():
    port = status.PORT

    assert status.base_url({}) == f"http://127.0.0.1:{port}"
    # "Everywhere" is not an address to connect to.
    assert status.base_url({"host": "0.0.0.0"}) == f"http://127.0.0.1:{port}"
    assert status.base_url({"host": "192.168.1.5"}) == f"http://192.168.1.5:{port}"
    assert status.base_url(
        {"tls_cert": "server.crt", "tls_key": "server.key"}
    ) == f"https://127.0.0.1:{port}"


def test_the_command_prints_the_work_and_the_line(monkeypatch, capsys):
    answers = {
        "/v1/jobs": {
            "jobs": [
                {"videoId": "abcdefghijk", "stage": "asr", "title": "one"},
                {"videoId": "lmnopqrstuv", "stage": "done", "title": "two"},
            ]
        },
        "/v1/health": {"gpu": {"free_mib": 756, "busy": False}},
    }

    monkeypatch.setattr(
        status, "get_json", lambda url, context, pin: next(
            body for suffix, body in answers.items() if url.endswith(suffix)
        )
    )

    assert status.main([]) == 0

    out = capsys.readouterr().out
    assert "2 jobs, 1 done" in out
    assert "free 756 MiB" in out
    assert "abcdefghijk" in out
    # The finished one is in the count, not in the list.
    assert "lmnopqrstuv" not in out


def test_a_daemon_without_the_endpoint_is_not_a_silent_one(monkeypatch, capsys):
    # An old build answers 404 with a JSON body; without checking the status
    # that body would read as "no jobs", and the command would lie calmly.
    def old(url, context, pin):
        raise ValueError("HTTP 404 on /v1/jobs")

    monkeypatch.setattr(status, "get_json", old)

    assert status.main([]) == 1

    err = capsys.readouterr().err
    assert "404" in err
    assert "no daemon" not in err


def test_the_command_reports_a_silent_daemon(monkeypatch, capsys):
    def dead(url, context, pin):
        raise OSError("connection refused")

    monkeypatch.setattr(status, "get_json", dead)

    assert status.main([]) == 1

    assert "no daemon" in capsys.readouterr().err
