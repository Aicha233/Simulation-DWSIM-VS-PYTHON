
"""
Application web : cycle de Rankine OTEC (NH3) – comparaison Python (thermo) vs DWSIM
Lancement :  streamlit run app.py
"""
import io
 
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st
 
from otec_model import (
    ATM, W_TO_KCALH, build_flasher, solve_cycle, condenser, evaporator, saturation_dome,
)
 
st.set_page_config(page_title="OTEC Rankine NH₃ – Python vs DWSIM", layout="wide")
 
# --------------------------------------------------------------------------
# Résultats de référence (document DWSIM)
# --------------------------------------------------------------------------
REF_NH3 = {
    "1":  dict(T=20.0,    P=8.43441, VF=1.0),
    "1A": dict(T=20.0,    P=8.43441, VF=1.0),
    "2":  dict(T=9.99996, P=6.05127, VF=0.9847),
    "3":  dict(T=9.99996, P=6.05127, VF=0.0),
    "4":  dict(T=10.077,  P=8.43441, VF=0.0),
}
REF_E1, REF_E4 = 27695.64, 444.33                       # kcal/h
REF_SURF = dict(T_in=25.0, T_out=23.4342, m=180771.0)   # g/s
REF_DEPTH = dict(T_in=5.0, T_out=7.04328, m=35356.4)    # g/s
 
 
# --------------------------------------------------------------------------
# Cache
# --------------------------------------------------------------------------
@st.cache_resource
def get_thermo():
    constants, flasher = build_flasher("ammonia")
    return constants, flasher
 
 
@st.cache_data
def get_dome():
    constants, flasher = get_thermo()
    return saturation_dome(flasher, constants)
 
 
constants, flasher = get_thermo()
MW = constants.MWs[0]
 
# --------------------------------------------------------------------------
# Barre latérale
# --------------------------------------------------------------------------
st.sidebar.header("Paramètres du cycle (NH₃)")
m_nh3 = st.sidebar.number_input("Débit NH₃ (g/s)", 100.0, 10000.0, 1000.0, 50.0)
T_evap = st.sidebar.number_input("T sortie évaporateur / Stream 1 (°C)", 5.0, 40.0, 20.0, 0.5)
T_cond = st.sidebar.number_input("T sortie condenseur / Stream 3 (°C)", -5.0, 25.0, 10.0, 0.5)
eta_t = st.sidebar.slider("Rendement isentropique turbine", 0.50, 1.00, 1.00, 0.01)
eta_p = st.sidebar.slider("Rendement isentropique pompe", 0.30, 1.00, 0.75, 0.01)
 
st.sidebar.header("Échangeurs (eau)")
mode_label = st.sidebar.radio(
    "Mode de calcul",
    ["Dimensionnement (T sorties fixées → débits calculés)",
     "Vérification (débits fixés → T sorties calculées)"],
)
mode = "design" if mode_label.startswith("Dim") else "rating"
 
st.sidebar.subheader("Eau de surface (HX-2)")
Ts_in = st.sidebar.number_input("T entrée (°C)", 10.0, 40.0, 25.0, 0.5, key="tsi")
if mode == "design":
    Ts_out = st.sidebar.number_input("T sortie (°C)", 5.0, 40.0, 23.4342, 0.1, format="%.4f", key="tso")
    ms = None
else:
    ms = st.sidebar.number_input("Débit (g/s)", 1000.0, 1e7, 180771.0, 1000.0, key="ms")
    Ts_out = None
 
st.sidebar.subheader("Eau profonde (HX-3)")
Td_in = st.sidebar.number_input("T entrée (°C)", 0.0, 15.0, 5.0, 0.5, key="tdi")
if mode == "design":
    Td_out = st.sidebar.number_input("T sortie (°C)", 0.0, 15.0, 7.04328, 0.1, format="%.5f", key="tdo")
    md = None
else:
    md = st.sidebar.number_input("Débit (g/s)", 1000.0, 1e7, 35356.4, 1000.0, key="md")
    Td_out = None
 
dTmin = st.sidebar.number_input("Approche minimale ΔT_min (K)", 0.0, 5.0, 0.0, 0.1)
 
# --------------------------------------------------------------------------
# Calcul
# --------------------------------------------------------------------------
try:
    cyc = solve_cycle(flasher, MW, m_nh3, T_evap, T_cond, eta_t, eta_p)
    cond = condenser(flasher, cyc, mode, Td_in, T_out=Td_out, m_w=md, dTmin=dTmin)
    evap = evaporator(cyc, mode, Ts_in, T_out=Ts_out, m_w=ms, dTmin=dTmin)
except Exception as e:
    st.error(f"Erreur de calcul : {e}")
    st.stop()
 
S = cyc.streams
st.title("Cycle de Rankine OTEC à l'ammoniac — Python vs DWSIM")
st.caption("Package thermodynamique : Peng-Robinson (thermo) • Boucle fermée NH₃ • "
           "Eau de surface (chaud) / eau profonde (froid)")
 
for w in cond["warnings"] + evap["warnings"]:
    st.warning(w)
 
c1, c2, c3, c4 = st.columns(4)
c1.metric("Travail turbine", f"{cyc.Wt:.2f} kW", f"{cyc.Wt * 1000 * W_TO_KCALH:.0f} kcal/h", delta_color="off")
c2.metric("Travail pompe", f"{cyc.Wp:.3f} kW", f"{cyc.Wp * 1000 * W_TO_KCALH:.1f} kcal/h", delta_color="off")
c3.metric("Travail net", f"{cyc.Wt - cyc.Wp:.2f} kW")
c4.metric("Rendement thermique", f"{cyc.eta_th * 100:.2f} %")
st.caption(f"Bilan d'énergie du cycle (Q_evap − Q_cond − W_net) = {cyc.balance_error:.2e} kW")
 
tab_res, tab_cmp, tab_diag, tab_sens, tab_notes = st.tabs(
    ["Résultats", "Comparaison DWSIM", "Diagrammes", "Sensibilité", "Notes"])
 
# --------------------------------------------------------------------------
# Résultats
# --------------------------------------------------------------------------
with tab_res:
    st.subheader("Courants d'ammoniac")
    df = pd.DataFrame([{
        "Courant": k, "T (°C)": s.T, "P (atm)": s.P, "Débit (g/s)": s.m,
        "Fraction vapeur": s.VF, "H (kJ/kg)": s.H, "S (kJ/kg/K)": s.S,
    } for k, s in S.items() if k != "b"])
    st.dataframe(df.style.format({"T (°C)": "{:.5f}", "P (atm)": "{:.5f}", "Débit (g/s)": "{:.1f}",
                                  "Fraction vapeur": "{:.4f}", "H (kJ/kg)": "{:.2f}",
                                  "S (kJ/kg/K)": "{:.4f}"}), use_container_width=True, hide_index=True)
 
    st.subheader("Courants d'eau")
    dfw = pd.DataFrame([
        {"Courant": "Surface water in", "T (°C)": evap["T_in"], "Débit (g/s)": evap["m_w"]},
        {"Courant": "Surface water out", "T (°C)": evap["T_out"], "Débit (g/s)": evap["m_w"]},
        {"Courant": "Depth water in", "T (°C)": cond["T_in"], "Débit (g/s)": cond["m_w"]},
        {"Courant": "Depth water out", "T (°C)": cond["T_out"], "Débit (g/s)": cond["m_w"]},
    ])
    st.dataframe(dfw.style.format({"T (°C)": "{:.5f}", "Débit (g/s)": "{:.1f}"}),
                 use_container_width=True, hide_index=True)
 
    st.subheader("Puissances thermiques")
    dfq = pd.DataFrame([
        {"Équipement": "X-1 (turbine) – E1", "kW": cyc.Wt, "kcal/h": cyc.Wt * 1000 * W_TO_KCALH},
        {"Équipement": "PUMP-1 – E4", "kW": cyc.Wp, "kcal/h": cyc.Wp * 1000 * W_TO_KCALH},
        {"Équipement": "HX-2 (évaporateur)", "kW": cyc.Qevap, "kcal/h": cyc.Qevap * 1000 * W_TO_KCALH},
        {"Équipement": "HX-3 (condenseur)", "kW": cyc.Qcond, "kcal/h": cyc.Qcond * 1000 * W_TO_KCALH},
    ])
    st.dataframe(dfq.style.format({"kW": "{:.3f}", "kcal/h": "{:.2f}"}),
                 use_container_width=True, hide_index=True)
 
    st.subheader("Approches de température")
    st.write(
        f"- HX-2 : ΔT extrémité chaude = **{evap['hot_end']:.2f} K**, extrémité froide = **{evap['cold_end']:.2f} K**, "
        f"pincement (point de bulle) = **{evap['pinch']:.2f} K**\n"
        f"- HX-3 : ΔT extrémité chaude = **{cond['approach_hot']:.3f} K**, extrémité froide = **{cond['approach_cold']:.3f} K**"
    )
 
# --------------------------------------------------------------------------
# Comparaison DWSIM
# --------------------------------------------------------------------------
with tab_cmp:
    rows = []
 
    def add(label, ref, val, unit):
        d = val - ref
        pct = (d / ref * 100) if ref not in (0, 0.0) else np.nan
        rows.append({"Grandeur": label, "Unité": unit, "DWSIM": ref, "Python": val,
                     "Écart": d, "Écart (%)": pct})
 
    for k in ["1", "2", "3", "4", "1A"]:
        add(f"Stream {k} – T", REF_NH3[k]["T"], S[k].T, "°C")
        add(f"Stream {k} – P", REF_NH3[k]["P"], S[k].P, "atm")
        add(f"Stream {k} – VF", REF_NH3[k]["VF"], S[k].VF, "-")
    add("E1 (travail turbine)", REF_E1, cyc.Wt * 1000 * W_TO_KCALH, "kcal/h")
    add("E4 (travail pompe)", REF_E4, cyc.Wp * 1000 * W_TO_KCALH, "kcal/h")
    add("Surface water out – T", REF_SURF["T_out"], evap["T_out"], "°C")
    add("Surface water – débit", REF_SURF["m"], evap["m_w"], "g/s")
    add("Depth water out – T", REF_DEPTH["T_out"], cond["T_out"], "°C")
    add("Depth water – débit", REF_DEPTH["m"], cond["m_w"], "g/s")
 
    dfc = pd.DataFrame(rows)
    st.dataframe(
        dfc.style.format({"DWSIM": "{:.5f}", "Python": "{:.5f}", "Écart": "{:+.5f}", "Écart (%)": "{:+.3f}"}),
        use_container_width=True, hide_index=True)
 
    buf = io.StringIO()
    dfc.to_csv(buf, index=False)
    st.download_button("Télécharger la comparaison (CSV)", buf.getvalue(), "comparaison_dwsim_python.csv", "text/csv")
 
    # Graphique des écarts relatifs
    sub = dfc.dropna(subset=["Écart (%)"])
    sub = sub[sub["Unité"] != "-"]
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(sub["Grandeur"], sub["Écart (%)"], color="#3b82f6")
    ax.axvline(0, color="k", lw=0.8)
    ax.set_xlabel("Écart relatif Python − DWSIM (%)")
    ax.invert_yaxis()
    ax.grid(axis="x", alpha=0.3)
    st.pyplot(fig)
 
    st.info(
        "Le **débit d'eau profonde** du document (35 356 g/s) ne peut pas condenser tout le NH₃ si l'eau est "
        "du **liquide** pur : le tableau DWSIM donne à cette eau une fraction de vapeur de 0,17 (artefact "
        "Peng-Robinson), ce qui absorbe artificiellement de l'énergie. En mode *Vérification* avec ce débit, "
        "le modèle Python reproduit le comportement que vous avez observé dans DWSIM (T eau = T NH₃ et VF NH₃ ≈ 0,35)."
    )
 
# --------------------------------------------------------------------------
# Diagrammes
# --------------------------------------------------------------------------
with tab_diag:
    dome = get_dome()
    col_a, col_b = st.columns(2)
 
    # T-s
    fig1, ax1 = plt.subplots(figsize=(6, 5))
    if len(dome):
        ax1.plot(dome[:, 2], dome[:, 0], "k-", lw=1)
        ax1.plot(dome[:, 3], dome[:, 0], "k-", lw=1)
    sb = S["b"]
    path_s = [S["1"].S, S["2"].S, S["3"].S, S["4"].S, sb.S, S["1"].S]
    path_T = [S["1"].T, S["2"].T, S["3"].T, S["4"].T, sb.T, S["1"].T]
    ax1.plot(path_s, path_T, "o-", color="#dc2626")
    for k in ["1", "2", "3", "4"]:
        ax1.annotate(k, (S[k].S, S[k].T), textcoords="offset points", xytext=(6, 6), fontsize=11)
    ax1.set_xlabel("s (kJ/kg/K)")
    ax1.set_ylabel("T (°C)")
    ax1.set_title("Diagramme T–s (NH₃, Peng-Robinson)")
    ax1.grid(alpha=0.3)
    col_a.pyplot(fig1)
 
    # P-h
    fig2, ax2 = plt.subplots(figsize=(6, 5))
    if len(dome):
        ax2.plot(dome[:, 4], dome[:, 1], "k-", lw=1)
        ax2.plot(dome[:, 5], dome[:, 1], "k-", lw=1)
    path_h = [S["1"].H, S["2"].H, S["3"].H, S["4"].H, sb.H, S["1"].H]
    path_P = [S["1"].P, S["2"].P, S["3"].P, S["4"].P, sb.P, S["1"].P]
    ax2.plot(path_h, path_P, "o-", color="#2563eb")
    for k in ["1", "2", "3", "4"]:
        ax2.annotate(k, (S[k].H, S[k].P), textcoords="offset points", xytext=(6, 6), fontsize=11)
    ax2.set_yscale("log")
    ax2.set_xlabel("h (kJ/kg)")
    ax2.set_ylabel("P (atm)")
    ax2.set_title("Diagramme P–h")
    ax2.grid(alpha=0.3, which="both")
    col_b.pyplot(fig2)
 
    # Profils Q-T des échangeurs
    fig3, (axe, axc) = plt.subplots(1, 2, figsize=(12, 4))
    Qe = evap["Q"]
    Qpre = cyc.n * (cyc.raw["b"].H() - cyc.raw["4"].H()) / 1000.0
    axe.plot([0, Qpre, Qe], [S["4"].T, S["b"].T, S["1"].T], "b-o", label="NH₃")
    axe.plot([0, Qe], [evap["T_out"], evap["T_in"]], "r-o", label="Eau de surface")
    axe.set_title("HX-2 – profil de température")
    axe.set_xlabel("Q cumulée (kW)")
    axe.set_ylabel("T (°C)")
    axe.legend()
    axe.grid(alpha=0.3)
 
    Qc = cond["Q"]
    axc.plot([0, Qc], [S["2"].T, S["3"].T], "r-o", label="NH₃ (condensation)")
    axc.plot([0, Qc], [cond["T_out"], cond["T_in"]], "b-o", label="Eau profonde")
    axc.set_title("HX-3 – profil de température")
    axc.set_xlabel("Q cumulée (kW)")
    axc.set_ylabel("T (°C)")
    axc.legend()
    axc.grid(alpha=0.3)
    st.pyplot(fig3)
 
# --------------------------------------------------------------------------
# Sensibilité
# --------------------------------------------------------------------------
with tab_sens:
    st.subheader("Analyse de sensibilité")
    var = st.selectbox("Variable à faire varier",
                       ["T évaporation (°C)", "T condensation (°C)",
                        "Rendement turbine", "Rendement pompe"])
    ranges = {
        "T évaporation (°C)": (T_cond + 2.0, 30.0),
        "T condensation (°C)": (2.0, T_evap - 2.0),
        "Rendement turbine": (0.5, 1.0),
        "Rendement pompe": (0.4, 1.0),
    }
    lo, hi = ranges[var]
    lo, hi = st.slider("Plage", float(min(lo, hi)), float(max(lo, hi)),
                       (float(min(lo, hi)), float(max(lo, hi))))
    xs = np.linspace(lo, hi, 15)
    wnet, eff = [], []
    for x in xs:
        kw = dict(T_evap=T_evap, T_cond=T_cond, eta_t=eta_t, eta_p=eta_p)
        key = {"T évaporation (°C)": "T_evap", "T condensation (°C)": "T_cond",
               "Rendement turbine": "eta_t", "Rendement pompe": "eta_p"}[var]
        kw[key] = x
        try:
            c = solve_cycle(flasher, MW, m_nh3, **kw)
            wnet.append(c.Wt - c.Wp)
            eff.append(c.eta_th * 100)
        except Exception:
            wnet.append(np.nan)
            eff.append(np.nan)
    fig4, ax = plt.subplots(figsize=(8, 4))
    ax.plot(xs, wnet, "o-", color="#16a34a")
    ax.set_xlabel(var)
    ax.set_ylabel("Travail net (kW)", color="#16a34a")
    ax2 = ax.twinx()
    ax2.plot(xs, eff, "s--", color="#9333ea")
    ax2.set_ylabel("Rendement thermique (%)", color="#9333ea")
    ax.grid(alpha=0.3)
    st.pyplot(fig4)
 
# --------------------------------------------------------------------------
# Notes
# --------------------------------------------------------------------------
with tab_notes:
    st.markdown("""
**Modèle**
- NH₃ : équation d'état Peng-Robinson (`thermo`, `FlashPureVLS`), flashs TVF, PVF, PS, PH.
- Turbine : détente de P₁ à P₂ = P_sat(T_cond), rendement isentropique réglable (100 % par défaut, cohérent avec VF₂ = 0,9847).
- Pompe : rendement isentropique 75 % par défaut (retrouve E4 ≈ 444 kcal/h).
- Eau : liquide incompressible, Cp issu de `thermo` à la température moyenne.
- Rendement thermique = (W_turbine − W_pompe) / Q_évaporateur.
 
**Pourquoi des écarts avec DWSIM ?**
1. Les états de référence de l'enthalpie/entropie diffèrent, seules les différences comptent.
2. DWSIM applique Peng-Robinson à l'eau, d'où une fraction de vapeur fictive (0,17) sur l'eau profonde et un écart sur le débit/T de sortie de HX-3.
3. Les tolérances de flash et du recycle (R-1) diffèrent légèrement.
 
**Référence** : Borgnakke & Sonntag, *Fundamentals of Thermodynamics*, 7ᵉ éd., Wiley.
""")
 