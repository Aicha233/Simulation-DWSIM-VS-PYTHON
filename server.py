# API FastAPI pour la simulation OTEC (NH3, Peng-Robinson / thermo)
# Lancement :  uvicorn server:app --reload      puis  http://127.0.0.1:8000
import math
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from otec_model import (
    W_TO_KCALH, build_flasher, solve_cycle, condenser, evaporator, saturation_dome,
)

BASE = Path(__file__).parent
app = FastAPI(title="OTEC Rankine NH3 – API")

constants, flasher = build_flasher("ammonia")
MW = constants.MWs[0]

# --------------------------------------------------------------------------
# Références DWSIM (document)
# --------------------------------------------------------------------------
REF_NH3 = {
    "1":  dict(T=20.0,    P=8.43441, VF=1.0),
    "2":  dict(T=9.99996, P=6.05127, VF=0.9847),
    "3":  dict(T=9.99996, P=6.05127, VF=0.0),
    "4":  dict(T=10.077,  P=8.43441, VF=0.0),
    "1A": dict(T=20.0,    P=8.43441, VF=1.0),
}
REF_E1, REF_E4 = 27695.64, 444.33
REF_SURF = dict(T_out=23.4342, m=180771.0)
REF_DEPTH = dict(T_out=7.04328, m=35356.4)


class Params(BaseModel):
    m_nh3: float = 1000.0
    T_evap: float = 20.0
    T_cond: float = 10.0
    eta_t: float = 1.0
    eta_p: float = 0.75
    mode: Literal["design", "rating"] = "design"
    Ts_in: float = 25.0
    Ts_out: float = 23.4342
    ms: float = 180771.0
    Td_in: float = 5.0
    Td_out: float = 7.04328
    md: float = 35356.4
    dTmin: float = 0.0


class SensReq(BaseModel):
    params: Params
    variable: Literal["T_evap", "T_cond", "eta_t", "eta_p"]
    lo: float
    hi: float
    n: int = 15


def num(x):
    # float compatible JSON (NaN/inf -> None)
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


@lru_cache(maxsize=1)
def dome_data():
    d = saturation_dome(flasher, constants)
    return {k: [num(v) for v in d[:, i]] for i, k in
            enumerate(["T", "P", "sL", "sV", "hL", "hV"])}


def stream_dict(s):
    d = asdict(s)
    return {k: (num(v) if isinstance(v, float) else v) for k, v in d.items()}


@app.post("/api/simulate")
def simulate(p: Params):
    try:
        cyc = solve_cycle(flasher, MW, p.m_nh3, p.T_evap, p.T_cond, p.eta_t, p.eta_p)
        design = p.mode == "design"
        cond = condenser(flasher, cyc, p.mode, p.Td_in,
                         T_out=p.Td_out if design else None,
                         m_w=None if design else p.md, dTmin=p.dTmin)
        evap = evaporator(cyc, p.mode, p.Ts_in,
                          T_out=p.Ts_out if design else None,
                          m_w=None if design else p.ms, dTmin=p.dTmin)
    except Exception as e:  # erreurs de flash, entrées incohérentes...
        raise HTTPException(status_code=422, detail=f"Erreur de calcul : {e}")

    S = cyc.streams
    kcal = lambda kw: kw * 1000 * W_TO_KCALH

    comparison = []

    def add(label, unit, ref, val):
        d = val - ref
        pct = d / ref * 100 if ref else None
        comparison.append(dict(label=label, unit=unit, dwsim=num(ref), python=num(val),
                               diff=num(d), pct=num(pct)))

    for k in ["1", "2", "3", "4", "1A"]:
        add(f"Stream {k} – T", "°C", REF_NH3[k]["T"], S[k].T)
        add(f"Stream {k} – P", "atm", REF_NH3[k]["P"], S[k].P)
        add(f"Stream {k} – VF", "-", REF_NH3[k]["VF"], S[k].VF)
    add("E1 (turbine)", "kcal/h", REF_E1, kcal(cyc.Wt))
    add("E4 (pompe)", "kcal/h", REF_E4, kcal(cyc.Wp))
    add("Surface water out – T", "°C", REF_SURF["T_out"], evap["T_out"])
    add("Surface water – débit", "g/s", REF_SURF["m"], evap["m_w"])
    add("Depth water out – T", "°C", REF_DEPTH["T_out"], cond["T_out"])
    add("Depth water – débit", "g/s", REF_DEPTH["m"], cond["m_w"])

    Q_pre = cyc.n * (cyc.raw["b"].H() - cyc.raw["4"].H()) / 1000.0
    dome = dome_data()

    return dict(
        kpi=dict(Wt=num(cyc.Wt), Wp=num(cyc.Wp), Wnet=num(cyc.Wt - cyc.Wp),
                 eta=num(cyc.eta_th * 100), Wt_kcal=num(kcal(cyc.Wt)),
                 Wp_kcal=num(kcal(cyc.Wp)), Qevap=num(cyc.Qevap),
                 Qcond=num(cyc.Qcond), balance=num(cyc.balance_error)),
        streams=[stream_dict(S[k]) for k in ["1", "2", "3", "4", "1A"]],
        water=[
            dict(name="Surface water in", T=num(evap["T_in"]), m=num(evap["m_w"])),
            dict(name="Surface water out", T=num(evap["T_out"]), m=num(evap["m_w"])),
            dict(name="Depth water in", T=num(cond["T_in"]), m=num(cond["m_w"])),
            dict(name="Depth water out", T=num(cond["T_out"]), m=num(cond["m_w"])),
        ],
        duties=[
            dict(name="X-1 (turbine) – E1", kW=num(cyc.Wt), kcalh=num(kcal(cyc.Wt))),
            dict(name="PUMP-1 – E4", kW=num(cyc.Wp), kcalh=num(kcal(cyc.Wp))),
            dict(name="HX-2 (évaporateur)", kW=num(cyc.Qevap), kcalh=num(kcal(cyc.Qevap))),
            dict(name="HX-3 (condenseur)", kW=num(cyc.Qcond), kcalh=num(kcal(cyc.Qcond))),
        ],
        approach=dict(hx2_hot=num(evap["hot_end"]), hx2_cold=num(evap["cold_end"]),
                      hx2_pinch=num(evap["pinch"]), hx3_hot=num(cond["approach_hot"]),
                      hx3_cold=num(cond["approach_cold"])),
        cond_out=stream_dict(cond["nh3_out"]),
        warnings=cond["warnings"] + evap["warnings"],
        comparison=comparison,
        diagrams=dict(
            dome=dome,
            ts=[dict(x=num(S[k].S), y=num(S[k].T), label=lab) for k, lab in
                [("1", "1"), ("2", "2"), ("3", "3"), ("4", "4"), ("b", "b"), ("1", "1")]],
            ph=[dict(x=num(S[k].H), y=num(S[k].P), label=lab) for k, lab in
                [("1", "1"), ("2", "2"), ("3", "3"), ("4", "4"), ("b", "b"), ("1", "1")]],
            hx2=dict(nh3=[dict(x=0, y=num(S["4"].T)), dict(x=num(Q_pre), y=num(S["b"].T)),
                          dict(x=num(cyc.Qevap), y=num(S["1"].T))],
                     water=[dict(x=0, y=num(evap["T_out"])),
                            dict(x=num(evap["Q"]), y=num(evap["T_in"]))]),
            hx3=dict(nh3=[dict(x=0, y=num(S["2"].T)), dict(x=num(cond["Q"]), y=num(S["3"].T))],
                     water=[dict(x=0, y=num(cond["T_out"])),
                            dict(x=num(cond["Q"]), y=num(cond["T_in"]))]),
        ),
    )


@app.post("/api/sensitivity")
def sensitivity(req: SensReq):
    b = req.params
    xs = np.linspace(req.lo, req.hi, max(3, min(req.n, 60)))
    out = []
    for x in xs:
        kw = dict(T_evap=b.T_evap, T_cond=b.T_cond, eta_t=b.eta_t, eta_p=b.eta_p)
        kw[req.variable] = float(x)
        try:
            c = solve_cycle(flasher, MW, b.m_nh3, **kw)
            out.append(dict(x=num(x), Wnet=num(c.Wt - c.Wp), eta=num(c.eta_th * 100)))
        except Exception:
            out.append(dict(x=num(x), Wnet=None, eta=None))
    return out


# --------------------------------------------------------------------------
# Frontend statique
# --------------------------------------------------------------------------
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")


@app.get("/")
def index():
    return FileResponse(BASE / "static" / "index.html")
