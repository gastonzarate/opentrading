"""
Tests for the Binance event filter + debounce (pure, no websocket).
"""
from apps.tradings.binance_events import EventDebouncer, should_wake_on_event


def _order_evt(status, otype="STOP_MARKET", side="SELL", symbol="BTCUSDT"):
    return {"e": "ORDER_TRADE_UPDATE", "o": {"s": symbol, "S": side, "o": otype, "X": status, "x": "TRADE"}}


def test_wakes_on_stop_loss_fill():
    assert should_wake_on_event(_order_evt("FILLED", otype="STOP_MARKET")) is True


def test_wakes_on_take_profit_and_entry_fills():
    assert should_wake_on_event(_order_evt("FILLED", otype="TAKE_PROFIT_MARKET", side="BUY")) is True
    assert should_wake_on_event(_order_evt("PARTIALLY_FILLED", otype="MARKET", side="BUY")) is True


def test_does_not_wake_on_new_or_canceled_orders():
    assert should_wake_on_event(_order_evt("NEW")) is False
    assert should_wake_on_event(_order_evt("CANCELED")) is False


def test_does_not_wake_on_non_order_events():
    assert should_wake_on_event({"e": "ACCOUNT_UPDATE", "a": {}}) is False
    assert should_wake_on_event({}) is False
    assert should_wake_on_event(None) is False


def test_debouncer_allows_first_then_blocks_within_window():
    d = EventDebouncer(min_seconds=10)
    assert d.should_fire(1000.0) is True     # first always fires
    assert d.should_fire(1005.0) is False    # within 10s window -> blocked
    assert d.should_fire(1011.0) is True     # window elapsed -> fires again


# --- Stream supervisor: network cut -> no error loop, stream reopens (T-29) ---
import threading

from apps.tradings.binance_events import UserStreamSupervisor, is_stream_error

_ERR = {"e": "error", "type": "ReadLoopClosed", "m": "Read loop has been closed"}


class FakeTWM:
    """
    Mimics python-binance's ThreadedApiManager.start_listener: once the read loop is
    closed, every recv() fails at once and the listener keeps pushing the same error
    message while `_socket_running[path]` stays True (the 2026-11-29 18:07 loop).
    """

    instances = []

    def __init__(self, fail_start=False, max_spins=10_000):
        self.fail_start = fail_start
        self.max_spins = max_spins
        self.running = {}
        self.stopped = False
        self.callback = None
        self.error_callbacks = 0
        FakeTWM.instances.append(self)

    def start(self):
        if self.fail_start:
            raise RuntimeError("Binance Socket Manager failed to initialize after 5 seconds")

    def start_futures_user_socket(self, callback):
        self.callback = callback
        self.running["/ws/listenkey"] = True
        return "/ws/listenkey"

    def stop_socket(self, name):
        self.running[name] = False

    def stop(self):
        self.stopped = True
        for k in self.running:
            self.running[k] = False

    def cut_network(self):
        """Run the listener loop as the library does after the read loop closes."""
        spins = 0
        while self.running["/ws/listenkey"] and spins < self.max_spins:
            self.error_callbacks += 1
            self.callback(dict(_ERR))
            spins += 1
        return spins

    def push(self, msg):
        self.callback(msg)


def _supervisor(factories, sleeps, wakes):
    it = iter(factories)
    return UserStreamSupervisor(
        "k", "s", on_wake=lambda: wakes.append(1),
        twm_factory=lambda *a: next(it)(),
        initial_backoff=5, max_backoff=60,
        sleep=sleeps.append, clock=lambda: 0.0,
        spawn=lambda fn: fn(),  # run the restart inline
    )


def test_is_stream_error():
    assert is_stream_error(_ERR) is True
    assert is_stream_error({"e": "ORDER_TRADE_UPDATE"}) is False
    assert is_stream_error(None) is False


def test_network_cut_stops_error_loop_and_reopens_stream():
    FakeTWM.instances = []
    sleeps, wakes = [], []
    sup = _supervisor([FakeTWM, FakeTWM], sleeps, wakes).start()
    first = FakeTWM.instances[0]

    spins = first.cut_network()

    assert spins == 1, "listener must exit after the first error, not loop"
    assert first.stopped is True
    assert len(FakeTWM.instances) == 2 and sup.restarts == 1
    assert sleeps == [5]
    second = FakeTWM.instances[1]
    assert second.running["/ws/listenkey"] is True
    # Fills on the reopened stream still wake the agent.
    second.push({"e": "ORDER_TRADE_UPDATE", "o": {"s": "BTCUSDT", "S": "SELL", "o": "STOP_MARKET", "X": "FILLED"}})
    assert wakes == [1]


def test_reopen_retries_with_backoff_while_network_is_down():
    FakeTWM.instances = []
    sleeps, wakes = [], []
    factories = [FakeTWM, lambda: FakeTWM(fail_start=True), lambda: FakeTWM(fail_start=True), FakeTWM]
    sup = _supervisor(factories, sleeps, wakes).start()

    assert FakeTWM.instances[0].cut_network() == 1
    assert sleeps == [5, 10, 20]
    assert sup.restarts == 1 and sup.restarting is False
    assert FakeTWM.instances[1].stopped and FakeTWM.instances[2].stopped  # failed managers cleaned up
    assert FakeTWM.instances[3].running["/ws/listenkey"] is True


def test_errors_while_restart_pending_are_ignored():
    FakeTWM.instances = []
    pending = []
    sup = UserStreamSupervisor(
        "k", "s", on_wake=lambda: None, twm_factory=lambda *a: FakeTWM(),
        sleep=lambda s: None, clock=lambda: 0.0, spawn=pending.append,
    ).start()
    for _ in range(50):
        sup._handle(dict(_ERR))
    assert len(pending) == 1 and sup.errors_ignored == 49
    pending[0]()
    assert sup.restarts == 1 and len(FakeTWM.instances) == 2


def test_stop_cancels_pending_restart():
    FakeTWM.instances = []
    pending = []
    sup = UserStreamSupervisor(
        "k", "s", on_wake=lambda: None, twm_factory=lambda *a: FakeTWM(),
        sleep=lambda s: None, clock=lambda: 0.0, spawn=pending.append,
    ).start()
    sup._handle(dict(_ERR))
    sup.stop()
    pending[0]()
    assert len(FakeTWM.instances) == 1 and sup.restarts == 0


def test_real_thread_restart():
    """Same flow with the default threaded spawn."""
    FakeTWM.instances = []
    done = threading.Event()
    sup = UserStreamSupervisor(
        "k", "s", on_wake=lambda: None, twm_factory=lambda *a: FakeTWM(),
        initial_backoff=0.01, sleep=lambda s: None,
    ).start()
    orig = sup.start

    def start_and_signal():
        r = orig()
        done.set()
        return r

    sup.start = start_and_signal
    assert FakeTWM.instances[0].cut_network() == 1
    assert done.wait(2)
    for _ in range(200):
        if sup.restarts == 1:
            break
        threading.Event().wait(0.01)
    assert sup.restarts == 1 and not sup.restarting
    assert FakeTWM.instances[0].stopped and len(FakeTWM.instances) == 2
    sup.stop()
    assert FakeTWM.instances[1].stopped
