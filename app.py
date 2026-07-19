import streamlit as st
import pandas as pd
import requests
import json
import re

st.set_page_config(page_title="Blinkit Category Discovery Engine", layout="wide", page_icon="◆")

# =========================================================
# TOKENS — light neutral enterprise theme, amber accent
# =========================================================
BG = "#F7F8F6"; CARD = "#FFFFFF"; INK = "#18201B"; MUTED = "#657067"; LINE = "#DDE4DC"
ACCENT = "#B8860B"; ACCENT_BG = "#FDF3DC"; ACCENT_BORDER = "rgba(184,134,11,.28)"

REASON_COLORS = {"trust": "#DC2626", "price": "#2563EB", "convenience": "#059669",
                  "no_discovery": "#7C3AED", "habit": "#D97706", "other": "#8B8680"}
SEGMENT_COLORS = {"one_time_complainer": "#8B8680", "quality_focused": "#DC2626",
                   "price_sensitive": "#2563EB", "unclear": "#B4B2A9", "heavy_user": "#059669",
                   "light_new_user": "#7C3AED", "senior_citizen": "#D97706"}

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
.stApp {{ background: {BG}; }}
html, body, [class*="css"] {{ font-family: 'Inter', sans-serif; color: {INK}; }}
#MainMenu, footer, header {{visibility:hidden;}}

.hero {{ background:{CARD}; border:1px solid {LINE}; border-radius:8px; padding:22px 24px 18px; margin-bottom:14px; }}
.eyebrow {{ color:{ACCENT}; font-size:12px; font-weight:800; letter-spacing:.04em; text-transform:uppercase; margin-bottom:8px; }}
.hero h1 {{ font-size:34px; margin:0; }}
.hero p {{ color:{MUTED}; font-size:15px; line-height:1.55; margin:12px 0 14px; max-width:900px; }}
.chip {{ display:inline-block; border:1px solid rgba(184,134,11,.24); border-radius:999px; background:rgba(184,134,11,.08);
         color:{ACCENT}; font-size:12.5px; font-weight:700; padding:6px 12px; margin-right:8px; }}

.banner {{ border:1px solid {ACCENT_BORDER}; border-left:5px solid {ACCENT}; border-radius:8px;
           background:linear-gradient(135deg, {ACCENT_BG}, #fff 60%); padding:16px 20px; margin-bottom:16px;
           display:flex; justify-content:space-between; align-items:center; gap:16px; }}
.banner .kicker {{ color:{ACCENT}; font-size:11px; font-weight:800; text-transform:uppercase; letter-spacing:.04em; }}
.banner .title {{ font-size:15.5px; font-weight:700; margin:4px 0; }}
.banner .note {{ color:{MUTED}; font-size:13px; }}
.banner .stat {{ text-align:right; min-width:150px; border:1px solid {ACCENT_BORDER}; background:rgba(255,255,255,.85);
                  border-radius:8px; padding:10px 14px; }}
.banner .stat strong {{ display:block; font-size:24px; color:{ACCENT}; }}
.banner .stat span {{ font-size:11px; color:{MUTED}; }}

.card {{ background:{CARD}; border:1px solid {LINE}; border-radius:8px; padding:16px 18px; margin-bottom:14px; height:100%; }}
.qtag {{ display:inline-block; font-size:10.5px; font-weight:800; color:{ACCENT}; background:{ACCENT_BG};
         border-radius:5px; padding:2px 7px; margin-left:6px; vertical-align:middle; }}
.card-title {{ font-size:15px; font-weight:700; margin:0 0 4px; }}
.card-desc {{ font-size:12.5px; color:{MUTED}; line-height:1.4; margin-bottom:10px; }}

.row {{ display:flex; align-items:center; gap:10px; padding:6px 0; }}
.dot {{ width:9px; height:9px; border-radius:50%; flex-shrink:0; }}
.rlabel {{ font-size:13px; width:170px; flex-shrink:0; line-height:1.3; }}
.rbar-track {{ flex:1; height:8px; background:{BG}; border-radius:4px; overflow:hidden; }}
.rbar-fill {{ height:8px; border-radius:4px; }}
.rval {{ font-size:12.5px; color:{MUTED}; width:110px; text-align:right; flex-shrink:0; }}
.rval b {{ color:{INK}; }}

.synthesis {{ background:{BG}; border-radius:6px; padding:10px 12px; font-size:12.5px; color:{MUTED};
              margin-top:10px; line-height:1.5; }}

.pill-row {{ display:flex; flex-wrap:wrap; gap:8px; margin-bottom:16px; }}
.pill {{ border:1px solid {LINE}; border-radius:999px; background:{CARD}; padding:6px 13px; font-size:12.5px; font-weight:600; }}

.matrix-cell {{ text-align:center; border-radius:6px; padding:10px 6px; font-size:11.5px; }}
.matrix-cell b {{ display:block; font-size:18px; }}
</style>
""", unsafe_allow_html=True)

@st.cache_data
def load_data():
    return pd.read_csv("tagged_reviews.csv")

df = load_data()
TOTAL_REVIEWS = 1176
N_SIGNAL = len(df)

def bucket_info_needed(text):
    if pd.isna(text) or text in ("none", "not stated"):
        return None
    t = text.lower()
    if any(k in t for k in ["authentic", "seller verif", "condition guarantee", "seal", "ingredient", "quality rec", "quality assurance"]):
        return "Authenticity & quality guarantee"
    if any(k in t for k in ["expiry", "tamper", "cold-chain", "packaging", "delivery time guarantee", "weatherproof"]):
        return "Packaging & delivery integrity"
    if any(k in t for k in ["price", "fee", "mrp", "tax", "surge", "billing"]):
        return "Pricing transparency"
    if any(k in t for k in ["return", "replace", "refund", "cancellation", "compensation", "promo", "substitution", "order edit"]):
        return "Return & refund reliability"
    if any(k in t for k in ["stock", "catalog", "assortment", "sku", "variant", "coupon", "incentive"]):
        return "Stock & catalog accuracy"
    if any(k in t for k in ["payment", "wallet", "cod", "upi", "permission", "accountability"]):
        return "Payment & platform trust"
    if any(k in t for k in ["interface", "feature awareness", "search", "cart", "elderly", "serviceability", "coverage", "order-mod"]):
        return "Discovery & usability"
    return "Other"

df["info_bucket"] = df["info_needed"].apply(bucket_info_needed)

def bar_list(counts: dict, colors: dict, unit="mentions"):
    total = sum(counts.values())
    max_c = max(counts.values())
    html = ""
    for label, c in sorted(counts.items(), key=lambda x: -x[1]):
        color = colors.get(label, "#8B8680")
        pct = c / total * 100
        width = c / max_c * 100
        html += f"""<div class="row"><span class="dot" style="background:{color}"></span>
        <span class="rlabel">{label.replace('_',' ')}</span>
        <span class="rbar-track"><span class="rbar-fill" style="width:{width}%;background:{color}"></span></span>
        <span class="rval"><b>{c}</b> {unit} ({pct:.0f}%)</span></div>"""
    return html

def qcard(qnum, title, desc, chart_html, synthesis_text, expl_key, expl_text):
    st.markdown(f"""<div class="card"><div class="card-title">{title}<span class="qtag">Q{qnum}</span></div>
    <div class="card-desc">{desc}</div>{chart_html}
    <div class="synthesis">{synthesis_text}</div></div>""", unsafe_allow_html=True)
    with st.expander("What this chart means", expanded=False):
        st.write(expl_text)

# =========================================================
# HERO
# =========================================================
st.markdown(f"""<div class="hero">
<div class="eyebrow">AI-powered discovery engine</div>
<h1>Blinkit Category Discovery</h1>
<p>Collect real user feedback, keep only meaningful behavioral signal, and turn it into a dashboard that
explains why users repeat-buy the same categories, where trust breaks down, and which segments are ready
to explore something new.</p>
<div><span class="chip">Trust risk dominates</span><span class="chip">Price-driven switching</span>
<span class="chip">Segment evidence</span><span class="chip">Quote-grounded</span></div>
</div>""", unsafe_allow_html=True)

st.markdown(f"""<div class="banner">
<div><div class="kicker">Validated analysis loaded by default</div>
<div class="title">Start with the ready dashboard — {TOTAL_REVIEWS:,} reviews already collected, filtered, and analyzed.</div>
<div class="note">Every chart below recalculates from validated, quote-grounded evidence.</div></div>
<div class="stat"><strong>{N_SIGNAL}</strong><span>high-confidence signals from {TOTAL_REVIEWS:,} reviews</span></div>
</div>""", unsafe_allow_html=True)

view = st.radio("View", ["Dashboard", "Live analyzer"], horizontal=True, label_visibility="collapsed")

# =========================================================
# DASHBOARD
# =========================================================
if view == "Dashboard":
    st.markdown(f"""<div class="pill-row">
    <span class="pill">Google Play · 662</span><span class="pill">Reddit · 360</span>
    <span class="pill">YouTube · 144</span><span class="pill">App Store · 10</span></div>""", unsafe_allow_html=True)

    reason_filter = st.multiselect("Filter by reason type", sorted(df["reason_type"].unique()))
    fdf = df[df["reason_type"].isin(reason_filter)] if reason_filter else df

    c1, c2 = st.columns(2)
    with c1:
        counts = fdf["reason_type"].value_counts().to_dict()
        chart = bar_list(counts, REASON_COLORS)
        qcard(1, "Why don't users explore new categories?", "Primary reason type behind category avoidance, from every tagged review.",
              chart, f"<b>Trust/quality</b> and <b>price</b> lead this view — habit accounts for only {counts.get('habit',0)} mentions.",
              "q1", "Each review is tagged with the single dominant reason it gives for avoiding new categories. Bars count mentions, not unique users — a review can only contribute one primary reason type.")

    with c2:
        seg_counts = fdf["user_segment"].value_counts().to_dict()
        chart = bar_list(seg_counts, SEGMENT_COLORS, unit="records")
        qcard(7, "Which segments are more likely to experiment?", "Behavior-based segment inferred from language and context in each review.",
              chart, "<b>heavy_user</b> and <b>quality_focused</b> segments show the clearest readiness signal once trust is addressed.",
              "q7", "Segments are inferred from review language (frequency mentions, price comparison behavior, tenure cues) — not from account data. Treat as directional, not verified user-level classification.")

    c3, c4 = st.columns(2)
    with c3:
        cat_counts = fdf[fdf["category_mentioned"] != "none"]["category_mentioned"].value_counts().head(8).to_dict()
        cat_colors = {k: "#DC2626" for k in cat_counts}
        chart = bar_list(cat_counts, cat_colors, unit="mentions")
        qcard(2, "Which categories carry the most risk?", "Categories most frequently named in trust, price, or quality complaints.",
              chart, "Electronics and perishables (dairy, eggs, produce) concentrate the highest risk mentions — the natural pilot categories for a trust fix.",
              "q2", "Category is extracted only when explicitly named in the review. 'None' rows (no specific category mentioned) are excluded from this ranking.")

    with c4:
        info_counts = fdf[fdf["info_bucket"].notna()]["info_bucket"].value_counts().to_dict()
        info_colors = {k: "#2563EB" for k in info_counts}
        chart = bar_list(info_counts, info_colors, unit="reviews")
        qcard(5, "What information do users need before trying a new category?", "Concrete reassurance requested, grouped into themes.",
              chart, f"<b>{len(fdf[fdf['info_bucket'].notna()])} of {len(fdf)}</b> tagged reviews named something specific and actionable — not vague dissatisfaction.",
              "q5", "Only reviews with an explicit, stated need are included (info_needed != 'none'/'not stated'). Freeform text is grouped into themes by keyword match for readability.")

    c5, c6 = st.columns(2)
    with c5:
        rep_counts = fdf["repeat_buying_signal"].value_counts().to_dict()
        rep_colors = {"yes": "#059669", "no": "#8B8680"}
        chart = bar_list(rep_counts, rep_colors, unit="reviews")
        qcard(4, "What role do habits play in shopping behavior?", "Share of reviews showing an explicit repeat-buying pattern.",
              chart, "Most tagged reviews are one-off incidents, not habit disclosures — repeat-buying is a minority signal, undermining the 'users buy from habit' assumption.",
              "q4", "'Yes' requires explicit language suggesting an ongoing pattern (e.g. 'regular customer', 'every time'), not just a single transaction mention.")

    with c6:
        dup_counts = fdf["duplicate_flag"].value_counts().to_dict()
        dup_colors = {"no": "#059669", "yes": "#D97706"}
        chart = bar_list(dup_counts, dup_colors, unit="rows")
        qcard(3, "How reliable is this evidence?", "Share of tagged rows flagged as likely duplicate or viral content.",
              chart, "1 in 5 tagged rows matched near-identical wording seen elsewhere — flagged, not silently counted, so theme frequencies aren't inflated by copy-paste content.",
              "q3", "Duplicate detection is a heuristic on quote similarity, not a guarantee. Flagged rows remain in the dataset (visible below) rather than being deleted.")

    st.markdown("---")
    st.markdown("#### Segment × reason-type matrix")
    st.caption("Which barrier dominates for each segment — read this to target the right fix at the right audience.")
    segs = ["heavy_user", "quality_focused", "price_sensitive", "one_time_complainer"]
    reasons = ["trust", "price", "convenience", "habit"]
    header_cols = st.columns([1.3] + [1]*len(reasons))
    header_cols[0].markdown("**Segment**")
    for i, r in enumerate(reasons, 1):
        header_cols[i].markdown(f"**{r}**")
    for seg in segs:
        row_cols = st.columns([1.3] + [1]*len(reasons))
        row_cols[0].markdown(f"**{seg.replace('_',' ')}**")
        for i, r in enumerate(reasons, 1):
            n = len(df[(df["user_segment"] == seg) & (df["reason_type"] == r)])
            color = REASON_COLORS.get(r, "#8B8680")
            bg = f"{color}18"
            row_cols[i].markdown(f'<div class="matrix-cell" style="background:{bg}"><b style="color:{color}">{n}</b>records</div>', unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("#### Evidence — full validated dataset")
    st.caption("Every row traces back to a real review. Filter above recalculates this table too.")
    st.dataframe(fdf, use_container_width=True, height=320)

    with st.expander("Methodology, validation & known limitations"):
        st.write("""
        **Pipeline:** Collect (4 sources, 1,176 reviews) → Filter (remove off-topic/bare statements before AI touches data)
        → Extract (single controlled Gemini prompt: signal gate + structured tagging) → Validate (quote-grounding, duplicate
        flagging, manual spot-check) → Aggregate (themes, segments, PM recommendations).

        **Validation:** 189 of 1,176 reviews (16.1%) had real behavioral signal. Every tag requires an exact supporting
        quote — rows without one are excluded. 38 of 189 rows (20%) were flagged as likely duplicate/viral content.

        **Known limitations:** Reddit rows are mostly post titles, not full post bodies (avg. 70 characters). App Store
        sample (n=10) is too small for independent conclusions. Google Play reviews skew toward one-word ratings.
        YouTube comments included substantial off-topic industry-economics debate, filtered out. AI confidence scores
        are self-reported by the model, not independently verified.
        """)

# =========================================================
# LIVE ANALYZER
# =========================================================
else:
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("#### Test the workflow live")
    st.caption("Runs the exact structured-extraction prompt used to analyze all 1,176 reviews.")

    secret_key = st.secrets.get("GEMINI_API_KEY", "") if hasattr(st, "secrets") else ""
    if secret_key:
        api_key = secret_key
        st.caption("✓ Using configured API key — no key needed from you to test this workflow.")
    else:
        api_key = st.text_input("Gemini API key", type="password", help="Get one free at aistudio.google.com/apikey")

    review_input = st.text_area("Paste a review or comment about a quick-commerce app", height=110,
                                 placeholder="e.g. Ordered a PS5 from Blinkit and the controller was tampered with, never buying electronics from here again")

    PROMPT_TEMPLATE = """You will be given a single user review about a quick-commerce grocery delivery app (Blinkit/Zepto/Instamart).

GOAL: Understand why users repeat-buy the same categories and what stops them from exploring new categories.

STEP 1 — FILTER: Decide if the review has real behavioral signal about shopping habits, category choices, discovery, trust, or barriers to trying something new. Generic praise/complaints with no behavioral detail ("great app", "5 stars", "bad service") have no real signal.

STEP 2 — If it has real signal, extract and return ONLY this JSON, nothing else, no markdown fences:
{{
  "has_signal": true or false,
  "repeat_buying_signal": "yes" or "no",
  "category_mentioned": "specific category or none",
  "barrier_to_new_category": "specific barrier or none",
  "reason_type": "one of: habit, trust, convenience, price, no_discovery, other",
  "info_needed_to_trust_new_category": "specific info/reassurance that would help, or not stated",
  "user_segment_signal": "one of: heavy_user, price_sensitive, quality_focused, one_time_complainer, light_new_user, senior_citizen, unclear",
  "quote": "exact short quote under 15 words from the review, or none",
  "confidence": "high, medium, or low"
}}

If has_signal is false, still return the JSON with has_signal: false and other fields as "none".

Review: {review}"""

    if st.button("Analyze review"):
        if not api_key:
            st.error("Please enter your Gemini API key.")
        elif not review_input.strip():
            st.error("Please paste a review to analyze.")
        else:
            with st.spinner("Running structured extraction..."):
                try:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
                    prompt = PROMPT_TEMPLATE.format(review=review_input)
                    resp = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=30)
                    resp.raise_for_status()
                    text_out = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                    text_out = re.sub(r"```json|```", "", text_out).strip()
                    parsed = json.loads(text_out)
                    if not parsed.get("has_signal", True):
                        st.warning("No real behavioral signal detected — filtered out by design.")
                    else:
                        color = REASON_COLORS.get(parsed.get("reason_type", "other"), MUTED)
                        st.markdown(f"""<div class="synthesis" style="border-left:3px solid {color}">
                        <b>{parsed.get('reason_type','—')}</b> · {parsed.get('category_mentioned','—')} ·
                        {parsed.get('user_segment_signal','—')} · confidence: {parsed.get('confidence','—')}<br>
                        <i>"{parsed.get('quote','—')}"</i></div>""", unsafe_allow_html=True)
                    with st.expander("Raw JSON output"):
                        st.json(parsed)
                except Exception as e:
                    st.error(f"Error: {e}")
    st.markdown('</div>', unsafe_allow_html=True)
