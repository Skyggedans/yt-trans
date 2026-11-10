"""What the daemon is doing right now: which video is being recognized or translated.

    python3 -m helper.status             # one look
    watch -n 2 python3 -m helper.status  # live

It asks the daemon itself, at the address from its own config, so it works both
over http and over https. Over https the daemon's certificate is pinned to the
one the config names: the project's own CA lacks the key identifier extension
OpenSSL insists on nowadays, and the pin is stricter than the chain anyway.
`--all` also shows the finished jobs, which are hidden by default.

The daemon package is deliberately not imported: helper.config lays out the
caches and preloads CUDA, and a status look must stay cheap — especially when
the card is exactly what is stuck.
"""

from __future__ import annotations

import http.client
import json
import os
import ssl
import sys
import tomllib
from pathlib import Path
from urllib.parse import urlsplit

# The same environment overrides the daemon itself honors.
CONFIG_DIR = Path(os.environ.get("YT_TRANS_CONFIG", Path.home() / ".config" / "yt-trans"))
CONFIG_PATH = CONFIG_DIR / "config.toml"
PORT = int(os.environ.get("YT_TRANS_PORT", "8756"))

# What a person cares about, in that order: work first, then the line, then the rest.
ORDER = ["probing", "fetching", "asr", "translating", "queued", "paused", "error", "done"]

# Stages as words, not as the daemon's names: "asr" and "probing" are jargon.
STAGE_WORDS = {
    "probing": "reading",
    "fetching": "downloading",
    "asr": "recognizing",
    "translating": "translating",
    "queued": "queued",
    "paused": "paused",
    "error": "error",
    "done": "done",
}

TITLE_WIDTH = 60


def server_settings(path: Path = CONFIG_PATH) -> dict:
    """Only the [server] section: where the daemon listens and whether it has TLS."""
    if not path.exists():
        return {}

    return tomllib.loads(path.read_text(encoding="utf-8")).get("server", {})


def base_url(server: dict) -> str:
    host = server.get("host") or "127.0.0.1"

    # "Everywhere" is not an address to connect to: the daemon on 0.0.0.0 is
    # also on the loopback, and that is where we ask.
    if host in ("0.0.0.0", "::"):
        host = "127.0.0.1"

    scheme = "https" if (server.get("tls_cert") and server.get("tls_key")) else "http"

    return f"{scheme}://{host}:{PORT}"


def tls_context(server: dict) -> ssl.SSLContext | None:
    if not (server.get("tls_cert") and server.get("tls_key")):
        return None

    # The chain is not checked here: what is checked instead is the certificate
    # itself, pinned to the one the config names — see pinned_cert.
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE

    return context


def pinned_cert(server: dict) -> bytes:
    """The certificate the config names, as DER: the one the daemon must present."""
    path = Path(server["tls_cert"]).expanduser()

    return ssl.PEM_cert_to_DER_cert(path.read_text(encoding="ascii"))


def get_json(url: str, context: ssl.SSLContext | None, pin: bytes | None) -> dict:
    parts = urlsplit(url)

    if parts.scheme == "https":
        connection: http.client.HTTPConnection = http.client.HTTPSConnection(
            parts.hostname, parts.port, timeout=5, context=context
        )
    else:
        connection = http.client.HTTPConnection(parts.hostname, parts.port, timeout=5)

    try:
        connection.connect()

        # Pinning: connect first and compare the presented certificate with the
        # configured one, before a single byte of the answer is trusted.
        if pin is not None:
            socket = connection.sock
            peer = socket.getpeercert(binary_form=True) if socket is not None else None

            if peer != pin:
                raise OSError("the daemon presented a certificate other than the configured one")

        connection.request("GET", parts.path)
        response = connection.getresponse()
        body = response.read()

        # http.client does not raise on a bad status: an old daemon answers 404
        # with a JSON body, and without this check it would read as "no jobs".
        if response.status != 200:
            raise ValueError(f"HTTP {response.status} on {parts.path}")

        return json.loads(body)
    finally:
        connection.close()


def describe(job: dict) -> tuple[str, str]:
    """The stage as a word, and the progress when there is one."""
    stage = job.get("stage") or ""
    word = STAGE_WORDS.get(stage, stage)

    # Waiting for the card is not work: the word says what is waited for.
    if stage == "queued" and job.get("waiting") == "gpu":
        word = "queued (gpu)"

    total = job.get("total") or 0

    if stage == "translating" and total:
        return word, f'{job.get("translated") or 0}/{total}'

    return word, ""


def rows(jobs: list[dict], *, show_all: bool = False) -> list[str]:
    """The table: work first, then the line; finished jobs stay in the count."""
    visible = [
        (position, job)
        for position, job in enumerate(jobs)
        if show_all or job.get("stage") != "done"
    ]
    visible.sort(
        key=lambda pair: (
            ORDER.index(pair[1]["stage"]) if pair[1].get("stage") in ORDER else len(ORDER),
            pair[0],
        )
    )

    lines = [f"{'stage':<15}{'progress':<10}{'video':<12}title"]

    for _, job in visible:
        stage, progress = describe(job)
        title = job.get("title") or ""

        if job.get("error"):
            title = f"{title} — {job['error']}" if title else job["error"]

        if len(title) > TITLE_WIDTH:
            title = title[: TITLE_WIDTH - 1] + "…"

        lines.append(
            f"{stage:<15}{progress or '-':<10}{job.get('videoId', ''):<12}{title}".rstrip()
        )

    return lines


def card_line(health: dict) -> str:
    """The card as the daemon sees it: the answer to "why is everything waiting"."""
    gpu = health.get("gpu") or {}
    free = gpu.get("free_mib")

    if not isinstance(free, int):
        return ""

    line = f"card: free {free} MiB, busy: {'yes' if gpu.get('busy') else 'no'}"
    need = ((health.get("models") or {}).get("translator") or {}).get("vram_mib")

    if isinstance(need, int):
        line += f"; the translator asks for {need} MiB"

    return line


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    server = server_settings()
    base = base_url(server)
    context = tls_context(server)
    pin = None

    if context is not None:
        try:
            pin = pinned_cert(server)
        except (OSError, ValueError) as exc:
            print(f"cannot read the certificate {server['tls_cert']}: {exc}", file=sys.stderr)

            return 1

    try:
        jobs = get_json(f"{base}/v1/jobs", context, pin).get("jobs", [])
    except ValueError as exc:
        print(f"the daemon at {base} answered, but not with a job list: {exc}", file=sys.stderr)

        return 1
    except OSError as exc:
        print(f"no daemon at {base}: {exc}", file=sys.stderr)

        return 1

    done = sum(job.get("stage") == "done" for job in jobs)
    print(f"daemon {base}: {len(jobs)} jobs, {done} done")

    try:
        line = card_line(get_json(f"{base}/v1/health", context, pin))
    except (OSError, ValueError):
        line = ""

    if line:
        print(line)

    table = rows(jobs, show_all="--all" in args)

    if len(table) == 1:
        print("nothing is being recognized or translated")

        return 0

    print("\n".join(table))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
