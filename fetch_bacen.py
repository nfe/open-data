"""Collects Selic, IPCA and PTAX from Banco Central do Brasil into raw/economy/bra/bacen.

Standard library only. Each source is independent: one that fails keeps its
previous file, the others are written, and the script exits 1 at the end.
"""
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

OUT = Path("raw/economy/bra/bacen")
SGS = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{id}/dados?formato=json&dataInicial={start:%d/%m/%Y}&dataFinal={end:%d/%m/%Y}"
PTAX = "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/"
PTAX_FIRST_YEAR = 1984
BRT = timezone(timedelta(hours=-3))


def get(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            # The SGS answers 404 for a period with no entries.
            if error.code == 404:
                return []
            failure = error
        except (OSError, ValueError) as error:
            failure = error
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"{url}: {failure}")


def write(path, header, entries):
    """One entry per line, so that a daily commit shows only what changed."""
    if path.exists():
        before = json.loads(path.read_text())["entries"]
        missing = before.keys() - entries.keys()
        if missing:
            raise RuntimeError(f"{path}: {len(missing)} published dates are gone, e.g. {min(missing)}")
    if not entries:
        raise RuntimeError(f"{path}: no entries")
    lines = ",\n".join(f'    "{day}": {json.dumps(entries[day])}' for day in sorted(entries))
    head = "".join(f'  "{key}": {json.dumps(value, ensure_ascii=False)},\n' for key, value in header.items())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'{{\n{head}  "entries": {{\n{lines}\n  }}\n}}\n')


def series(name, sgs_id, unit, first_year, today):
    entries = {}
    # Daily series accept at most 10 years per request.
    for year in range(first_year, today.year + 1, 10):
        end = min(date(year + 9, 12, 31), today)
        for item in get(SGS.format(id=sgs_id, start=date(year, 1, 1), end=end)):
            day = datetime.strptime(item["data"], "%d/%m/%Y").date().isoformat()
            entries[day] = float(item["valor"])
    write(OUT / f"{name}.json", {"series": name, "sgsId": sgs_id, "unit": unit}, entries)
    return max(entries)


def ptax(currency, today):
    folder = OUT / "ptax" / currency
    # The previous year is read again, so a failure on its last days heals itself.
    first = today.year - 1 if (folder / f"{today.year - 1}.json").exists() else PTAX_FIRST_YEAR
    query = urllib.parse.urlencode({
        "@moeda": f"'{currency}'",
        "@dataInicial": f"'01-01-{first}'",
        "@dataFinalCotacao": f"'{today:%m-%d-%Y}'",
        # The other bulletins (opening, intermediate) are not the official PTAX.
        "$filter": "tipoBoletim eq 'Fechamento'",
        "$format": "json",
    }, quote_via=urllib.parse.quote)
    call = "CotacaoMoedaPeriodo(moeda=@moeda,dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)?"
    years = {}
    for item in sorted(get(PTAX + call + query)["value"], key=lambda item: item["dataHoraCotacao"]):
        day = item["dataHoraCotacao"][:10]
        years.setdefault(day[:4], {})[day] = {
            "buy": item["cotacaoCompra"],
            "sell": item["cotacaoVenda"],
            "quotedAt": item["dataHoraCotacao"][:19],
        }
    if not years:
        raise RuntimeError(f"PTAX {currency}: no entries")
    for year, entries in years.items():
        write(folder / f"{year}.json", {"series": "ptax", "currency": currency, "unit": "BRL per unit of the currency"}, entries)
    return max(years[max(years)])


def main():
    today = datetime.now(BRT).date()
    last, failures = {}, []

    def collect(name, function, *args):
        try:
            last[name] = function(*args, today)
            print(f"{name}: up to {last[name]}")
        except Exception as error:  # one source must not stop the others
            failures.append(name)
            print(f"::error::{name}: {error}")

    collect("selic", series, "selic", 11, "% per day", 1986)
    collect("ipca", series, "ipca", 433, "% per month", 1980)
    try:
        currencies = sorted(item["simbolo"] for item in get(PTAX + "Moedas?$format=json")["value"])
    except Exception as error:
        currencies = []
        failures.append("ptax")
        print(f"::error::ptax: {error}")
    for currency in currencies:
        collect(f"ptax/{currency}", ptax, currency)

    # Changes on every run: GitHub turns off a schedule after 60 days without commits.
    status = OUT / "status.json"
    previous = json.loads(status.read_text())["lastEntry"] if status.exists() else {}
    OUT.mkdir(parents=True, exist_ok=True)
    status.write_text(json.dumps({
        "checkedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "failed": failures,
        "lastEntry": {**previous, **last},
    }, indent=2) + "\n")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
