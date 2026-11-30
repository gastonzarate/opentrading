"""O8 (PREREG_5B §O8): ERC-20 de wallets MM/fondo (eth-labels) -> wallets de exchange, desde 2022. Uso: o8q.py [dry]"""
import csv,re,sys
from google.cloud import bigquery
CEX_RE = re.compile(r"^(binance|coinbase|kraken|okx|okex|bitfinex|huobi|htx|bybit|kucoin|gemini|bitstamp|gate\.?io|crypto\.com|bitget|deribit|upbit|bithumb|mexc|poloniex|bittrex)\b", re.I)
MM_RE = re.compile(r"^(wintermute|jump trading|amber group|dwf labs|gsr|alameda research|cumberland|galaxy digital|b2c2|flow traders|three arrows capital|qcp capital|auros|kronos research|selini|fbg capital|wootrade|presto labs|abraxas|spartan|a16z|paradigm|polychain capital|multicoin|pantera|dragonfly|defiance capital|mechanism capital|framework ventures)\b", re.I)
D='/Users/gaston/.cache/opentrading_r5b/data/'
rows=list(csv.DictReader(open(D+'eth_labels_accounts.csv')))
cex=sorted({r["address"].lower() for r in rows if CEX_RE.match((r["nameTag"] or "").strip())})
mm={r["address"].lower():r["nameTag"] for r in rows if r["chainId"]=="1" and MM_RE.match((r["nameTag"] or "").strip())}
print("cex",len(cex),"mm",len(mm), flush=True)
c=bigquery.Client.from_service_account_json('/Users/gaston/Documents/Code/opentrading/sleekreply-433021-014477b97f6d.json')
q="""SELECT t.block_timestamp ts, t.token_address tok, k.symbol sym, SAFE_CAST(k.decimals AS INT64) dec, t.from_address f, t.to_address tt, t.value raw
FROM `bigquery-public-data.crypto_ethereum.token_transfers` t
LEFT JOIN `bigquery-public-data.crypto_ethereum.tokens` k ON k.address=t.token_address
WHERE t.block_timestamp >= '2022-01-01' AND t.from_address IN UNNEST(@mm) AND t.to_address IN UNNEST(@cex)"""
cfg=bigquery.QueryJobConfig(maximum_bytes_billed=620*10**9, query_parameters=[bigquery.ArrayQueryParameter("mm","STRING",sorted(mm)),bigquery.ArrayQueryParameter("cex","STRING",cex)])
if sys.argv[1:]==["dry"]:
    cfg.dry_run=True; j=c.query(q,job_config=cfg); print("GB",j.total_bytes_processed/1e9); raise SystemExit
j=c.query(q,job_config=cfg); df=j.to_dataframe()
df['mm']=df['f'].map(mm); df.to_csv(D+'mm_to_cex_2022.csv.gz',index=False)
open(D+'DONE_o8q','w').write(f"ok {len(df)} {j.total_bytes_billed}"); print(len(df), j.total_bytes_billed)
