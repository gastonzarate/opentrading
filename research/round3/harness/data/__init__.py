"""Loaders cacheados. Todos devuelven índices UTC con la convención `ts` = instante en que
el dato se conoce (fin de vela, fecha de publicación), salvo donde se indica lo contrario
(FRED.series: fecha de observación; COT: report_date + columna available_at)."""
from . import bigquery, binance, bybit, calendars, cftc, fred  # noqa: F401
