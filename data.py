from pathlib import Path
import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "generated"
CUTOFF = pd.Timestamp("2026-01-01")
FEATURES = ["inflow_ratio", "cost_ratio", "observations", "segment", "trade"]
NUMERIC = FEATURES[:3]
CATEGORICAL = FEATURES[3:]


def generate(connection, seed=724, n=12000):
    rng = np.random.default_rng(seed)
    ids = np.arange(n)
    borrower = rng.integers(0, 3500, n)
    project = rng.integers(0, 700, n)
    gc = rng.integers(0, 90, 700)
    segment = rng.choice(["regional", "national", "local"], 90)
    trade = rng.choice(["electrical", "concrete", "mechanical", "finishes"], 3500)
    date = pd.Timestamp("2019-01-01") + pd.to_timedelta(
        rng.integers(0, 2557, n), unit="D")
    principal = np.round(rng.lognormal(10.35, .58, n), 2)
    coverage = rng.lognormal(.57, .58, n)
    cost = rng.uniform(.48, 1.18, n)
    risk = -1.45 - 1.55*np.log(coverage) + 3.5*(cost-.7)
    risk += .7*(segment[gc[project]] == "local") + .38*(date.year >= 2024)
    risk += .65*((coverage < 1.25) & (cost > .82))
    late = rng.random(n) < 1 / (1 + np.exp(-risk))
    duration = np.where(late, rng.integers(91, 230, n), rng.integers(28, 91, n))
    never = late & (rng.random(n) < .25)
    settlement = date + pd.to_timedelta(duration, unit="D")
    settlement_available = settlement + pd.to_timedelta(rng.integers(0, 5, n), unit="D")
    keep = ~never & (settlement_available <= CUTOFF)
    index = np.repeat(ids, 12)
    phase = np.tile(np.arange(12), n)
    event = date[index] + pd.to_timedelta(phase*7-76, unit="D")
    amount = np.where(phase % 2 == 0, 1, -cost[index]) * (
        coverage[index]*principal[index]/6*rng.uniform(.65, 1.35, len(index)))
    available = event + pd.to_timedelta(rng.integers(0, 12, len(index)), unit="D")
    visible = available <= CUTOFF
    tables = {
        "borrowers": dict(borrower_id=np.arange(3500), trade=trade),
        "contractors": dict(gc_id=np.arange(90), segment=segment),
        "projects": dict(project_id=np.arange(700), gc_id=gc),
        "applications": dict(application_id=ids, borrower_id=borrower, project_id=project,
                             applied_at=date, principal=principal),
        "transactions": dict(application_id=index[visible], event_at=event[visible],
                             available_at=available[visible], amount=amount[visible]),
        "repayments": dict(application_id=ids[keep], event_at=settlement[keep],
                           available_at=settlement_available[keep], amount=principal[keep]),
    }
    for name, columns in tables.items():
        connection.register("source", pd.DataFrame(columns))
        connection.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM source")
        connection.unregister("source")


def snapshot(connection, cutoff=CUTOFF):
    connection.execute("SET VARIABLE cutoff = ?", [cutoff.to_pydatetime()])
    return connection.sql((ROOT / "features.sql").read_text()).df()
