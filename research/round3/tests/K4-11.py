"""K4-11 — LRT Points-Program Cliff (fin de temporada de points / recorte de incentivos -> short LRT vs ETH).

Veredicto DATA-GATED: no se pudo reunir una lista de eventos (fin de programa) con fecha verificable y n suficiente (>=5 independientes).
Los precios del LRT sí existen (DefiLlama coins: weETH, ver attempts); el cuello de botella son las FECHAS de los cliffs.
Eventos con fecha primaria verificada hoy: ether.fi Season 5 (fin 2025-05-31), Renzo ezPoints (fin 2025-04-28), ether.fi Member Rewards (fin 2025-08-31).
Season 3 solo 'principios de septiembre 2024' (sin día) y no hay fechas verificables de Kelp Miles ni EigenLayer Season 1/2.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from harness import verdict  # noqa: E402

ID, TITLE = "K4-11", "LRT Points-Program Cliff"
attempts = [
    {"source": "ether.fi gobernanza: 'Ether.Fi Member Rewards' (fin de Season 5, Member Rewards 2025-06-01..2025-08-31)",
     "url": "https://governance.ether.fi/t/ether-fi-member-rewards/2974", "result": "HTTP 200. Fechas verificadas: Season 5 cierra 2025-05-31; Member Rewards termina 2025-08-31. Seasons 1-4: sin día exacto en la fuente.", "price": "gratis"},
    {"source": "ether.fi gobernanza: Season 3 y airdrop", "url": "https://governance.ether.fi/t/2-ethfi-dao-proposal-season-3-and-airdrop-token-allocation/1145",
     "result": "HTTP 200. 'End Date: Early September 2024' (sin día) y distribución 'poco después'.", "price": "gratis"},
    {"source": "Renzo docs ezPoints", "url": "https://docs.renzoprotocol.com/docs/product/renzo-ezpoints",
     "result": "HTTP 307 (redirección). Según la búsqueda web: ezPoints empezó 2023-12-18 y terminó 2025-04-28.", "price": "gratis"},
    {"source": "Kelp DAO (Miles) sitio y docs", "url": "https://kelpdao.xyz/", "result": "HTTP 301 al sitio; docs.kelpdao.xyz sin respuesta (000). Sin fecha de cierre de Miles localizada.", "price": "gratis"},
    {"source": "airdrops.io agregador de seasons de ether.fi", "url": "https://airdrops.io/ether-fi/", "result": "HTTP 200. Confirma S5 cerrada 2025-05-31; sin fechas de S1-S4 por día.", "price": "gratis"},
    {"source": "Precios LRT: DefiLlama coins API (weETH)", "url": "https://coins.llama.fi/chart/ethereum:0xcd5fe23c85820f7b72d0926fc9b05b43e359b7ee",
     "result": "HTTP 200, con historial de precios de weETH (el precio NO es el bloqueo).", "price": "gratis"},
    {"source": "Precios LRT: Binance spot weETH/ezETH/rsETH", "url": "https://api.binance.com/api/v3/exchangeInfo?symbols=[%22WEETHUSDT%22,%22EZETHUSDT%22,%22RSETHUSDT%22]",
     "result": "error -1121 Invalid symbol: sin pares spot de estos LRT en Binance.", "price": "gratis"},
    {"source": "Dune (fechas de campañas / TVL por LRT)", "url": "https://dune.com/", "result": "No consultado: exige API key; las fechas de cierre de programas no son un dato on-chain.", "price": "plan de pago"},
]
doc = verdict.write_data_gated(ID, TITLE, attempts=attempts, tester="T4",
    notes="Con 3 fechas primarias verificadas (n<5) no hay event-study posible; la ficha ya lo marcaba forward-collect y sub-powered. Para destrabar: recolectar de anuncios oficiales "
          "las fechas de fin de season de ether.fi S1-S4, Renzo, Kelp Miles y EigenLayer S1/S2 (lista pública pero dispersa en foros/X) y volver a correr con precios de DefiLlama.")
print(doc["verdict"])
