"""Inv #7 datos, paso 1: todas las propuestas cerradas de Snapshot de una lista FIJA de espacios con token que tiene perp
USDT-M en Binance (lista escrita antes de mirar títulos). Solo metadatos (título, inicio, fin, votos), sin precios.
Salida: data/proposals.json."""
import json, os, time, urllib.request

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
SPACES = {'uniswapgovernance.eth': 'UNI', 'aavedao.eth': 'AAVE', 'aave.eth': 'AAVE', 'curve.eth': 'CRV', 'sushigov.eth': 'SUSHI',
          'gmx.eth': 'GMX', 'dydxgov.eth': 'DYDX', 'lido-snapshot.eth': 'LDO', 'arbitrumfoundation.eth': 'ARB', 'ens.eth': 'ENS',
          '1inch.eth': '1INCH', 'balancer.eth': 'BAL', 'ybaby.eth': 'YFI', 'frax.eth': 'FXS', 'opcollective.eth': 'OP',
          'stgdao.eth': 'STG', 'apecoin.eth': 'APE', 'safe.eth': 'SAFE', 'cvx.eth': 'CVX', 'snxgov.eth': 'SNX',
          'radiantcapital.eth': 'RDNT', 'comp-vote.eth': 'COMP', 'makerdao-poll.eth': 'MKR', 'kwenta.eth': 'KWENTA',
          'gearbox.eth': 'GEAR', 'pancakeswap': 'CAKE', 'cakevote.eth': 'CAKE', 'stakedao.eth': 'SDT', 'jito.eth': 'JTO',
          'ethfi.eth': 'ETHFI', 'etherfi-dao.eth': 'ETHFI', 'eigenlayer.eth': 'EIGEN', 'ondo.eth': 'ONDO', 'aevo.eth': 'AEVO',
          'blur.eth': 'BLUR', 'starknet.eth': 'STRK', 'zksync.eth': 'ZK', 'dymension.eth': 'DYM', 'ssv.eth': 'SSV',
          'rocketpool-dao.eth': 'RPL', 'olympusdao.eth': 'OHM', 'spookyswap.eth': 'BOO', 'api3dao.eth': 'API3',
          'thorchain.eth': 'RUNE', 'mantle.eth': 'MNT', 'bitdao.eth': 'MNT', 'ilv.eth': 'ILV', 'joegovernance.eth': 'JOE',
          'pendle.eth': 'PENDLE', 'gnosis.eth': 'GNO', 'hop.eth': 'HOP', 'aragon': 'ANT', 'perp.eth': 'PERP', 'ygg.eth': 'YGG'}
Q = '{ proposals(first: 1000, where:{space_in:%s, state:"closed", created_gt:%d}, orderBy:"created", orderDirection: asc)' \
    '{ id title start end created space{id} scores_total votes choices scores } }'
res, last = [], 0
sp = json.dumps(list(SPACES))
while True:
    body = json.dumps({'query': Q % (sp, last)}).encode()
    for _ in range(6):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request('https://hub.snapshot.org/graphql', body,
                         {'content-type': 'application/json', 'User-Agent': 'Mozilla/5.0'}), timeout=60))['data']['proposals']
            break
        except Exception as e:
            print('retry', e, flush=True); time.sleep(10)
    res += d
    print(last, len(d), flush=True)
    if len(d) < 1000:
        break
    last = d[-1]['created']
for p in res:
    p['token'] = SPACES[p['space']['id']]
json.dump(res, open(os.path.join(OUT, 'proposals.json'), 'w'))
print('propuestas', len(res))
