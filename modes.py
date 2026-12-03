"""Mode logic for the Streamlit app: mode descriptions, the Easy-mode guided tour, and the
'what did my change do?' explainer used by Easy and Medium modes. No Streamlit calls here."""
from __future__ import annotations

MODES = ["Easy", "Medium", "Engineer"]
BLURB = {
    "Easy": "A guide walks you through the engine one step at a time. Few controls, plain language, and a "
            "running explanation of what each change does and why you would make it.",
    "Medium": "More controls, the thermodynamic cycle diagrams and the flight-cycle test. Short hints and a "
              "'what did my change do?' panel, but no hand-holding.",
    "Engineer": "Everything: every control, the first-law table for each component, TGT fix-it tools, the "
                "flight-cycle test and the full theory.",
}
SHORT = {"Easy": "Guided: a few controls and an assistant.",
         "Medium": "Extra controls, diagrams, hints.",
         "Engineer": "Full controls and analysis."}

GLOSSARY = {
    "Throttle (fuel–air ratio)": "Kilograms of fuel burned per kilogram of air through the core. More fuel means a hotter, more energetic exhaust.",
    "TET": "Turbine entry temperature, the gas temperature leaving the combustor. It is a result of compression and fuel, not a setting.",
    "TGT": "Turbine gas temperature, measured at the LP turbine inlet. This is the number the certification limits (900 C take-off, 850 C continuous) apply to.",
    "Bypass ratio": "Air that goes around the core divided by air that goes through it. High bypass means a big, slow, efficient jet.",
    "TSFC": "Thrust-specific fuel consumption in grams of fuel per kilonewton per second. Lower is better.",
    "Brayton cycle": "Compress the air, add heat at constant pressure, expand through a turbine and nozzle. A jet engine runs this cycle continuously.",
}


def tgt_status(tgt_c: float):
    """('ok'|'warn'|'bad', message) against the EASA XWB limits."""
    if tgt_c > 920:
        return "bad", f"TGT {tgt_c:.0f} C is over the 920 C over-temperature limit."
    if tgt_c > 900:
        return "bad", f"TGT {tgt_c:.0f} C is over the 900 C take-off limit."
    if tgt_c > 850:
        return "warn", f"TGT {tgt_c:.0f} C is above the 850 C continuous limit. Acceptable for a 5-minute take-off only."
    return "ok", f"TGT {tgt_c:.0f} C is within limits."


def snapshot(inp, r, alt, d_isa):
    """Settings and headline results at one moment, so two moments can be compared."""
    ok = r.ok and r.thrust > 0
    return dict(
        vals=dict(far=inp.far * 100, bypass=inp.bypass, fan_dia=inp.fan_dia, alt=alt, V0=inp.V0, d_isa=d_isa,
                  fan_pr=inp.fan_pr, n_comp=inp.n_comp, n_turb=inp.n_turb, fuel=inp.fuel),
        res=dict(thrust=r.thrust / 1e3 if ok else 0.0, tsfc=r.tsfc if ok else 0.0, tet=r.T["04"],
                 tgt=r.tgt - 273.15, eta_o=r.eta_o * 100, mdot=r.m_total, fuel=r.fuel_flow, opr=r.opr,
                 t03=r.T["03"], rho=inp.rho))


def _tgt_note(c):
    lvl, msg = tgt_status(c["tgt"])
    return {"ok": "", "warn": " " + msg, "bad": " **" + msg + "**"}[lvl]


def explain_changes(b, c):
    """Compare two snapshots. Returns (explanations, metric_lines) as markdown strings."""
    bv, cv, br, cr = b["vals"], c["vals"], b["res"], c["res"]
    why = []
    ch = lambda k: (cv[k] != bv[k]) if isinstance(cv[k], str) else abs(cv[k] - bv[k]) > 1e-9
    up = lambda k: cv[k] > bv[k]
    if ch("far"):
        u = up("far")
        why.append(f"**Throttle (fuel–air ratio) {bv['far']:.2f}% → {cv['far']:.2f}%.** {'More' if u else 'Less'} fuel per kilogram of "
                   f"air releases {'more' if u else 'less'} heat in the combustor, so turbine entry temperature went {br['tet']:.0f} → "
                   f"{cr['tet']:.0f} K. {'Hotter' if u else 'Cooler'} gas expands harder through the turbines and nozzles, so thrust went "
                   f"{br['thrust']:.0f} → {cr['thrust']:.0f} kN.{_tgt_note(cr)} This is the main way a pilot sets power, and the "
                   f"temperature limit is what stops you from just adding fuel forever.")
    if ch("bypass"):
        u = up("bypass")
        why.append(f"**Bypass ratio {bv['bypass']:.1f} → {cv['bypass']:.1f}.** {'More' if u else 'Less'} of the air now goes around the core "
                   f"instead of through it. A larger, slower jet wastes less kinetic energy, so fuel economy (TSFC) went "
                   f"{br['tsfc']:.2f} → {cr['tsfc']:.2f} g/kN·s. The core is {'smaller' if u else 'larger'}, so it burns "
                   f"{'less' if cr['fuel'] < br['fuel'] else 'more'} fuel ({br['fuel']:.2f} → {cr['fuel']:.2f} kg/s) and thrust is now {cr['thrust']:.0f} kN. "
                   "Modern airliners use high bypass for exactly this reason.")
    if ch("fan_dia"):
        u = up("fan_dia")
        why.append(f"**Fan diameter {bv['fan_dia']:.2f} → {cv['fan_dia']:.2f} m.** Intake area grows with the square of the diameter, so the engine "
                   f"swallows {'more' if u else 'less'} air ({br['mdot']:.0f} → {cr['mdot']:.0f} kg/s). With the same fuel per kilogram of "
                   f"air, thrust scales with airflow: {br['thrust']:.0f} → {cr['thrust']:.0f} kN. The price in real life is weight and drag.")
    if ch("alt"):
        u = up("alt")
        why.append(f"**Altitude {bv['alt']:,.0f} → {cv['alt']:,.0f} m.** The air is {'thinner' if u else 'denser'}: density went "
                   f"{br['rho']:.3f} → {cr['rho']:.3f} kg/m³, so the engine ingests {'less' if u else 'more'} air ({br['mdot']:.0f} → "
                   f"{cr['mdot']:.0f} kg/s) and thrust went {br['thrust']:.0f} → {cr['thrust']:.0f} kN. That is why aircraft need a lot "
                   "more thrust to climb than to cruise.")
    if ch("V0"):
        u = up("V0")
        why.append(f"**Flight speed {bv['V0']:.0f} → {cv['V0']:.0f} m/s.** Forward speed squeezes the air in before the fan (ram effect), raising "
                   f"inlet pressure. But thrust is the *change* in air speed, and the incoming air is already {cv['V0']:.0f} m/s, so thrust went "
                   f"{br['thrust']:.0f} → {cr['thrust']:.0f} kN. Fuel economy (TSFC) is now {cr['tsfc']:.2f} and overall efficiency "
                   f"{cr['eta_o']:.0f}%; a moving engine does useful work, a parked one does not (efficiency is 0 at standstill).")
    if ch("d_isa"):
        u = up("d_isa")
        why.append(f"**Day temperature {bv['d_isa']:+.0f} → {cv['d_isa']:+.0f} K from standard.** {'Hotter' if u else 'Colder'} air is less dense and "
                   f"starts the cycle {'hotter' if u else 'cooler'}. With the same fuel setting, compressor exit temperature went "
                   f"{br['t03']:.0f} → {cr['t03']:.0f} K and TET went {br['tet']:.0f} → {cr['tet']:.0f} K.{_tgt_note(cr)} "
                   "On a hot day crews often derate (use less fuel) to stay inside the temperature limit.")
    if ch("fan_pr"):
        u = up("fan_pr")
        why.append(f"**Fan pressure ratio {bv['fan_pr']:.2f} → {cv['fan_pr']:.2f}.** The fan squeezes the air {'harder' if u else 'less'}, so "
                   f"overall pressure ratio went {br['opr']:.1f} → {cr['opr']:.1f} and compressor exit temperature {br['t03']:.0f} → "
                   f"{cr['t03']:.0f} K. Thrust is now {cr['thrust']:.0f} kN.")
    if ch("n_comp"):
        u = up("n_comp")
        why.append(f"**Compressor stages {bv['n_comp']} → {cv['n_comp']}.** {'More' if u else 'Fewer'} stages raise overall pressure ratio "
                   f"{br['opr']:.1f} → {cr['opr']:.1f}. A higher pressure ratio means a more efficient cycle (overall efficiency "
                   f"{br['eta_o']:.1f} → {cr['eta_o']:.1f}%), but the turbines give up more work to drive the compressors, so TGT went "
                   f"{br['tgt']:.0f} → {cr['tgt']:.0f} C.")
    if ch("n_turb"):
        why.append(f"**Turbine stages {bv['n_turb']} → {cv['n_turb']}.** More stages extract work more efficiently (each stage does less), "
                   f"so the exhaust pressure and thrust shift slightly ({br['thrust']:.0f} → {cr['thrust']:.0f} kN). TGT is unaffected "
                   "because it is measured before the LP turbine.")
    if ch("fuel"):
        why.append(f"**Fuel {bv['fuel']} → {cv['fuel']}.** Different fuels release different heat per kilogram (heating value). At the same "
                   f"fuel–air ratio, TET went {br['tet']:.0f} → {cr['tet']:.0f} K and thrust {br['thrust']:.0f} → {cr['thrust']:.0f} kN.")
    if len(why) > 1:
        why.insert(0, "_You changed several settings at once, so the before and after numbers below combine their effects. "
                      "Change one thing at a time to see each effect on its own._")
    lines = []
    for label, key, unit, fmt in [("Net thrust", "thrust", "kN", ".1f"), ("Fuel economy (TSFC, lower is better)", "tsfc", "g/kN·s", ".2f"),
                                  ("Turbine entry temperature", "tet", "K", ".0f"), ("TGT", "tgt", "C", ".0f"),
                                  ("Overall efficiency", "eta_o", "%", ".1f"), ("Air mass flow", "mdot", "kg/s", ".0f")]:
        x, y = br[key], cr[key]
        if abs(y - x) > 0.0005 * max(abs(x), 1):
            pct = f" ({(y / x - 1) * 100:+.1f}%)" if x else ""
            lines.append(f"- {label}: {x:{fmt}} → **{y:{fmt}}** {unit}{pct}")
    return why, lines


# ---- Easy-mode guided tour ------------------------------------------------------------------
# setup: sidebar values to apply with the 'Set this up for me' button (floats match the widgets).
GUIDE_STEPS = [
    dict(title="Welcome: what does a jet engine do?",
         story="A turbofan is a machine that **squeezes** air, **burns fuel in it**, and **lets the hot gas push out the back**. "
               "The fan at the front moves a huge amount of air; some goes around the core (bypass) and some goes through it. "
               "Inside the core, compressors squeeze the air, the combustor adds heat, and turbines pull energy out of the hot gas "
               "to spin the fan and compressors. What is left shoots out the nozzle as thrust. Engineers call this the **Brayton cycle**.",
         task="Watch the engine on the right. **Blue** air is cold, **red** is hot. Notice where the colour changes and where the "
              "blades are.",
         why="The loop of compress, heat, expand, exhaust repeats continuously. Heat is only added in the combustor, so that is where "
             "the gas is hottest. The turbines must extract exactly enough energy to drive the compressors and fan.",
         setup=None, goal=None),
    dict(title="Step 1: the throttle",
         story="The throttle on this engine is the **fuel–air ratio**: how much fuel is burned per kilogram of air. "
               "More fuel releases more heat, so the gas leaving the combustor (**TET**) gets hotter, and hotter gas gives more thrust. "
               "But the turbines are made of metal that has a temperature limit.",
         task="Slide **Throttle** up and watch TET, TGT and thrust. Keep going until **TGT passes 900 C** (the take-off limit).",
         why="The combustor energy balance is: heat from fuel + energy of the compressed air = energy of the hot gas. More fuel means a higher "
             "gas temperature. Thrust comes from how fast the exhaust leaves, which rises with temperature.",
         setup=dict(far_pct=2.0, alt=0.0, V0=0.0, d_isa=0.0, bypass=9.3, fan_dia=3.0),
         goal=lambda c: (c["res"]["tgt"] > 900, "You found the limit: TGT is over 900 C." if c["res"]["tgt"] > 900
                         else "Keep raising the throttle until TGT goes over 900 C.")),
    dict(title="Step 2: stay inside the limit",
         story="Real engines have a certified **TGT limit**: 900 C for 5 minutes at take-off, 850 C continuously. "
               "Exceed it and the turbine blades shorten their life, or fail. The engine's job is to give as much thrust as it can *without* crossing the line.",
         task="Now bring **TGT back under 900 C** while keeping thrust above **330 kN**.",
         why="Burning less fuel lowers TET and therefore TGT. The cost is some thrust. In Engineer mode there is a tool that calculates the exact "
             "fuel setting for you, and shows other ways of meeting the limit.",
         setup=dict(far_pct=2.8, alt=0.0, V0=0.0, d_isa=0.0, bypass=9.3, fan_dia=3.0),
         goal=lambda c: (c["res"]["tgt"] <= 900 and c["res"]["thrust"] >= 330,
                         "Done: inside the limit with good thrust." if c["res"]["tgt"] <= 900 and c["res"]["thrust"] >= 330
                         else f"TGT {c['res']['tgt']:.0f} C, thrust {c['res']['thrust']:.0f} kN. Aim for TGT ≤ 900 C and thrust ≥ 330 kN.")),
    dict(title="Step 3: bypass ratio and fuel economy",
         story="A **high bypass ratio** means most air goes around the core. Moving a lot of air a little faster gives the same thrust "
               "with much less wasted energy than moving a little air very fast. That is why airliners have huge fans.",
         task="Raise **Bypass ratio** from about 5 to about 12 and compare **fuel economy (TSFC)** before and after.",
         why="Thrust is mass flow times the *change* in speed. The kinetic energy wasted in the jet is proportional to the speed change squared. "
             "Large mass flow with a small speed change gives the same thrust for much less wasted energy.",
         setup=dict(bypass=5.0, far_pct=2.49, fan_dia=3.0, alt=0.0, V0=0.0, d_isa=0.0),
         goal=lambda c: (c["vals"]["bypass"] >= 10, "Nice: bypass is now high. Look at the TSFC change below." if c["vals"]["bypass"] >= 10
                         else "Raise the bypass ratio to 10 or more.")),
    dict(title="Step 4: fan diameter and airflow",
         story="A bigger fan has a larger intake, so it swallows more air. More air with the same fuel per kilogram means more thrust.",
         task="Increase **Fan diameter** from about 2 m to about 3.5 m and watch the **air mass flow** and thrust.",
         why="Mass flow is air density × intake area × air speed at the fan face. Area grows with the square of the diameter, so doubling the "
             "diameter quadruples the airflow.",
         setup=dict(fan_dia=2.0, bypass=9.3, far_pct=2.49, alt=0.0, V0=0.0, d_isa=0.0),
         goal=lambda c: (c["vals"]["fan_dia"] >= 3.3, "Good: thrust has grown with airflow." if c["vals"]["fan_dia"] >= 3.3
                         else "Make the fan 3.3 m or larger.")),
    dict(title="Step 5: climb to cruise",
         story="High in the sky the air is thin, so the engine takes in less air and makes less thrust. But thin air also means less drag, "
               "and that is where airliners spend most of the flight.",
         task="Set **Altitude** to about 10,600 m and **Speed** to about 250 m/s. Watch what happens to thrust and fuel economy.",
         why="Density at 10.6 km is about a third of sea level, so mass flow drops by a similar amount. Forward speed also reduces the thrust "
             "(the incoming air is already moving). Cruise thrust is a fraction of take-off thrust.",
         setup=dict(alt=0.0, V0=0.0, far_pct=2.49, bypass=9.3, fan_dia=3.0, d_isa=0.0),
         goal=lambda c: (c["vals"]["alt"] >= 9000 and c["vals"]["V0"] >= 200,
                         "You are at cruise conditions." if c["vals"]["alt"] >= 9000 and c["vals"]["V0"] >= 200
                         else "Set altitude ≥ 9,000 m and speed ≥ 200 m/s.")),
    dict(title="Step 6: a hot day",
         story="Hot air is less dense, and it enters the cycle already warm. Same throttle, hotter day: the gas leaving the combustor is hotter "
               "than normal, and TGT can creep over the limit.",
         task="Set **Day temperature** to +25 K, then adjust the **Throttle** so TGT is back under 900 C.",
         why="Compressor exit temperature rises with inlet temperature, so with the same fuel the combustor exit gets hotter. Crews derate "
             "(reduce fuel) on hot days to protect the turbines, giving up some thrust.",
         setup=dict(d_isa=0.0, far_pct=2.49, alt=0.0, V0=0.0, bypass=9.3, fan_dia=3.0),
         goal=lambda c: (c["vals"]["d_isa"] >= 20 and c["res"]["tgt"] <= 900,
                         "Well done: derated for the hot day." if c["vals"]["d_isa"] >= 20 and c["res"]["tgt"] <= 900
                         else "Set the day temperature to +20 K or more, and get TGT ≤ 900 C.")),
    dict(title="You have the basics",
         story="You have seen the main cause-and-effect chain: **fuel → TET → thrust**, the **temperature limit**, how **bypass** and **fan size** "
               "change economy and thrust, and how **altitude, speed and weather** shift everything.",
         task="Switch to **Medium** mode (sidebar) for the cycle diagrams and the flight test, or **Engineer** mode for the full analysis. "
              "Open the **Theory** tab if you want the equations behind it all.",
         why="Medium mode adds pressure-ratio and fuel controls, T–s and p–v diagrams, and a flight test where you operate the engines through a whole flight.",
         setup=None, goal=None),
]
