import streamlit as st

# Muted, analyst-style palette (blue / orange / green / red / teal / yellow)
PALETTE = ["#4C78A8", "#F58518", "#54A24B", "#E45756", "#72B7B2", "#EECA3B"]

# Used by dashboard.py for the heatmap and the area-fill under the line chart
HEAT_SCALE = [[0, "#161B22"], [0.5, "#4C78A8"], [1, "#F2A541"]]
LINE_FILL = "rgba(76,120,168,0.15)"

_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

:root{
  --bg: #0E1116;
  --surface: #161B22;
  --surface-2: #1C222B;
  --border: #2A313C;
  --accent: #F2A541;
  --blue: #4C78A8;
  --text: #E6EAF0;
  --muted: #8B95A5;
}

/* ---------- Calm graphite background (static, no animation) ---------- */
html, body, [class*="css"], .stApp { font-family: 'Inter', sans-serif; }
.stApp{
  background:
    radial-gradient(900px circle at 8% -10%, rgba(76,120,168,.14), transparent 60%),
    var(--bg);
  background-attachment: fixed;
}
header[data-testid="stHeader"]{ background: transparent; }

/* ---------- Hero title: solid text + small accent bar ---------- */
.hero-title{
  font-size: 2.6rem; font-weight: 700; letter-spacing: -.8px; margin: 0;
  color: var(--text);
}
.hero-title::after{
  content:""; display:block; width: 56px; height: 3px; margin-top: 10px;
  background: var(--accent); border-radius: 2px;
}
.hero-sub{ color: var(--muted); margin: 12px 0 26px; font-size: .95rem; }

/* ---------- Insight cards ---------- */
.insight-grid{
  display:grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 18px; margin-bottom: 26px;
}
.insight-card{
  position: relative; overflow: hidden;
  background: var(--surface); border: 1px solid var(--border);
  border-radius: 14px; padding: 20px 22px;
  box-shadow: 0 4px 18px rgba(0,0,0,.35);
  animation: fadeUp .6s cubic-bezier(.2,.8,.2,1) both;
  transition: transform .3s ease, border-color .3s ease, box-shadow .3s ease;
}
.insight-card:nth-child(2){ animation-delay: .10s; }
.insight-card:nth-child(3){ animation-delay: .20s; }
.insight-card::before{               /* short accent marker, top-left */
  content:""; position:absolute; top:0; left:22px; width:36px; height:3px;
  background: var(--accent); border-radius: 0 0 3px 3px;
}
.insight-card:hover{
  transform: translateY(-3px);
  border-color: rgba(242,165,65,.45);
  box-shadow: 0 10px 28px rgba(0,0,0,.45);
}
.insight-icon{ font-size: 1.4rem; margin-bottom: 6px; }
.insight-label{ color: var(--muted); font-size: .72rem; font-weight: 600;
  text-transform: uppercase; letter-spacing: 1.4px; }
.insight-value{ font-size: 1.9rem; font-weight: 700; margin: 4px 0;
  color: var(--text); font-variant-numeric: tabular-nums; }
.insight-text{ color: var(--muted); font-size: .9rem; line-height: 1.5; }

@keyframes fadeUp{
  from{ opacity:0; transform: translateY(16px); }
  to  { opacity:1; transform: translateY(0); }
}

/* ---------- Sidebar: soft inset inputs ---------- */
section[data-testid="stSidebar"]{
  background: var(--surface);
  border-right: 1px solid var(--border);
}
section[data-testid="stSidebar"] [data-baseweb="select"] > div,
section[data-testid="stSidebar"] [data-baseweb="input"] > div{
  background: var(--bg) !important; border: none !important; border-radius: 10px !important;
  box-shadow: inset 3px 3px 7px rgba(0,0,0,.55), inset -3px -3px 7px rgba(255,255,255,.03);
  transition: box-shadow .25s ease;
}
section[data-testid="stSidebar"] [data-baseweb="select"] > div:hover{
  box-shadow: inset 2px 2px 5px rgba(0,0,0,.6), inset -2px -2px 5px rgba(255,255,255,.04),
              0 0 0 1px rgba(242,165,65,.5);
}
span[data-baseweb="tag"]{
  background: #2B3A4F !important; color: var(--text) !important;
  border: 1px solid #3A4B63; border-radius: 6px !important;
}

/* ---------- Tabs: flat, underline style ---------- */
.stTabs [data-baseweb="tab-list"]{
  gap: 4px; border-bottom: 1px solid var(--border);
}
.stTabs [data-baseweb="tab"]{
  padding: 10px 18px; color: var(--muted); border-radius: 8px 8px 0 0;
  transition: color .2s ease, background .2s ease;
}
.stTabs [data-baseweb="tab"]:hover{ color: var(--text); background: rgba(255,255,255,.04); }
.stTabs [aria-selected="true"]{ color: var(--accent) !important; }
.stTabs [data-baseweb="tab-highlight"]{ background-color: var(--accent) !important; height: 2px; }
.stTabs [data-baseweb="tab-border"]{ display:none; }
.stTabs [data-baseweb="tab-panel"]{ animation: fadeUp .4s ease both; padding-top: 18px; }

/* ---------- Charts, metrics, tables as cards ---------- */
[data-testid="stPlotlyChart"], [data-testid="stMetric"], [data-testid="stDataFrame"]{
  background: var(--surface); border: 1px solid var(--border);
  border-radius: 14px; padding: 12px;
  box-shadow: 0 4px 18px rgba(0,0,0,.28);
  transition: transform .3s ease, border-color .3s ease;
}
[data-testid="stPlotlyChart"]:hover, [data-testid="stMetric"]:hover{
  transform: translateY(-2px); border-color: #3A4452;
}

/* ---------- Scrollbar ---------- */
::-webkit-scrollbar{ width: 8px; }
::-webkit-scrollbar-thumb{ background: #333B48; border-radius: 8px; }

/* ---------- Accessibility ---------- */
@media (prefers-reduced-motion: reduce){
  *{ animation: none !important; transition: none !important; }
}
</style>
"""


def inject_theme():
    """Call once, right after st.set_page_config()."""
    st.markdown(_CSS, unsafe_allow_html=True)


def hero(title: str, subtitle: str):
    st.markdown(
        f'<h1 class="hero-title">{title}</h1><p class="hero-sub">{subtitle}</p>',
        unsafe_allow_html=True,
    )


def insight_cards(items):
    """items = [(icon, label, big_value, description), ...]"""
    cards = "".join(
        f'<div class="insight-card"><div class="insight-icon">{icon}</div>'
        f'<div class="insight-label">{label}</div>'
        f'<div class="insight-value">{value}</div>'
        f'<div class="insight-text">{text}</div></div>'
        for icon, label, value, text in items
    )
    st.markdown(f'<div class="insight-grid">{cards}</div>', unsafe_allow_html=True)


def style_fig(fig):
    """Make any Plotly figure match the theme."""
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter", color="#C5CCD8"),
        colorway=PALETTE,
        margin=dict(l=10, r=10, t=55, b=10),
        hovermode="x unified",
        hoverlabel=dict(bgcolor="#161B22", bordercolor="#3A4452", font_size=13),
        legend=dict(orientation="h", y=-0.18, title_text=""),
        transition=dict(duration=400, easing="cubic-in-out"),
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="rgba(255,255,255,.06)", zeroline=False)
    return fig