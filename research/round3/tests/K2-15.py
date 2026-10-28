"""K2-15 — Exchange Reserve-Attestation Publication Lag.

DATA-GATED (apoyo a T5). Ver attempts en el JSON. Las actualizaciones mensuales de PoR no se anuncian en canales fechados y el histórico de publicación no es recuperable.
"""
import _t3 as t

t.verdict.write_data_gated("K2-15", "Exchange Reserve-Attestation Publication Lag", attempts=[{'source': 'Binance CMS público (Latest Binance News, catálogo 49, 4471 artículos con releaseDate)', 'url': 'https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&catalogId=49', 'result': 'solo 8 artículos relacionados (lanzamiento 2022-11-25, upgrades 2023-02/2023-03/2024-10, FDUSD 2025-04, aviso 2026-01); las actualizaciones mensuales de PoR NO se anuncian como artículo', 'price': 'gratis'}, {'source': 'Wayback Machine, binance.com/en/proof-of-reserves', 'url': 'https://web.archive.org/cdx/search/cdx?url=binance.com/en/proof-of-reserves&output=json&filter=statuscode:200&collapse=timestamp:6', 'result': 'unas 40 capturas mensuales desde 2022-11, pero la página es una SPA: el HTML capturado no trae la fecha de publicación del dato (solo el instante del crawl)', 'price': 'gratis'}, {'source': 'OKX proof of reserves', 'url': 'https://www.okx.com/proof-of-reserves', 'result': '200 (página dinámica) sin histórico de fechas de publicación', 'price': 'n/d'}, {'source': 'Kraken proof of reserves', 'url': 'https://www.kraken.com/proof-of-reserves', 'result': '200 (SPA de 2 MB) sin histórico de publicaciones; auditorías Armanino trimestrales no tienen feed fechado', 'price': 'n/d'}], tester="T3 (apoyo a T5)",
    notes="Sin calendario de publicación fechado no se puede medir el retraso (la señal es el timing). Alternativa: recolección hacia adelante (scraper diario de las páginas PoR).")
print("K2-15 DATA-GATED")
