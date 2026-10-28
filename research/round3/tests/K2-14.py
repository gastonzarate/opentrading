"""K2-14 — CoinMarketCal Event-Density Clustering.

DATA-GATED (apoyo a T5). Ver attempts en el JSON. La API de CoinMarketCal exige una cuenta/API key (registro por una persona) y la web solo muestra eventos próximos.
"""
import _t3 as t

t.verdict.write_data_gated("K2-14", "CoinMarketCal Event-Density Clustering", attempts=[{'source': 'CoinMarketCal API (developers.coinmarketcal.com/v1/events)', 'url': 'https://developers.coinmarketcal.com/v1/events', 'result': "ConnectionError sin key (host no resuelve a la API pública); la página /en/api dice 'Start free' = registro de cuenta", 'price': 'plan gratuito con key (requiere crear cuenta; no la creé)'}, {'source': 'CoinMarketCal sitio web (calendario)', 'url': 'https://coinmarketcal.com/en/', 'result': "200 pero solo 'upcoming events'; el parámetro form[date_range] no devuelve eventos pasados sin sesión/key", 'price': 'n/d'}, {'source': 'Wayback Machine de coinmarketcal.com', 'url': 'https://web.archive.org/cdx/search/cdx?url=coinmarketcal.com', 'result': 'snapshots esporádicos del home, sin historial estructurado de eventos por token ni su fecha de alta (necesaria como available_at)', 'price': 'gratis'}], tester="T3 (apoyo a T5)",
    notes="Desbloqueo: la persona crea la cuenta gratuita y entrega la key por variable de entorno COINMARKETCAL_API_KEY; el histórico además debe traer la fecha de ALTA del evento (si no, hay look-ahead).")
print("K2-14 DATA-GATED")
