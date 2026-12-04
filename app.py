"""Run:  pip install streamlit matplotlib   then   python -m streamlit run app.py"""
from dataclasses import replace
import matplotlib.pyplot as plt
import streamlit as st
st.set_page_config(page_title="Turbofan Brayton Cycle", layout="wide")
try:
    from animation import HEIGHT, engine_html
    from engine import (FUELS_MJ_PER_KG, PRESETS, REF_RPM, TGT_LIMITS_C, Inputs, cycle_points, energy_table,
                        ideal_points, isa, s_of, solve, tgt_suggestions, v_of)
    from game import GAME_HEIGHT, game_html
    from modes import BLURB, GLOSSARY, GUIDE_STEPS, MODES, SHORT, explain_changes, snapshot, tgt_status
    from theory import render_theory
except ImportError as e:
    st.error(f"A project file is missing or out of date: {e}. Keep app.py, engine.py, animation.py, game.py, "
             "modes.py, theory.py and the web/ folder together.")
    st.stop()

ss = st.session_state
KEYS = ["V0", "bypass", "fan_pr", "n_comp", "n_turb", "fan_dia", "fuel"]
for k in KEYS + ["far_pct", "alt", "d_isa", "T0m", "rhom", "atm_src", "mode", "preset", "guide_step",
                 "g_isa", "g_tow", "g_fl", "lim_name"]:
    if k in ss:                      # keep a setting's value while its widget is hidden in another mode
        ss[k] = ss[k]


def load_preset():
    inp0, alt0, d0 = PRESETS[ss["preset"]]
    for k in KEYS:
        v = getattr(inp0, k)
        ss[k] = float(v) if k in ("V0", "bypass", "fan_pr", "fan_dia") else (int(v) if k in ("n_comp", "n_turb") else v)
    ss["far_pct"] = round(inp0.far * 100, 2)
    ss["alt"], ss["d_isa"] = float(alt0), float(d0)
    ss["T0m"], ss["rhom"] = float(inp0.T0), float(inp0.rho)
    ss["baseline"] = None


def set_mode(m):
    ss["mode"] = m


def reset_baseline():
    ss["baseline"] = None


def goto(step):
    ss["guide_step"], ss["baseline"] = step, None


def apply_setup(values):
    for k, v in values.items():
        ss[k] = v
    ss["baseline"] = None


if "preset" not in ss:
    ss["preset"] = next(iter(PRESETS))
    load_preset()
if "guide_step" not in ss:
    ss["guide_step"] = 0

# ---------------------------------------------------------------- mode picker on first load
if "mode" not in ss:
    st.title("Turbofan Brayton Cycle Simulator")
    st.markdown("How would you like to explore the engine? **You can switch at any time** from the sidebar.")
    for col, m in zip(st.columns(3), MODES):
        with col:
            st.subheader(m)
            st.markdown(BLURB[m])
            st.button(f"Start in {m} mode", key=f"pick_{m}", on_click=set_mode, args=(m,))
    st.stop()

# ---------------------------------------------------------------- sidebar
sb = st.sidebar
sb.radio("Mode", MODES, key="mode", horizontal=True)
mode = ss["mode"]
sb.caption(SHORT[mode])
sb.selectbox("Starting point" if mode == "Easy" else "Preset", list(PRESETS), key="preset", on_change=load_preset)
sb.subheader("Atmosphere")
manual = False
if mode == "Engineer":
    manual = sb.radio("Source", ["ISA altitude", "Manual T and density"], horizontal=True, key="atm_src") == "Manual T and density"
if manual:
    sb.slider("Ambient temperature (K)", 200.0, 340.0, step=1.0, key="T0m")
    sb.slider("Air density (kg/m3)", 0.1, 1.4, step=0.005, key="rhom")
    T0, rho, alt_v, d_v = ss["T0m"], ss["rhom"], 0.0, 0.0
else:
    sb.slider("Altitude (m)", 0.0, 20000.0, step=100.0, key="alt",
              help="Higher means thinner air, so less air through the engine." if mode == "Easy" else None)
    sb.slider("Day temperature vs standard day (K)" if mode == "Easy" else "ISA temperature offset (K)",
              -40.0, 40.0, step=1.0, key="d_isa",
              help="+ is a hot day, - is a cold day." if mode == "Easy" else None)
    T0, p0, rho = isa(ss["alt"], ss["d_isa"])
    alt_v, d_v = ss["alt"], ss["d_isa"]
    sb.caption(f"T = {T0:.1f} K, p = {p0/1000:.2f} kPa, rho = {rho:.3f} kg/m3")
sb.subheader("Flight and engine")
sb.slider("Flight speed (m/s)" if mode == "Easy" else "Freestream velocity (m/s)", 0.0, 300.0, step=1.0, key="V0")
sb.slider("Throttle (fuel–air ratio, %)" if mode == "Easy" else "Fuel–air ratio (% fuel per kg core air)", 0.5, 4.0, step=0.01,
          key="far_pct", help="More fuel per kg of air: hotter gas, more thrust, higher temperatures." if mode == "Easy" else None)
sb.slider("Bypass ratio", 1.0, 14.0, step=0.1, key="bypass",
          help="Air around the core divided by air through it. Higher is more fuel-efficient." if mode == "Easy" else None)
if mode != "Easy":
    sb.slider("Fan pressure ratio", 1.2, 1.8, step=0.01, key="fan_pr")
if mode == "Engineer":
    sb.slider("Compressor stages (IPC + HPC)", 6, 20, step=1, key="n_comp")
    sb.slider("Turbine stages (HPT + IPT + LPT)", 3, 12, step=1, key="n_turb")
sb.slider("Fan diameter (m)", 1.0, 4.0, step=0.01, key="fan_dia",
          help="A bigger fan swallows more air, so it makes more thrust." if mode == "Easy" else None)
if mode != "Easy":
    sb.selectbox("Fuel", list(FUELS_MJ_PER_KG), key="fuel")

inp = replace(Inputs(), V0=ss["V0"], T0=T0, rho=rho, bypass=ss["bypass"], fan_pr=ss["fan_pr"], n_comp=int(ss["n_comp"]),
              n_turb=int(ss["n_turb"]), far=ss["far_pct"] / 100, fan_dia=ss["fan_dia"], fuel=ss["fuel"])
r = solve(inp)
sb.metric("Turbine entry temperature (result)", f"{r.T['04']:.0f} K", f"{r.T['04'] - 273.15:.0f} C", delta_color="off")
sb.caption("TET is a result, not a setting: it comes from the compressed air's temperature plus the heat from the fuel."
           if mode == "Easy" else
           "TET is not an input. It comes from the combustor energy balance: compressor exit temperature (inlet air + compression) "
           "plus the heat released by the fuel.")
for w in r.warnings:
    if not (mode == "Easy" and w.startswith("TGT")):    # Easy mode shows TGT as a traffic light instead
        st.warning(w)
if not r.ok:
    st.stop()

cur = snapshot(inp, r, alt_v, d_v)
if ss.get("baseline") is None:
    ss["baseline"] = cur


# ---------------------------------------------------------------- shared pieces
def show_tgt_status():
    lvl, msg = tgt_status(r.tgt - 273.15)
    {"ok": st.success, "warn": st.warning, "bad": st.error}[lvl](msg)


def change_box(title="What did my change do?", expanded=True):
    with st.expander(title, expanded=expanded):
        why, lines = explain_changes(ss["baseline"], cur)
        if not why:
            st.markdown("Nothing has changed since the reference. Move a slider and the effect is explained here.")
        else:
            st.markdown("\n\n".join(why))
            st.markdown("**Result changes**\n\n" + "\n".join(lines))
        st.button("Use my current settings as the new reference", on_click=reset_baseline, key=f"ref_{title}")


def tgt_panel(expanded):
    with st.expander("How to meet the TGT limit", expanded=expanded):
        lim_name = st.radio("Limit to meet", ["Take-off (5 min)", "Maximum continuous", "Over-temperature (20 s)"],
                            horizontal=True, key="lim_name")
        lim = {"Take-off (5 min)": TGT_LIMITS_C["take_off"], "Maximum continuous": TGT_LIMITS_C["max_continuous"],
               "Over-temperature (20 s)": TGT_LIMITS_C["over_temp"]}[lim_name]
        base, opts = tgt_suggestions(inp, lim)
        tgt_now = r.tgt - 273.15
        if tgt_now <= lim:
            st.success(f"TGT is {tgt_now:.0f} C, {lim - tgt_now:.0f} C below the {lim:.0f} C limit. No change needed.")
        else:
            st.error(f"TGT is {tgt_now:.0f} C, {tgt_now - lim:.0f} C over the {lim:.0f} C limit. Any one of these changes, "
                     "applied to your current settings, brings it back inside the limit:")
            if opts:
                st.dataframe([{"Change": o_["lever"], "Setting": o_["change"], "New TET (K)": round(o_["tet_k"]),
                               "New TGT (C)": round(o_["tgt_c"]), "Thrust (kN)": round(o_["thrust_kn"], 1),
                               "Thrust change (%)": round(o_["d_thrust_pct"], 1), "TSFC (g/kN.s)": round(o_["tsfc"], 2),
                               "OPR": round(o_["opr"], 1)} for o_ in opts], width="stretch", hide_index=True)
            else:
                st.info("None of the single changes within the slider ranges are enough. Try combining less fuel with a lower "
                        "flight speed or altitude, or a cooler day.")
            st.caption("Why these work: TGT is the temperature entering the LP turbine, so it equals TET minus the temperature the HP and IP "
                       "turbines give up to drive the core compressors. Burning less fuel lowers TET and so TGT directly. More core "
                       "compression (stages or fan pressure ratio) makes the HP/IP turbines extract more work. Bypass ratio, fan diameter "
                       "and turbine stage count do not change it. Other practical levers: reduce thrust setting, take off at lower "
                       "ambient temperature, or derate.")


def perf_metrics(full):
    c = st.columns(4)
    c[0].metric("Net thrust", f"{r.thrust/1e3:.1f} kN")
    c[1].metric("TSFC", f"{r.tsfc:.2f} g/kN.s")
    c[2].metric("TGT (LPT inlet)", f"{r.tgt-273.15:.0f} C")
    c[3].metric("Overall PR", f"{r.opr:.1f}")
    c[0].metric("Thermal eff.", f"{r.eta_th*100:.1f} %")
    c[1].metric("Propulsive eff.", f"{r.eta_p*100:.1f} %")
    c[2].metric("Overall eff.", f"{r.eta_o*100:.1f} %")
    c[3].metric("Ideal Brayton eff.", f"{r.eta_ideal*100:.1f} %")
    c[0].metric("TET (result)", f"{r.T['04']:.0f} K")
    c[1].metric("HPC exit T3", f"{r.T['03']:.0f} K")
    c[2].metric("Fuel–air ratio", f"{r.f*100:.2f} %")
    c[3].metric("Inlet stagnation T02", f"{r.T['02']:.0f} K")
    c[0].metric("Fuel flow", f"{r.fuel_flow:.2f} kg/s")
    c[1].metric("Air mass flow", f"{r.m_total:.0f} kg/s")
    c[2].metric("Core jet speed", f"{r.core.V:.0f} m/s")
    c[3].metric("Fan jet speed", f"{r.fan.V:.0f} m/s")


def shaft_block():
    st.subheader("Shaft speeds")
    s = st.columns(4)
    for col, (n, lab) in zip(s, [("N1", "N1 (LP / fan)"), ("N2", "N2 (IP)"), ("N3", "N3 (HP)")]):
        if n in r.rpm:
            col.metric(lab, f"{r.rpm[n]:,.0f} rpm", f"{r.rpm[n]/REF_RPM[n]*100:.1f} % of XWB 100%", delta_color="off")
    s[3].metric("Fan tip speed", f"{r.fan_tip_speed:.0f} m/s", f"relative M ~ {r.fan_tip_mach:.2f}", delta_color="off")
    st.caption("Speeds come from a mean-line estimate (stage work = loading × U²), with loading and mean diameters "
               "calibrated so the XWB-84 take-off case reproduces its certified speeds (N1 99.1%, N2 100%, N3 97.4%). "
               "Reference 100% speeds: 2700 / 8200 / 12600 rpm. Treat other engine sizes as estimates.")


def guide_panel():
    step, n = ss["guide_step"], len(GUIDE_STEPS)
    s = GUIDE_STEPS[step]
    st.progress((step + 1) / n, text=f"Step {step + 1} of {n}")
    st.subheader(s["title"])
    st.markdown(s["story"])
    st.info("**Try this:** " + s["task"])
    if s["setup"]:
        st.button("Set this up for me", on_click=apply_setup, args=(s["setup"],), key=f"setup_{step}")
    if s["goal"]:
        ok, msg = s["goal"](cur)
        (st.success if ok else st.warning)(("✓ " if ok else "Goal: ") + msg)
    with st.expander("Why does this happen?"):
        st.markdown(s["why"])
    b1, b2 = st.columns(2)
    b1.button("← Back", on_click=goto, args=(step - 1,), disabled=step == 0, key="g_back")
    b2.button("Next →", on_click=goto, args=(step + 1,), disabled=step == n - 1, key="g_next")
    st.markdown("##### What your change did")
    why, lines = explain_changes(ss["baseline"], cur)
    if not why:
        st.caption("Move a slider in the sidebar and the effect is explained here, in plain words.")
    else:
        st.markdown("\n\n".join(why))
        st.markdown("\n".join(lines))


def cycle_tab():
    real, marks = cycle_points(r)
    ideal, imarks = ideal_points(inp, r)
    panels = [("T-s diagram", s_of, lambda T, p: T, "Entropy s (J/kg.K, relative)", "Temperature (K)", False)]
    if mode != "Easy":
        panels.append(("p-v diagram", lambda T, p: v_of(T, p), lambda T, p: p / 1e3, "Specific volume v (m3/kg)", "Pressure (kPa)", False))
    for col, (title, fx, fy, xl, yl, logy) in zip(st.columns(len(panels)), panels):
        fig, ax = plt.subplots(figsize=(6, 4.4))
        ax.plot([fx(*q) for q in ideal], [fy(*q) for q in ideal], "--", lw=1.4, label="Ideal Brayton")
        ax.plot([fx(*q) for q in real], [fy(*q) for q in real], lw=2.2, label="Real engine")
        for nme, q in marks.items():
            ax.plot(fx(*q), fy(*q), "ko", ms=4); ax.annotate(nme, (fx(*q), fy(*q)), xytext=(4, 4), textcoords="offset points")
        ax.set_xlim(left=0); ax.set_ylim(bottom=0)
        ax.set_xlabel(xl); ax.set_ylabel(yl); ax.set_title(title); ax.grid(alpha=.3); ax.legend()
        col.pyplot(fig)
        plt.close(fig)
    if mode == "Easy":
        st.markdown("**How to read this:** the solid loop is your engine. Going **up** is compression (the air gets squeezed and hot). "
                    "Going **right** is where fuel is burned. Coming back **down** is the turbine and nozzle taking energy out. "
                    "The dashed loop is a perfect engine with no losses. The gap between them is what is lost in a real engine.")
        return
    st.caption("States: 0 ambient, 02 inlet exit, 013 fan, 025 IPC exit, 03 HPC exit, 04 TET, 05 LPT exit, 9 core nozzle exit. "
               "Plotted with air constants (R = 287 J/kg.K, cp = 1005 J/kg.K); v = RT/p. "
               "The ideal cycle uses the same inlet total conditions, OPR and TET with no losses.")
    rows = energy_table(inp, r)
    if mode == "Medium":
        st.markdown("**Reading the diagrams:** on T–s, compression moves up, combustion moves right, expansion moves down. "
                    "On p–v (plain linear axes), compression moves up and to the left, and expansion moves down and to the right. The area between the real and ideal loops is lost work.")
        with st.expander("First law by component (simplified)"):
            st.markdown("For each component the energy balance is **q − w = Δh + ΔKE**; losses show up as extra work in compressors, "
                        "less work out of turbines, and less kinetic energy from nozzles. kJ per kg of the stream.")
            st.dataframe([{"Component": x["Component"], "Heat in q": x["q"], "Work out w": x["w"], "Δh": x["dh"], "ΔKE": x["dKE"],
                           "Isentropic eff.": x["eta_s"]} for x in rows], width="stretch", hide_index=True)
        return
    st.subheader("First law by component")
    st.markdown("Steady-flow energy equation for each component: **q − w = Δh + ΔKE** (w = work out of the gas). "
                "Efficiencies enter as extra shaft work in compressors, lost work in turbines and reduced "
                "kinetic energy in nozzles. Values in kJ per kg of the stream through the component.")
    st.dataframe([{"Component": x["Component"], "q": x["q"], "w": x["w"], "Δh": x["dh"], "ΔKE": x["dKE"],
                   "Isentropic eff.": x["eta_s"], "Lost work T0·s_gen": x["lost"], "q−w−Δh−ΔKE": x["residual"]}
                  for x in rows], width="stretch", hide_index=True)
    st.caption("Lost work = T0 · entropy generated (compressors, turbines, burner pressure drop) or the kinetic energy "
               "short of ideal expansion (nozzles). The residual column checks that the first law closes.")


def game_tab():
    st.markdown("**Flight-cycle challenge.** Fly one full engine cycle on a twin-engine wide-body powered by the engine "
                "in the sidebar: start-up, taxi, take-off, climb, cruise, descent, landing and shutdown. You control the "
                "engines (starter, fuel switch, thrust lever, reversers). The autopilot flies the path. The charts plot "
                "live as the mission plays out.")
    g = st.columns(4)
    g_isa = g[0].slider("Day temperature (ISA offset, K)", -20, 25, 0, 5, key="g_isa",
                        help="Hot days raise TGT for the same lever position, so you may have to derate.")
    g_tow = g[1].slider("Take-off mass (t)", 180, 280, 220, 10, key="g_tow",
                        help="Heavier means a longer take-off roll, a slower climb and a lower ceiling.")
    g_fl = g[2].select_slider("Cruise level", [290, 310, 330, 350, 370, 390, 410], 350, key="g_fl",
                              format_func=lambda v: f"FL{v}")
    g_h = g[3].select_slider("Window height (px)", [1000, 1150, 1350, 1500, 1700], 1350, key="g_h",
                             help="The game fills this window. Use a taller window on a big screen, a shorter one on a laptop.")
    html = game_html(inp, dict(dISA=float(g_isa), tow=g_tow * 1000.0, cruiseFt=g_fl * 100.0))
    if html is None:
        st.error("This engine design does not solve at sea-level take-off conditions, so it cannot be flown. "
                 "Adjust the sidebar (it needs at least two HP compressor stages).")
    else:
        # A fixed height: the game page lays itself out to fill exactly this window.
        st.iframe(html, height=int(g_h), tab_index=0)
    st.caption("Engine design (bypass ratio, fan pressure ratio, stages, fuel-air ratio, fan diameter, fuel) comes from the "
               "sidebar. The thrust lever's 100% is your sidebar fuel-air ratio at sea-level take-off. The sidebar's "
               "atmosphere and flight speed are not used here; the mission has its own. Changing any setting restarts "
               "the mission.")
    st.caption("The equations behind the game are in the Theory tab (sections 10 and 11).")


# ---------------------------------------------------------------- tabs per mode
if mode == "Easy":
    t_main, t_cyc, t_theory = st.tabs(["Guided tour", "Cycle diagrams", "Theory"])
    with t_main:
        left, right = st.columns([2, 3])
        with left:
            guide_panel()
        with right:
            st.iframe(engine_html(inp, r), height=HEIGHT + 10)
            c = st.columns(4)
            c[0].metric("Thrust", f"{r.thrust/1e3:.0f} kN")
            c[1].metric("Fuel economy (TSFC)", f"{r.tsfc:.2f}", help="g of fuel per kN of thrust per second. Lower is better.")
            c[2].metric("TGT", f"{r.tgt-273.15:.0f} C")
            c[3].metric("Air through engine", f"{r.m_total:.0f} kg/s")
            show_tgt_status()
        with st.expander("Glossary"):
            for term, text in GLOSSARY.items():
                st.markdown(f"**{term}.** {text}")
    with t_cyc:
        cycle_tab()
    with t_theory:
        render_theory(mode)
else:
    tgt_panel(expanded=(mode == "Engineer" and (r.tgt - 273.15) > 900))
    t_main, t_cyc, t_game, t_theory = st.tabs(
        ["Steady-state steady flow", "Cycle diagrams" if mode == "Medium" else "Cycle diagrams and first law", "Cruise test", "Theory"])
    with t_main:
        st.iframe(engine_html(inp, r), height=HEIGHT + 10)
        st.caption("Live cutaway of the steady operating point. Rotor speeds (slow motion), gas colour and the readouts follow your sliders. "
                   "Blue = cold, red = hot. Fly the Cruise test tab to see the engine respond over a whole flight.")
        if mode == "Medium":
            change_box(expanded=False)
        st.subheader("Performance")
        perf_metrics(full=True)
        shaft_block()
    with t_cyc:
        cycle_tab()
    with t_game:
        game_tab()
    with t_theory:
        render_theory(mode)
