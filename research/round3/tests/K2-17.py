"""K2-17 — Airdrop Snapshot-Date Farming Unwind.

DATA-GATED (apoyo a T5). Ver attempts en el JSON. No hay feed estructurado de fechas de snapshot con su momento de anuncio; la ficha pide curación manual.
"""
import _t3 as t

t.verdict.write_data_gated("K2-17", "Airdrop Snapshot-Date Farming Unwind", attempts=[{'source': 'DefiLlama airdrops / datasets', 'url': 'https://api.llama.fi/airdrops', 'result': 'sin respuesta (no existe endpoint público de airdrops)', 'price': 'n/d'}, {'source': 'DefiLlama emissions API', 'url': 'https://api.llama.fi/emissions', 'result': 'HTTP 402: requiere plan de pago', 'price': 'plan Pro de DefiLlama (precio en su suscripción)'}, {'source': 'airdrops.io / listados de airdrops', 'url': 'https://airdrops.io/', 'result': '200 con airdrops vigentes; sin histórico fechado de snapshots ni de su anuncio', 'price': 'gratis'}, {'source': 'Anuncios oficiales de cada protocolo (blogs/X)', 'url': 'https://defillama.com/docs/api', 'result': 'snapshot casi siempre retroactivo: la fecha se conoce DESPUÉS (con el anuncio del TGE), cuando el desarme ya ocurrió; sin timestamp de anuncio estructurado; el TVL de DefiLlama sí está (api.llama.fi/protocol/<slug>) pero falta el evento fechado causalmente', 'price': 'curación manual de ~15-20 eventos con fuente por evento'}], tester="T3 (apoyo a T5)",
    notes="Causalidad: si el snapshot es retroactivo, available_at (anuncio) llega después del desarme, y no hay operación posible; solo habría un test descriptivo ex post. Se puede curar manualmente si el TL lo pide.")
print("K2-17 DATA-GATED")
