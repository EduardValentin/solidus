from collections.abc import Callable, Sequence

from solidus.companies.usecases import following
from solidus.companies.usecases.company_ports import CompanyPorts, reading, require_known
from solidus.kernel.facade import COLLECTION_KINDS, ticker_symbol

WAIT_SECONDS = 5.0
MAX_WAITS = 360


def link_peers(ports: CompanyPorts, ticker: str, peers: Sequence[str]) -> str:
    ticker = ticker_symbol(ticker)
    symbols = list(dict.fromkeys(ticker_symbol(peer) for peer in peers))
    for symbol in symbols:
        following.add_peer(ports, ticker, symbol)
    return f"peers linked: {', '.join(symbols)}" if symbols else "no peer named"


def await_peer_loads(ports: CompanyPorts, ticker: str, wait: Callable[[float], None]) -> str:
    ticker = ticker_symbol(ticker)
    with reading(ports) as reader:
        peers = reader.peers(ticker)
    if not peers:
        return "no peer is linked"
    waits = 0
    while loading := _still_loading(ports, peers):
        if waits == MAX_WAITS:
            raise RuntimeError(
                f"{loading[0]} is still loading after 30 minutes; continue the run when its load has ended")
        wait(WAIT_SECONDS)
        waits += 1
    return f"peers loaded: {', '.join(peers)}"


def _still_loading(ports: CompanyPorts, peers: Sequence[str]) -> list[str]:
    loading = []
    for peer in peers:
        # The jobs are read first: a load that ends between the two reads then shows as loaded, not as failed.
        queued = any(job.kind in COLLECTION_KINDS for job in ports.jobs.waiting(peer))
        if require_known(ports, peer).loaded_at is not None:
            continue
        if not queued:
            raise RuntimeError(
                f"{peer} could not be loaded; ask for its load again with request_load, then continue the run")
        loading.append(peer)
    return loading
