"""O6 (PREREG_5B §O6): flujo horario USDT+USDC hacia/desde wallets de exchange, desde 2022 (~562 GB). Salida usada por run_5b_o6.py como stable_cex_flows_hourly_2022.csv.gz."""
import csv,re
from google.cloud import bigquery
CEX_RE = re.compile(r"^(binance|coinbase|kraken|okx|okex|bitfinex|huobi|htx|bybit|kucoin|gemini|bitstamp|gate\.?io|crypto\.com|bitget|deribit|upbit|bithumb|mexc|poloniex|bittrex)\b", re.I)
D='/Users/gaston/.cache/opentrading_r5b/data/'
cex=sorted({r["address"].lower() for r in csv.DictReader(open(D+'eth_labels_accounts.csv')) if CEX_RE.match(r["nameTag"].strip())})
c=bigquery.Client.from_service_account_json('/Users/gaston/Documents/Code/opentrading/sleekreply-433021-014477b97f6d.json')
q="""WITH cex AS (SELECT a FROM UNNEST(@cex) a),
t AS (SELECT block_timestamp ts, token_address tok, from_address f, to_address tt, SAFE_CAST(value AS BIGNUMERIC)/1e6 v
 FROM `bigquery-public-data.crypto_ethereum.token_transfers`
 WHERE block_timestamp >= '2022-01-01' AND token_address IN ('0xdac17f958d2ee523a2206206994597c13d831ec7','0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48'))
SELECT TIMESTAMP_TRUNC(ts, HOUR) h, tok,
 SUM(IF(tt IN (SELECT a FROM cex) AND f NOT IN (SELECT a FROM cex), v, 0)) AS inflow,
 SUM(IF(f IN (SELECT a FROM cex) AND tt NOT IN (SELECT a FROM cex), v, 0)) AS outflow
FROM t GROUP BY 1,2"""
cfg=bigquery.QueryJobConfig(maximum_bytes_billed=600*10**9, query_parameters=[bigquery.ArrayQueryParameter("cex","STRING",cex)])
j=c.query(q,job_config=cfg)
df=j.to_dataframe()
df['inflow']=df['inflow'].astype(float); df['outflow']=df['outflow'].astype(float)
df.to_csv(D+'stable_cex_flows_hourly_2022.csv.gz', index=False)
open(D+'DONE_o6q','w').write(f"ok {len(df)} {j.total_bytes_billed}")
print(len(df), j.total_bytes_billed)
