"""Theory content for the Theory tab: every equation and assumption used in the project.
Each section has a plain-language text, the equations, and the place in the code."""
import re
import streamlit as st

SECTIONS = [
    dict(title="1. The cycle in one picture",
         plain="A turbofan runs a **Brayton cycle**: compress the air, add heat at (nearly) constant pressure, expand it through turbines "
               "and a nozzle, and throw it away. The fan adds a second, cold stream (bypass) that only gets a modest pressure rise. "
               "The model follows the core stream through numbered stations.",
         eq=r"""
**Stations:** 0 ambient, 02 inlet exit, 013 fan exit, 025 IPC exit, 03 HPC exit, 04 turbine entry (TET), 45 LPT inlet (TGT), 05 LPT exit, 9 core nozzle exit.

Ideal air-standard Brayton efficiency, with overall pressure ratio $r_p = p_{03}/p_{02}$:

$$\eta_{ideal} = 1-\left(\frac{1}{r_p}\right)^{\frac{\gamma-1}{\gamma}}$$

The real engine is below this because of component losses, pressure losses and the finite temperature limit.""",
         code="engine.solve, engine.ideal_points"),
    dict(title="2. Atmosphere (ISA) and the inlet",
         plain="Altitude sets the air's temperature, pressure and density. Flying forward compresses the air before it reaches the fan (ram effect).",
         eq=r"""
**Troposphere** ($h \le 11\ \mathrm{km}$): $\;T = 288.15 - 0.0065\,h,\quad p = 101325\left(\dfrac{T}{288.15}\right)^{5.25588}$

**Lower stratosphere:** $\;T = 216.65\ \mathrm{K},\quad p = 22632\,e^{-g\,(h-11000)/(R\,T)}$

**Day offset:** $T = T_{ISA} + \Delta T$ at the same pressure, and density $\rho = \dfrac{p}{R\,T}$ with $R = 287\ \mathrm{J/kg\,K}$.

**Inlet** (Mach $M_0 = V_0/a_0$, $a_0=\sqrt{\gamma R T_0}$, $\gamma=1.4$, pressure recovery $\eta_r = 0.98$):

$$T_{02} = T_0\left(1+\tfrac{\gamma-1}{2}M_0^2\right),\qquad p_{02} = \eta_r\,p_0\left(1+\tfrac{\gamma-1}{2}M_0^2\right)^{\frac{\gamma}{\gamma-1}}$$""",
         code="engine.isa, engine.solve"),
    dict(title="3. The first law of thermodynamics",
         plain="Energy is conserved. For a steady flow through each component, heat in minus work out equals the change in the gas's energy. "
               "For something changing with time (a spinning rotor, a warming combustor), the stored energy changes too. "
               "Losses are carried by the efficiencies, so the first law always closes.",
         eq=r"""
**Steady flow, per unit mass** ($w$ = work out of the gas, $h$ = enthalpy, $V$ = speed):

$$q - w = \Delta h + \Delta\!\left(\frac{V^2}{2}\right)$$

**Unsteady control volume** (the form used in the transient analysis):

$$\frac{dE_{cv}}{dt} = \dot Q - \dot W + \sum \dot m_i\left(h+\frac{V^2}{2}\right)_{in} - \sum \dot m_e\left(h+\frac{V^2}{2}\right)_{out}$$

In a convention where work is counted *in* and heat *out*, the $\dot Q$ and $\dot W$ terms swap signs. In steady state $dE_{cv}/dt = 0$.

**Entropy and lost work** (for a stream going from state 1 to 2):

$$\Delta s = c_p\ln\frac{T_2}{T_1}-R\ln\frac{p_2}{p_1},\qquad w_{lost} = T_0\,s_{gen}$$

The *First law by component* table applies these to every component and checks that $q-w-\Delta h-\Delta KE = 0$.""",
         code="engine.energy_table"),
    dict(title="4. Fan and compressors",
         plain="Compressors add work to the air, raising its pressure and temperature. A real compressor needs more work than an ideal one: the efficiency tells you how much more.",
         eq=r"""
**Polytropic efficiency** ($\eta_p$ = 0.92 fan, 0.91 compressors), pressure ratio $\pi$:

$$\frac{T_{out}}{T_{in}} = \pi^{\frac{\gamma-1}{\gamma\,\eta_p}},\qquad w_{in} = c_{p,a}\,(T_{out}-T_{in})$$

**Isentropic efficiency** (what the table reports):

$$w_s = c_{p,a}\,T_{in}\left(\pi^{\frac{\gamma-1}{\gamma}}-1\right),\qquad \eta_s = \frac{w_s}{w_{in}}$$

Each compressor stage has pressure ratio 1.28, so $r_{p,core} = 1.28^{N}$ for $N$ stages, split IPC : HPC = 8 : 6. The fan pressure ratio is a separate input. The fan acts on the *whole* flow: $\dot W_{fan} = (1+B)\,\dot m_c\,c_{p,a}(T_{013}-T_{02})$.""",
         code="engine.solve (fan/compressor block)"),
    dict(title="5. Combustor and turbine entry temperature (TET)",
         plain="Fuel burns in the compressed air. **TET is a result**, not a setting: it follows from how hot the air already is when it enters the combustor and how much fuel you add.",
         eq=r"""
Per kilogram of core air, with fuel–air ratio $f$, burner efficiency $\eta_b=0.99$, lower heating value $LHV$:

$$(1+f)\,c_{p,g}\,T_{04} = c_{p,a}\,T_{03} + f\,\eta_b\,LHV
\quad\Rightarrow\quad
T_{04}=\frac{c_{p,a}T_{03}+f\,\eta_b\,LHV}{(1+f)\,c_{p,g}}$$

$c_{p,a}=1005$ and $c_{p,g}=1150\ \mathrm{J/kg\,K}$. The combustor loses 4% of total pressure: $p_{04}=0.96\,p_{03}$.

Heating values (MJ/kg): Jet A 42.8, Jet A-1 43.15, JP-8 43.2, avgas 100LL 43.5, ethanol 26.8, hydrogen 120.""",
         code="engine.solve (combustor), engine.far_for_tet"),
    dict(title="6. Turbines, TGT and the power balance",
         plain="The turbines must supply *exactly* the power the compressors and fan consume. That fixes how much temperature the gas loses. "
               "**TGT** is measured at the inlet of the LP turbine, so it is the temperature left after the HP and IP turbines have driven the core compressors.",
         eq=r"""
**Core spools** (HPT + IPT drive IPC + HPC), mechanical efficiency $\eta_m = 0.99$:

$$(1+f)\,c_{p,g}\,\eta_m\,(T_{04}-T_{45}) = c_{p,a}\,(T_{03}-T_{013})
\;\Rightarrow\;
T_{TGT}=T_{45}=T_{04}-\frac{c_{p,a}\,(T_{03}-T_{013})}{(1+f)\,c_{p,g}\,\eta_m}$$

**LP spool** (LPT drives the fan):

$$(1+f)\,c_{p,g}\,\eta_m\,(T_{45}-T_{05}) = (1+B)\,c_{p,a}\,(T_{013}-T_{02})$$

**Expansion** (polytropic, $\gamma_g=1.33$, turbine efficiency depends on stage count $N_t$):

$$\eta_t = 0.93 - \frac{0.2}{N_t},\qquad p_{05}=p_{04}\left(\frac{T_{05}}{T_{04}}\right)^{\frac{\gamma_g}{(\gamma_g-1)\,\eta_t}}$$

**Certified limits (EASA TCDS E.111, Trent XWB):** TGT 900 °C take-off (5 min), 850 °C maximum continuous, 920 °C over-temperature (20 s).

Bypass ratio, fan diameter and turbine stage count do not appear in the $T_{TGT}$ formula, so they cannot fix a TGT problem. Fuel flow, compressor stages and fan pressure ratio can.""",
         code="engine.solve (turbine block), engine.tgt_suggestions"),
    dict(title="7. Nozzles, mass flow and thrust",
         plain="The nozzles turn pressure and temperature into speed. If the pressure ratio across a nozzle is big enough, the flow reaches the speed of sound (**chokes**), and the nozzle exit stays at higher pressure than the surroundings, which adds a pressure thrust.",
         eq=r"""
**Choking:** a nozzle with total conditions $(T_t, p_t)$ chokes when $\dfrac{p_t}{p_0} \ge \left(\dfrac{\gamma+1}{2}\right)^{\frac{\gamma}{\gamma-1}}$ (1.89 for air, 1.85 for hot gas).

**Choked:** $T_e = \dfrac{2\,T_t}{\gamma+1},\quad V_e = 0.99\sqrt{\gamma\,R_g\,T_e},\quad p_e = p_t\big/\left(\tfrac{\gamma+1}{2}\right)^{\frac{\gamma}{\gamma-1}}$

**Unchoked** ($\eta_n = 0.98$): $\;T_e = T_t\left[1-\eta_n\left(1-\left(\tfrac{p_0}{p_t}\right)^{\frac{\gamma-1}{\gamma}}\right)\right],\quad V_e=\sqrt{2\,c_p\,(T_t-T_e)},\quad p_e=p_0$

**Exit area:** $A_e = \dfrac{\dot m}{\rho_e\,V_e}$ with $\rho_e = p_e/(R_g T_e)$.

**Air flow:** $\dot m = \rho\,A\,V_{face}$ with $A=\tfrac{\pi}{4}D^2\,(1-0.3^2)$ (hub ratio 0.3), $V_{face} = 170\ \mathrm{m/s}$, and $\dot m_c=\dfrac{\dot m}{1+B}$, $\dot m_b=\dot m-\dot m_c$.

**Net thrust:**

$$F = \dot m_c\big[(1+f)V_{9} - V_0\big] + \dot m_b\,(V_{19}-V_0) + (p_9-p_0)A_9 + (p_{19}-p_0)A_{19}$$""",
         code="engine.nozzle, engine.solve"),
    dict(title="8. Efficiencies and fuel economy",
         plain="Thermal efficiency says how well the engine turns fuel into jet energy. Propulsive efficiency says how much of that jet energy actually pushes the aircraft (the rest is left in the wake). Multiply them for overall efficiency.",
         eq=r"""
Wasted kinetic energy in the jets: $\;\dot E_{waste}=\tfrac12\left[\dot m_h\,(V_9-V_0)^2+\dot m_b\,(V_{19}-V_0)^2\right]$

$$\eta_{th}=\frac{F\,V_0+\dot E_{waste}}{\dot m_f\,LHV},\qquad
\eta_p=\frac{F\,V_0}{F\,V_0+\dot E_{waste}},\qquad
\eta_o=\eta_{th}\,\eta_p=\frac{F\,V_0}{\dot m_f\,LHV}$$

$$TSFC=\frac{\dot m_f}{F}\quad[\mathrm{g/(kN\,s)}],\qquad \dot m_f = f\,\dot m_c$$

At $V_0=0$ the engine does no propulsive work, so $\eta_p=\eta_o=0$ even though thrust is large.""",
         code="engine.solve (performance block)"),
    dict(title="9. Shaft speeds (mean-line estimate)",
         plain="Compressor work per stage is set by how fast the blades move. Working backwards from the temperature rise gives the blade speed, and from that the shaft speed.",
         eq=r"""
Stage work $\Delta h_{stage}=\psi\,U^2$, so blade speed $U=\sqrt{\Delta h_{stage}/\psi}$ and shaft speed

$$N = \frac{60\,U}{\pi\,D}\quad[\mathrm{rpm}]$$

Fan: $\psi_{fan}=0.22$ (tip speed, $D$ = fan diameter). IPC and HPC: $\psi=0.35$, $\Delta h_{stage}=c_{p,a}\Delta T/N_{stages}$, mean diameters 0.74 m and 0.645 m (scaled by $D/3$).

Constants are calibrated so the Trent XWB-84 take-off case reproduces its certified speeds: N1 99.1%, N2 100%, N3 97.4% of 2700 / 8200 / 12600 rpm. Other engine sizes are estimates.""",
         code="engine.solve (shaft-speed block)"),
    dict(title="10. Transient behaviour: unsteady control volumes",
         plain="When you move the throttle, the engine does not jump to the new state: the spools have inertia and the combustor has thermal mass. "
               "The unsteady first law, applied to each, gives how fast things change.",
         eq=r"""
**Each spool** (LP, IP, HP) is a control volume whose stored energy is rotational:

$$\frac{d}{dt}\left(\tfrac12 J\omega^2\right) = J\,\omega\,\frac{d\omega}{dt}=\dot W_{turbine}-\dot W_{compressor}-\dot W_{friction}\ (+\dot W_{starter}\text{ on HP})$$

**Combustor** (lumped thermal capacity $C$, heat loss $hA$):

$$C\,\frac{dT_4}{dt}=\dot m_c\,c_{p,a}\,T_{03}+\dot m_{f,burnt}\,\eta_b\,LHV-(\dot m_c+\dot m_{f,burnt})\,c_{p,g}\,T_4-hA\,(T_4-T_0)$$

When $d\omega/dt>0$ the turbine is outrunning its compressor and the spool accelerates. Compressor temperature rise follows $\Delta h=\psi U^2$, so pressure ratio follows spool speed; flow follows inlet density and blade speed; nozzles are quasi-steady.

**FADEC (fuel control).** The lever schedules *corrected* fuel flow $\dot m_f/(\delta\sqrt\theta)$ with $\delta=p_{02}/101325$ and $\theta=T_{02}/288.15$, and limits the fuel–air ratio during acceleration and deceleration so TGT overshoots stay small and the flame does not blow out. Fuel opened before light-off pools in the combustor and burns all at once at ignition: a **hot start**.

Game constants (ballpark, not certified): spool inertias 400 / 25 / 10 kg m², combustor capacity 5 kJ/K.""",
         code="web/sim.js (flight-cycle test)"),
    dict(title="11. Aircraft model (flight-cycle test)",
         plain="The aircraft is treated as a point mass: engine thrust minus drag either lifts it, speeds it up, or both.",
         eq=r"""
Energy balance, weight $W$, mass $m$, height $h$, speed $V$:

$$(T-D)\,V = W\,\dot h + m\,V\,\dot V$$

Drag polar $C_D = 0.015 + 0.038\,C_L^2$, wing area 443 m², $C_L = \dfrac{W}{\tfrac12\rho V^2 S}$. In climb and descent the autopilot pitches for speed, so thrust sets the climb or descent rate. In cruise it holds altitude, so thrust minus drag sets acceleration. On approach it flies a 3° glideslope.""",
         code="web/sim.js"),
    dict(title="12. Assumptions and limits of the model",
         plain="This is a teaching model. It is good for trends and for seeing how the first law links the components, not for engine performance guarantees.",
         eq="""
- Constant specific heats (air 1005, hot gas 1150 J/kg·K) and fixed γ (1.4 and 1.33). No variation with temperature or fuel–air ratio.
- No cooling air, bleed air, power off-takes, or installation losses. Real engines bleed air to cool the turbine blades, which allows TET above the metal limit.
- Component efficiencies are fixed. Turbine efficiency varies only with stage count.
- Shaft speeds and mass flow are calibrated to a single point: the Trent XWB-84 at sea-level take-off (thrust 377.7 kN vs. 374.5 kN rated).
- Cruise thrust is under-predicted (about 55 kN versus roughly 70 kN or more for a real XWB). The simple model loses too much at altitude.
- Hydrogen and ethanol use the same gas properties as kerosene; only the heating value changes.
- TGT is estimated at the LP turbine inlet; real engines trim the measured value in the engine controller.
- EASA TCDS E.111 (Trent XWB) supplied the fan diameter, stage counts, TGT limits, reference speeds and thrust ratings.""",
         code=""),
]


_DISPLAY = re.compile(r"\$\$(.+?)\$\$", re.S)


def render_equations(text: str):
    """Show display equations ($$...$$) with st.latex, which renders them reliably (multi-line $$ blocks do not
    always parse in st.markdown), and everything else, including inline $...$ maths, with st.markdown."""
    pos = 0
    for m in _DISPLAY.finditer(text):
        chunk = text[pos:m.start()].strip()
        if chunk:
            st.markdown(chunk)
        st.latex(" ".join(m.group(1).split()))
        pos = m.end()
    tail = text[pos:].strip()
    if tail:
        st.markdown(tail)


def render_theory(mode: str):
    st.markdown("Every equation and assumption used in this project, in the order the engine is calculated. "
                + ("Each section starts in plain language. Open **Show the equations** to see the maths."
                   if mode == "Easy" else "Equations are listed with the function that implements them."))
    for s in SECTIONS:
        st.subheader(s["title"])
        st.markdown(s["plain"])
        if mode == "Easy":
            with st.expander("Show the equations"):
                render_equations(s["eq"])
        else:
            render_equations(s["eq"])
            if mode == "Engineer" and s["code"]:
                st.caption(f"Implemented in: `{s['code']}`")
