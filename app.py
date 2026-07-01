import csv
import html
import io
from datetime import datetime

import pandas as pd
import plotly.express as px
import streamlit as st

from framework_data import FRAMEWORKS, PHASES, SCORING_LABELS, overall_score, phase_score

st.set_page_config(page_title="PQC Readiness Navigator", page_icon="PQC", layout="wide")

DISCLAIMER = (
    "This tool is based on a research-derived PQC migration framework. "
    "It is a readiness-assessment prototype and does not replace professional "
    "cybersecurity, legal, regulatory, or cryptographic advice."
)
ICONS = {"Prepare": "01", "Assess": "02", "Implement": "03", "Govern": "04"}
DEFAULT_RATING = "Not started"


def readiness_band(score):
    if score < 25:
        return "Very low readiness"
    if score < 50:
        return "Low readiness"
    if score < 75:
        return "Developing readiness"
    if score < 90:
        return "Strong readiness"
    return "Advanced readiness"


def rating_id(phase, index):
    return f"{phase}::{index}"


def widget_key(profile, phase, index):
    return f"_rating::{profile}::{phase}::{index}"


def initialise_state():
    st.session_state.setdefault("organisation_type", "SME")
    st.session_state.setdefault("navigation", "Overview")
    st.session_state.setdefault("assessment_phase", 0)
    st.session_state.setdefault("reset_confirmation", False)
    st.session_state.setdefault("ratings", {name: {} for name in FRAMEWORKS})
    st.session_state.setdefault("assessment_updated_at", {})
    for name in FRAMEWORKS:
        st.session_state.ratings.setdefault(name, {})


def save_rating(profile, phase, index):
    key = widget_key(profile, phase, index)
    st.session_state.ratings[profile][rating_id(phase, index)] = st.session_state[key]
    st.session_state.assessment_updated_at[profile] = datetime.now().astimezone().isoformat(timespec="seconds")


def reset_assessment(profile):
    st.session_state.ratings[profile] = {}
    st.session_state.assessment_updated_at.pop(profile, None)
    for key in list(st.session_state):
        if key.startswith(f"_rating::{profile}::"):
            del st.session_state[key]
    for key in (
        "phase_scores", "overall_score", "weakest_phase", "strongest_phase",
        "recommended_next_actions", "phase_readiness_levels", "overall_readiness_level",
        "below_threshold_phases", "other_below_threshold_actions", "threshold_interpretation",
    ):
        st.session_state.pop(key, None)
    st.session_state.navigation = "Overview"
    st.session_state.assessment_phase = 0
    st.session_state.reset_confirmation = True


def navigate_to(page, phase_index=None):
    st.session_state.navigation = page
    if phase_index is not None:
        st.session_state.assessment_phase = phase_index


def calculate_snapshot(profile):
    phase_scores = {}
    ranked_actions = {}
    all_values = []
    for phase in PHASES:
        actions = FRAMEWORKS[profile]["phases"][phase]
        values = []
        for index, action in enumerate(actions):
            label = st.session_state.ratings[profile].get(rating_id(phase, index), DEFAULT_RATING)
            values.append(SCORING_LABELS[label])
        all_values.extend(values)
        phase_scores[phase] = phase_score(values)
        ranked_actions[phase] = sorted(
            enumerate(actions),
            key=lambda pair: (values[pair[0]], pair[0]),
        )
    weakest = min(PHASES, key=lambda phase: (phase_scores[phase], PHASES.index(phase)))
    strongest = max(PHASES, key=lambda phase: (phase_scores[phase], -PHASES.index(phase)))
    recommended = [item for _, item in ranked_actions[weakest][:3]]
    below_threshold = [phase for phase in PHASES if phase_scores[phase] < 50]
    other_below_threshold = {
        phase: [item for _, item in ranked_actions[phase][:2]]
        for phase in below_threshold
        if phase != weakest
    }
    if len(below_threshold) == len(PHASES):
        interpretation = (
            f"Overall readiness is low across all phases. {weakest} is the weakest phase, "
            "but the organisation has a broad readiness gap across Prepare, Assess, Implement, and Govern."
        )
    elif len(below_threshold) >= 2:
        interpretation = (
            "Multiple phases are below the 50% readiness threshold. Treat this as a cross-phase "
            "readiness issue, not a single-phase weakness."
        )
    elif len(below_threshold) == 1:
        interpretation = f"The main readiness gap is concentrated in {below_threshold[0]}."
    else:
        interpretation = f"All phases meet the 50% readiness threshold. {weakest} remains the lowest-scoring phase."
    snapshot = {
        "organisation_type": profile,
        "phase_scores": phase_scores,
        "overall_score": overall_score(all_values),
        "phase_readiness_levels": {phase: readiness_band(score) for phase, score in phase_scores.items()},
        "overall_readiness_level": readiness_band(overall_score(all_values)),
        "weakest_phase": weakest,
        "strongest_phase": strongest,
        "recommended_next_actions": recommended,
        "below_threshold_phases": below_threshold,
        "other_below_threshold_actions": other_below_threshold,
        "threshold_interpretation": interpretation,
    }
    for key, value in snapshot.items():
        if key != "organisation_type":
            st.session_state[key] = value
    return snapshot


def build_csv_report(snapshot):
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    assessed_at = st.session_state.assessment_updated_at.get(
        snapshot["organisation_type"], datetime.now().astimezone().isoformat(timespec="seconds")
    )
    writer.writerow(["PQC Readiness Navigator Assessment Report"])
    writer.writerow(["Organisation type", snapshot["organisation_type"]])
    writer.writerow(["Assessment date/time", assessed_at])
    writer.writerow(["Overall readiness score", f'{snapshot["overall_score"]:.1f}%'])
    writer.writerow(["Overall readiness level", snapshot["overall_readiness_level"]])
    for phase in PHASES:
        writer.writerow([f"{phase} phase score", f'{snapshot["phase_scores"][phase]:.1f}%'])
        writer.writerow([f"{phase} readiness level", snapshot["phase_readiness_levels"][phase]])
    writer.writerow(["Weakest phase", snapshot["weakest_phase"]])
    writer.writerow(["Strongest phase", snapshot["strongest_phase"]])
    writer.writerow(["Threshold interpretation", snapshot["threshold_interpretation"]])
    for index, item in enumerate(snapshot["recommended_next_actions"], 1):
        writer.writerow([f"Recommended next action {index}", item["action"]])
    for phase, items in snapshot["other_below_threshold_actions"].items():
        for index, item in enumerate(items, 1):
            writer.writerow([f"{phase} below-threshold action {index}", item["action"]])
    writer.writerow(["Advisory disclaimer", DISCLAIMER])
    return output.getvalue().encode("utf-8-sig")


initialise_state()

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;600;700&family=Space+Grotesk:wght@600;700&display=swap');
:root{--ink:#17211b;--paper:#f5f3ec;--green:#164c3a;--lime:#c8f04c;--line:#d9ddd5}
.stApp{background:var(--paper);color:var(--ink)} html,body,[class*="css"]{font-family:'DM Sans'} h1,h2,h3{font-family:'Space Grotesk'!important;letter-spacing:-.035em}
[data-testid="stSidebar"]{background:#103c30}[data-testid="stSidebar"] *{color:#f7f5ef}[data-testid="stSidebar"] [data-baseweb="select"]>div{background:#fff}[data-testid="stSidebar"] [data-baseweb="select"] *{color:#17211b}
[data-testid="stSidebar"] .stButton button{background:#f7f5ef;color:#103c30!important;border:1px solid #f7f5ef;font-weight:700}[data-testid="stSidebar"] .stButton button *{color:#103c30!important}
.brand{font:700 1.12rem 'Space Grotesk';margin:.4rem 0 2rem}.mark{display:inline-grid;place-items:center;width:38px;height:34px;margin-right:9px;background:var(--lime);color:#103c30;border-radius:9px;font-size:.7rem}
.eyebrow{color:#2b6a54;font-size:.76rem;font-weight:700;letter-spacing:.12em;text-transform:uppercase}.hero{padding:2rem 0 1.3rem;max-width:930px}.hero h1{font-size:clamp(2.6rem,6vw,5.2rem);line-height:.95;margin:.5rem 0 1rem}.hero p{color:#657069;font-size:1.12rem;line-height:1.65;max-width:780px}
.note{border-left:4px solid var(--lime);background:#e7eee8;padding:1rem 1.2rem;border-radius:0 12px 12px 0}.card{border:1px solid var(--line);border-radius:16px;padding:1.15rem;background:#fffdf8;min-height:140px}.card small{color:#2b6a54;font-weight:700}.card p{color:#657069}
.score{background:#123f32;color:white;border-radius:18px;padding:1.25rem;min-height:120px}.score.light{background:#fffdf8;color:var(--ink);border:1px solid var(--line)}.label{opacity:.7;font-size:.75rem;font-weight:700;text-transform:uppercase}.value{font:700 2rem 'Space Grotesk';margin-top:.4rem}.action{background:#fffdf8;border:1px solid var(--line);border-radius:14px;padding:1rem;margin:.5rem 0}.action b{color:var(--green)}
div[data-testid="stExpander"],div[data-testid="stMetric"]{background:#fffdf8;border:1px solid var(--line);border-radius:14px} div[data-testid="stMetric"]{padding:1rem} footer{visibility:hidden}
</style>""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown('<div class="brand"><span class="mark">PQC</span>PQC Readiness Navigator</div>', unsafe_allow_html=True)
    page = st.radio("Navigation", ["Overview", "Assessment", "Results"], label_visibility="collapsed", key="navigation")
    st.divider()
    profile = st.selectbox("Organisation type", list(FRAMEWORKS), key="organisation_type")
    snapshot = calculate_snapshot(profile)
    st.caption(FRAMEWORKS[profile]["name"])
    total = sum(len(FRAMEWORKS[profile]["phases"][phase]) for phase in PHASES)
    answered = len(st.session_state.ratings[profile])
    st.divider()
    st.caption(f"PROGRESS - {answered}/{total}")
    st.progress(answered / total)
    st.caption(f'Readiness - {snapshot["overall_score"]:.1f}%')
    if answered:
        st.button("Reset assessment", on_click=reset_assessment, args=(profile,), use_container_width=True)

if page == "Overview":
    st.markdown('<section class="hero"><div class="eyebrow">Navigate the migration</div><h1>Make PQC readiness measurable.</h1><p>Explore a research-derived migration framework, assess the organisation action by action, and turn the lowest readiness scores into a focused next-action list.</p></section>', unsafe_allow_html=True)
    if st.session_state.reset_confirmation:
        st.success("Assessment reset successfully. You can start again.")
        st.session_state.reset_confirmation = False
    st.markdown(f'<div class="note"><b>About this prototype</b><br>{html.escape(DISCLAIMER)}</div>', unsafe_allow_html=True)
    st.write("")
    st.subheader("How to use this app")
    st.markdown(
        "1. **Select your organisation type:** SME or Enterprise.\n"
        "2. Click **Start Assessment**.\n"
        "3. Complete the four phases in order: **Prepare, Assess, Implement, Govern**.\n"
        "4. After completing Govern, click **View Results**.\n"
        "5. Download your readiness report from the Results page."
    )
    st.button(
        "Start Assessment",
        type="primary",
        on_click=navigate_to,
        args=("Assessment", 0),
        use_container_width=True,
    )
    st.write("")
    st.subheader(FRAMEWORKS[profile]["name"])
    columns = st.columns(4)
    for index, phase in enumerate(PHASES):
        count = len(FRAMEWORKS[profile]["phases"][phase])
        columns[index].markdown(
            f'<div class="card"><small>{ICONS[phase]}</small><h3>{phase}</h3><p>{count} research-derived actions</p></div>',
            unsafe_allow_html=True,
        )
    st.info("Choose **Assessment** in the sidebar to begin. Ratings persist during this session.")
    st.write("")
    st.subheader("How the assessment works")
    st.write("SME and Enterprise content is stored separately. Every question is generated directly from its source action, and every recommendation is an unchanged source action selected by rating.")
    method_left, method_right = st.columns([1, 1.25])
    with method_left:
        st.markdown("#### Scoring labels")
        rows = [{"Readiness label": label, "Points": points} for label, points in SCORING_LABELS.items()]
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    with method_right:
        st.markdown("#### Calculation")
        st.code(
            "Phase score = sum of phase ratings / (number of phase actions x 4) x 100\n"
            "Overall score = sum of all ratings / (total framework actions x 4) x 100",
            language=None,
        )
        st.caption(f"Selected framework: {FRAMEWORKS[profile]['name']} - {total} actions")

elif page == "Assessment":
    st.markdown(f'<div class="eyebrow">{html.escape(FRAMEWORKS[profile]["name"])}</div>', unsafe_allow_html=True)
    phase_index = max(0, min(st.session_state.assessment_phase, len(PHASES) - 1))
    phase = PHASES[phase_index]
    actions = FRAMEWORKS[profile]["phases"][phase]
    st.title(f"Step {phase_index + 1} of 4: {phase}")
    st.progress((phase_index + 1) / len(PHASES))
    st.write("Rate the evidenced state of every research-derived action. Expand a row to see its migration theme and full question.")
    st.subheader(f"{phase} - {len(actions)} actions")
    for index, item in enumerate(actions):
        title = item["action"] if len(item["action"]) < 110 else item["action"][:107] + "..."
        with st.expander(f"{index + 1:02d} - {title}", expanded=index == 0):
            st.caption(f"MIGRATION THEME - {item['theme']}")
            st.write(item["question"])
            temporary_key = widget_key(profile, phase, index)
            if temporary_key not in st.session_state:
                st.session_state[temporary_key] = st.session_state.ratings[profile].get(
                    rating_id(phase, index), DEFAULT_RATING
                )
            st.select_slider(
                "Readiness",
                options=list(SCORING_LABELS),
                key=temporary_key,
                on_change=save_rating,
                args=(profile, phase, index),
                help="Ratings map from 0 to 4.",
            )
    st.metric(f"{phase} readiness", f'{st.session_state.phase_scores[phase]:.1f}%')
    if phase_index < len(PHASES) - 1:
        next_phase = PHASES[phase_index + 1]
        st.button(
            f"Save and continue to {next_phase}",
            type="primary",
            on_click=navigate_to,
            args=("Assessment", phase_index + 1),
            use_container_width=True,
        )
    else:
        st.button(
            "View Results",
            type="primary",
            on_click=navigate_to,
            args=("Results",),
            use_container_width=True,
        )

elif page == "Results":
    phase_scores = st.session_state.phase_scores
    overall = st.session_state.overall_score
    weakest = st.session_state.weakest_phase
    strongest = st.session_state.strongest_phase
    recommended = st.session_state.recommended_next_actions
    phase_levels = st.session_state.phase_readiness_levels
    overall_level = st.session_state.overall_readiness_level
    below_threshold = st.session_state.below_threshold_phases
    other_below_threshold = st.session_state.other_below_threshold_actions
    st.markdown('<div class="eyebrow">Decision view</div>', unsafe_allow_html=True)
    st.title("PQC readiness snapshot")
    st.caption(f"{FRAMEWORKS[profile]['name']} - directional 0-100 readiness scale")
    columns = st.columns([1.15, 1, 1])
    cards = [("Overall readiness", f"{overall:.1f}%"), ("Weakest phase", weakest), ("Strongest phase", strongest)]
    for index, (label, value) in enumerate(cards):
        style = "score" if index == 0 else "score light"
        subtitle = overall_level if index == 0 else f"{phase_scores[value]:.1f}% - {phase_levels[value]}"
        columns[index].markdown(
            f'<div class="{style}"><div class="label">{label}</div><div class="value">{value}</div><small>{subtitle}</small></div>',
            unsafe_allow_html=True,
        )
    st.write("")
    if len(below_threshold) == len(PHASES):
        st.error(st.session_state.threshold_interpretation)
    elif below_threshold:
        st.warning(st.session_state.threshold_interpretation)
    else:
        st.success(st.session_state.threshold_interpretation)
    left, right = st.columns([1.45, 1])
    with left:
        st.subheader("Readiness by phase")
        chart_data = pd.DataFrame({"Phase": PHASES, "Readiness": [phase_scores[p] for p in PHASES]})
        figure = px.bar(
            chart_data,
            x="Readiness",
            y="Phase",
            orientation="h",
            text="Readiness",
            color="Phase",
            color_discrete_map={"Prepare": "#164c3a", "Assess": "#2b6a54", "Implement": "#78a78f", "Govern": "#c8f04c"},
        )
        figure.update_traces(texttemplate="%{text:.1f}%", textposition="outside", cliponaxis=False)
        figure.update_layout(
            height=350,
            showlegend=False,
            margin=dict(l=5, r=50, t=10, b=20),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            xaxis=dict(range=[0, 105], title=None, ticksuffix="%"),
            yaxis=dict(title=None, categoryorder="array", categoryarray=list(PHASES)[::-1]),
        )
        st.plotly_chart(figure, use_container_width=True, config={"displayModeBar": False})
        phase_rows = ["| Phase | Score | Readiness level |", "|---|---:|---|"]
        phase_rows.extend(
            f"| {phase} | {phase_scores[phase]:.1f}% | {phase_levels[phase]} |" for phase in PHASES
        )
        st.markdown("\n".join(phase_rows))
    with right:
        st.subheader(f"Recommended next - {weakest}")
        st.caption("The three lowest-rated source actions in the weakest phase.")
        for index, item in enumerate(recommended, 1):
            st.markdown(
                f'<div class="action"><b>{index}. {html.escape(item["theme"])}</b><br><small>{html.escape(item["action"])}</small></div>',
                unsafe_allow_html=True,
            )
        st.subheader("Other phases below threshold")
        if other_below_threshold:
            for phase, items in other_below_threshold.items():
                st.markdown(f"#### {phase} - {phase_scores[phase]:.1f}% · {phase_levels[phase]}")
                for index, item in enumerate(items, 1):
                    st.markdown(
                        f'<div class="action"><b>{index}. {html.escape(item["theme"])}</b><br><small>{html.escape(item["action"])}</small></div>',
                        unsafe_allow_html=True,
                    )
        else:
            st.caption("No other phases are below the 50% readiness threshold.")
    report = build_csv_report(snapshot)
    st.download_button(
        "Download assessment report (CSV)",
        data=report,
        file_name=f"pqc-readiness-{profile.lower()}-{datetime.now().strftime('%Y%m%d')}.csv",
        mime="text/csv",
        use_container_width=True,
    )
    st.markdown(f'<div class="note">{html.escape(DISCLAIMER)}</div>', unsafe_allow_html=True)
