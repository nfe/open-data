
## IBGE data sources
https://servicodados.ibge.gov.br/api/v1/localidades/estados
https://servicodados.ibge.gov.br/api/v1/localidades/estados/SC/municipios
https://www.ibge.gov.br/geociencias/organizacao-do-territorio/divisao-regional/23701-divisao-territorial-brasileira.html?edicao=43194&t=acesso-ao-produto

## Banco Central do Brasil (Selic, IPCA, PTAX)
Collected once a day by [bacen.yml](.github/workflows/bacen.yml) into `raw/economy/bra/bacen`:

| File | Content | Since |
|---|---|---|
| `selic.json` | Daily Selic rate, % per day (SGS 11) | 1986 |
| `ipca.json` | Monthly IPCA, % per month (SGS 433); the date is the first day of the month | 1980 |
| `ptax/{currency}/{year}.json` | Official PTAX (closing bulletin), in BRL: AUD, CAD, CHF, DKK, EUR, GBP, JPY, NOK, SEK, USD | 1984 |
| `status.json` | When the last collection ran, what failed, and the last date of each series | |

`https://raw.githubusercontent.com/nfe/open-data/main/raw/economy/bra/bacen/ptax/USD/2026.json`

Sources: https://api.bcb.gov.br and https://olinda.bcb.gov.br (public data of Banco Central do Brasil). Run locally with `python3 fetch_bacen.py`.
