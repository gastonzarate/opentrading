"""
Event-driven wake-ups from Binance's User Data Stream.

On top of the agent's self-chosen cadence, real account events (an order filling,
a stop-loss or take-profit executing) trigger an immediate re-evaluation so the
bot reacts the instant a position changes instead of waiting for its next timer.

Binance pushes these via the futures user data websocket as `ORDER_TRADE_UPDATE`
messages (status FILLED / PARTIALLY_FILLED). The pure helpers here (filter +
debounce) are unit-tested; the websocket wiring is thin glue.
"""
import logging

logger = logging.getLogger(__name__)

# Order statuses that mean a position/exposure actually changed.
_FILL_STATUSES = {"FILLED", "PARTIALLY_FILLED"}


def should_wake_on_event(msg: dict) -> bool:
    """
    True when a Binance user-data message means exposure changed and the agent
    should re-evaluate now: an order (entry, stop-loss, take-profit, or close)
    got (partially) filled.
    """
    if not isinstance(msg, dict):
        return False
    if msg.get("e") != "ORDER_TRADE_UPDATE":
        return False
    order = msg.get("o") or {}
    return order.get("X") in _FILL_STATUSES


def describe_event(msg: dict) -> str:
    """Short human description of a wake-worthy event, for logging."""
    o = msg.get("o") or {}
    return f"{o.get('o', '?')} {o.get('S', '?')} {o.get('s', '?')} -> {o.get('X', '?')}"


class EventDebouncer:
    """Allows at most one wake per `min_seconds` window (avoids event storms)."""

    def __init__(self, min_seconds: float = 10.0):
        self.min_seconds = min_seconds
        self._last = None

    def should_fire(self, now: float) -> bool:
        if self._last is None or (now - self._last) >= self.min_seconds:
            self._last = now
            return True
        return False


def is_stream_error(msg) -> bool:
    """
    True for the synthetic error messages python-binance pushes into the callback
    (`{"e": "error", "type": ..., "m": ...}`) when the connection drops, a reconnect
    fails or the read loop is closed. Once the read loop closes, python-binance keeps
    delivering this message in a tight loop forever, so the stream must be stopped.
    """
    return isinstance(msg, dict) and msg.get("e") == "error"


def _default_twm_factory(api_key, api_secret, testnet):
    from binance import ThreadedWebsocketManager

    return ThreadedWebsocketManager(api_key=api_key, api_secret=api_secret, testnet=testnet)


class UserStreamSupervisor:
    """
    Owns the futures user-data websocket and restarts it on error.

    On the first error message from python-binance it marks the socket as stopped
    (so the library's listener loop exits instead of spinning), then, from a separate
    thread, stops the whole manager and opens a fresh one (new client + listenKey)
    after an exponential backoff. Further error messages while a restart is pending
    are ignored. Restarts that fail (network still down) are retried with a longer
    wait, capped at `max_backoff`.
    """

    def __init__(
        self,
        api_key,
        api_secret,
        on_wake,
        testnet: bool = False,
        min_debounce_seconds: float = 10.0,
        twm_factory=None,
        initial_backoff: float = 5.0,
        max_backoff: float = 300.0,
        sleep=None,
        clock=None,
        spawn=None,
    ):
        import threading
        import time

        self._api_key = api_key
        self._api_secret = api_secret
        self._on_wake = on_wake
        self._testnet = testnet
        self._debouncer = EventDebouncer(min_debounce_seconds)
        self._factory = twm_factory or _default_twm_factory
        self.initial_backoff = initial_backoff
        self.max_backoff = max_backoff
        self._sleep = sleep or time.sleep
        self._clock = clock or time.time
        self._spawn = spawn or (
            lambda fn: threading.Thread(target=fn, name="binance-user-stream-restart", daemon=True).start()
        )
        self._lock = threading.Lock()
        self._twm = None
        self._socket = None
        self._restarting = False
        self._stopped = False
        self._backoff = initial_backoff
        self._started_at = None
        self.restarts = 0
        self.errors_seen = 0
        self.errors_ignored = 0

    # -- lifecycle ---------------------------------------------------------
    def start(self):
        """Open the stream. Raises if the manager can't be created/started."""
        twm = self._factory(self._api_key, self._api_secret, self._testnet)
        try:
            twm.start()
            socket = twm.start_futures_user_socket(callback=self._handle)
        except Exception:
            self._stop_twm(twm)
            raise
        with self._lock:
            self._twm, self._socket = twm, socket
            self._started_at = self._clock()
        logger.info("✅ Binance user-data stream started (event-driven wake-ups enabled)")
        return self

    def stop(self):
        with self._lock:
            self._stopped = True
            twm, self._twm = self._twm, None
        self._stop_twm(twm)

    @property
    def restarting(self) -> bool:
        return self._restarting

    # -- callback ----------------------------------------------------------
    def _handle(self, msg):
        try:
            if is_stream_error(msg):
                self._on_error(msg)
                return
            if should_wake_on_event(msg) and self._debouncer.should_fire(self._clock()):
                logger.info(f"⚡ Binance event -> waking agent: {describe_event(msg)}")
                self._on_wake()
        except Exception as e:  # never let a socket callback crash the stream
            logger.error(f"Error handling Binance event: {e}", exc_info=True)

    def _on_error(self, msg):
        with self._lock:
            self.errors_seen += 1
            if self._restarting or self._stopped:
                self.errors_ignored += 1
                return
            self._restarting = True
            twm, socket = self._twm, self._socket
            # A stream that stayed up longer than the max backoff was healthy:
            # start the backoff from scratch.
            if self._started_at is not None and self._clock() - self._started_at > self.max_backoff:
                self._backoff = self.initial_backoff
        # Make python-binance's listener loop exit on its next iteration
        # (it only checks this flag; stop() from this thread would deadlock).
        if twm is not None and socket is not None:
            try:
                twm.stop_socket(socket)
            except Exception as e:
                logger.error(f"Error stopping Binance user socket: {e}")
        logger.warning(
            f"⚠️ Binance user-data stream error ({msg.get('type', '?')}: {msg.get('m', '')}); "
            f"stopping it and reopening in {self._backoff:.0f}s"
        )
        self._spawn(self._restart_loop)

    def _restart_loop(self):
        with self._lock:
            old, self._twm = self._twm, None
        self._stop_twm(old)
        while True:
            with self._lock:
                if self._stopped:
                    self._restarting = False
                    return
                wait = self._backoff
                self._backoff = min(self._backoff * 2, self.max_backoff)
            self._sleep(wait)
            if self._stopped:
                self._restarting = False
                return
            try:
                self.start()
            except Exception as e:
                logger.error(
                    f"Binance user-data stream reopen failed ({e}); retrying in {self._backoff:.0f}s"
                )
                continue
            with self._lock:
                self.restarts += 1
                self._restarting = False
            logger.info(f"🔁 Binance user-data stream reopened (restart #{self.restarts})")
            return

    @staticmethod
    def _stop_twm(twm):
        if twm is None:
            return
        try:
            twm.stop()
        except Exception as e:
            logger.error(f"Error stopping Binance websocket manager: {e}")


def start_user_stream(api_key, api_secret, on_wake, testnet: bool = False, min_debounce_seconds: float = 10.0):
    """
    Start the futures user-data websocket and call `on_wake()` (debounced) whenever
    a fill occurs. On a connection error the stream is stopped and reopened with
    backoff (see UserStreamSupervisor). Returns the supervisor (has `.stop()`), or
    None if credentials are missing.
    """
    if not api_key or not api_secret:
        logger.warning("⏭  Binance event stream not started: missing API credentials")
        return None
    return UserStreamSupervisor(
        api_key, api_secret, on_wake, testnet=testnet, min_debounce_seconds=min_debounce_seconds
    ).start()
