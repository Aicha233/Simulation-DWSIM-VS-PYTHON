# Modèle du cycle de Rankine OTEC à l'ammoniac (boucle fermée)
# Package thermodynamique : Peng-Robinson (bibliothèque `thermo`)
# Boucle :  1 -> Turbine X-1 -> 2 -> Condenseur HX-3 -> 3 -> Pompe -> 4 -> Évaporateur HX-2 -> 1A (=1)
from dataclasses import dataclass

import numpy as np
from thermo import (
    ChemicalConstantsPackage,
    PRMIX,
    CEOSLiquid,
    CEOSGas,
    FlashPureVLS,
    Chemical,
)

ATM = 101325.0               # Pa
W_TO_KCALH = 3600.0 / 4184.0  # 1 W = 0.8598 kcal/h


# --------------------------------------------------------------------------
# Thermodynamique NH3
# --------------------------------------------------------------------------
def build_flasher(fluid: str = "ammonia"):
    # Construit le flasher Peng-Robinson pour un corps pur.
    constants, correlations = ChemicalConstantsPackage.from_IDs([fluid])
    eos_kwargs = dict(Tcs=constants.Tcs, Pcs=constants.Pcs, omegas=constants.omegas)
    gas = CEOSGas(PRMIX, eos_kwargs, HeatCapacityGases=correlations.HeatCapacityGases)
    liq = CEOSLiquid(PRMIX, eos_kwargs, HeatCapacityGases=correlations.HeatCapacityGases)
    flasher = FlashPureVLS(constants, correlations, gas=gas, liquids=[liq], solids=[])
    return constants, flasher


def _vapor_fraction(state) -> float:
    if state.gas is None:
        return 0.0
    beta = getattr(state, "gas_beta", None)
    return float(beta) if beta is not None else 1.0


@dataclass
class Stream:
    name: str
    T: float    # °C
    P: float    # atm
    VF: float   # fraction vapeur (molaire = massique, corps pur)
    H: float    # kJ/kg
    S: float    # kJ/kg/K
    m: float    # g/s


def to_stream(name, st, MW, m_gs) -> Stream:
    return Stream(
        name=name,
        T=st.T - 273.15,
        P=st.P / ATM,
        VF=_vapor_fraction(st),
        H=st.H() / MW,   # J/mol / (g/mol) = kJ/kg
        S=st.S() / MW,
        m=m_gs,
    )


@dataclass
class Cycle:
    streams: dict      # Stream par nom : '1','2','3','4','1A','b' (bulle à P haute)
    raw: dict          # états thermo bruts
    n: float           # mol/s
    MW: float
    Wt: float          # kW (turbine)
    Wp: float          # kW (pompe)
    Qevap: float       # kW
    Qcond: float       # kW
    eta_th: float
    balance_error: float  # kW (doit être ~0)


def solve_cycle(flasher, MW, m_gs, T_evap, T_cond, eta_t=1.0, eta_p=0.75) -> Cycle:
    # Résout le cycle. T_evap : T de sortie évaporateur (vapeur saturée),
    # T_cond : T de sortie condenseur (liquide saturé), en °C.
    n = m_gs / MW

    s1 = flasher.flash(T=T_evap + 273.15, VF=1)
    s3 = flasher.flash(T=T_cond + 273.15, VF=0)
    P1, P2 = s1.P, s3.P

    # Turbine
    s2s = flasher.flash(P=P2, S=s1.S())
    h2 = s1.H() - eta_t * (s1.H() - s2s.H())
    s2 = flasher.flash(P=P2, H=h2)

    # Pompe
    s4s = flasher.flash(P=P1, S=s3.S())
    h4 = s3.H() + (s4s.H() - s3.H()) / eta_p
    s4 = flasher.flash(P=P1, H=h4)

    # Liquide saturé à la pression haute (pour le pincement dans l'évaporateur)
    sb = flasher.flash(P=P1, VF=0)

    Wt = n * (s1.H() - s2.H()) / 1000.0
    Wp = n * (s4.H() - s3.H()) / 1000.0
    Qe = n * (s1.H() - s4.H()) / 1000.0
    Qc = n * (s2.H() - s3.H()) / 1000.0

    raw = {"1": s1, "2": s2, "3": s3, "4": s4, "b": sb}
    streams = {k: to_stream(k, v, MW, m_gs) for k, v in raw.items()}
    streams["1A"] = to_stream("1A", s1, MW, m_gs)

    return Cycle(
        streams=streams, raw=raw, n=n, MW=MW,
        Wt=Wt, Wp=Wp, Qevap=Qe, Qcond=Qc,
        eta_th=(Wt - Wp) / Qe,
        balance_error=(Qe - Qc) - (Wt - Wp),
    )


# --------------------------------------------------------------------------
# Eau (côté échangeurs)
# --------------------------------------------------------------------------
def cp_water(T_c: float) -> float:
    # Cp massique de l'eau liquide (J/kg/K) à T (°C), 1 atm.
    try:
        return float(Chemical("water", T=T_c + 273.15, P=ATM).Cpl)
    except Exception:
        return 4186.0


def condenser(flasher, cyc: Cycle, mode, T_in, T_out=None, m_w=None, dTmin=0.0):
    # HX-3. mode = 'design' (T_out fixée -> débit calculé)
    # ou 'rating' (débit fixé -> T_out calculée, avec limite thermodynamique).
    Q = cyc.Qcond * 1000.0  # W
    T_nh3 = cyc.streams["3"].T
    warns = []
    out3 = cyc.streams["3"]

    if mode == "design":
        cp = cp_water((T_in + T_out) / 2)
        m_w = Q / (cp * (T_out - T_in)) * 1000.0  # g/s
        Tw_out, Qa = T_out, Q
    else:
        cp = cp_water(T_in + 2.5)
        Tw_raw = T_in + Q / ((m_w / 1000.0) * cp)
        Tw_max = T_nh3 - dTmin
        if Tw_raw <= Tw_max:
            Tw_out, Qa = Tw_raw, Q
        else:
            # Limite thermodynamique : l'eau sort à la température du NH3
            Tw_out = Tw_max
            Qa = (m_w / 1000.0) * cp * (Tw_out - T_in)
            h_out = cyc.raw["2"].H() - Qa / cyc.n
            st = flasher.flash(P=cyc.raw["2"].P, H=h_out)
            out3 = to_stream("3 (non condensé)", st, cyc.MW, cyc.streams["3"].m)
            warns.append(
                f"Débit d'eau profonde insuffisant : l'eau atteint la température du NH₃ "
                f"({Tw_out:.5f} °C) et le NH₃ sort avec VF = {out3.VF:.3f}. "
                f"Le débit minimal théorique (approche nulle) est ≈ "
                f"{Q / (cp * (Tw_max - T_in)) * 1000:.0f} g/s ; en pratique il en faut davantage."
            )

    return dict(m_w=m_w, T_in=T_in, T_out=Tw_out, Q=Qa / 1000.0, cp=cp,
                nh3_out=out3, warnings=warns,
                approach_hot=cyc.streams["2"].T - Tw_out,
                approach_cold=T_nh3 - T_in)


def evaporator(cyc: Cycle, mode, T_in, T_out=None, m_w=None, dTmin=0.0):
    # HX-2 (eau chaude de surface -> NH3).
    Q = cyc.Qevap * 1000.0
    warns = []
    if mode == "design":
        cp = cp_water((T_in + T_out) / 2)
        m_w = Q / (cp * (T_in - T_out)) * 1000.0
        Tw_out = T_out
    else:
        cp = cp_water(T_in - 0.75)
        Tw_out = T_in - Q / ((m_w / 1000.0) * cp)

    # Température de l'eau au point de bulle du NH3 (zone de pincement)
    Q_pre = cyc.n * (cyc.raw["b"].H() - cyc.raw["4"].H())
    Tw_bulle = Tw_out + Q_pre / ((m_w / 1000.0) * cp)
    pinch = Tw_bulle - cyc.streams["1"].T
    hot_end = T_in - cyc.streams["1"].T
    cold_end = Tw_out - cyc.streams["4"].T
    if min(pinch, hot_end, cold_end) < dTmin or min(pinch, hot_end, cold_end) < 0:
        warns.append(
            f"Pincement violé dans HX-2 (min ΔT = {min(pinch, hot_end, cold_end):.2f} K)."
        )
    return dict(m_w=m_w, T_in=T_in, T_out=Tw_out, Q=Q / 1000.0, cp=cp,
                warnings=warns, pinch=pinch, hot_end=hot_end, cold_end=cold_end)


# --------------------------------------------------------------------------
# Courbe de saturation (pour les diagrammes)
# --------------------------------------------------------------------------
def saturation_dome(flasher, constants, n=60):
    # Colonnes : T(°C), P(atm), s_liq, s_vap (kJ/kg/K), h_liq, h_vap (kJ/kg).
    MW, Tc = constants.MWs[0], constants.Tcs[0]
    rows = []
    for T in np.linspace(235.0, Tc - 2.0, n):
        try:
            l = flasher.flash(T=T, VF=0)
            v = flasher.flash(T=T, VF=1)
            rows.append((T - 273.15, l.P / ATM, l.S() / MW, v.S() / MW,
                         l.H() / MW, v.H() / MW))
        except Exception:
            continue
    return np.array(rows)
