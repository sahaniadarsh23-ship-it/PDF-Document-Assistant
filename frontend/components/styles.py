import html
import json
import streamlit as st
import streamlit.components.v1 as components


def inject_custom_css() -> None:
    st.markdown(
        """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

:root {
    --bg-canvas: #F5F7FB;
    --bg-card: #FFFFFF;
    --border-light: #E5E9F2;
    --text-dark: #0F172A;
    --text-muted: #64748B;
    --indigo: #4F46E5;
    --indigo-hover: #4338CA;
}

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

.stApp {
    background-color: var(--bg-canvas) !important;
    color: var(--text-dark) !important;
}

/* Hide default Streamlit toolbar / Deploy button / extra header height */
[data-testid="stToolbar"],
[data-testid="stAppDeployButton"],
[data-testid="stDecoration"],
#MainMenu {
    display: none !important;
}

[data-testid="stHeader"] {
    background: transparent !important;
    height: 0 !important;
    min-height: 0 !important;
}

section[data-testid="stMain"] .block-container {
    padding-top: 0.9rem !important;
    padding-bottom: 2.5rem !important;
    max-width: 1120px !important;
}

/* ---------------- NAVY SIDEBAR ---------------- */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #131B3E 0%, #0C122D 58%, #191645 100%) !important;
    border-right: none !important;
    min-width: 242px !important;
    max-width: 258px !important;
}

[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
    padding-top: 1.25rem !important;
}

[data-testid="stSidebar"] hr {
    border-color: rgba(255, 255, 255, 0.1) !important;
}

/* Sidebar Navigation Buttons (high specificity so secondary rule never overrides) */
[data-testid="stSidebar"] div[class*="st-key-nav_"] .stButton > button[kind="secondary"] {
    background: transparent !important;
    border: 1px solid transparent !important;
    border-radius: 10px !important;
    color: #CBD5E1 !important;
    justify-content: flex-start !important;
    text-align: left !important;
    padding: 0.58rem 0.9rem !important;
    font-weight: 500 !important;
    font-size: 0.94rem !important;
    box-shadow: none !important;
    transition: all 0.16s ease !important;
}

[data-testid="stSidebar"] div[class*="st-key-nav_"] .stButton > button[kind="secondary"] > div,
[data-testid="stSidebar"] div[class*="st-key-nav_"] .stButton > button[kind="secondary"] span[data-has-shortcut] {
    width: 100% !important;
    justify-content: flex-start !important;
    text-align: left !important;
}

[data-testid="stSidebar"] div[class*="st-key-nav_"] .stButton > button[kind="secondary"] * {
    color: #CBD5E1 !important;
}

[data-testid="stSidebar"] div[class*="st-key-nav_"] .stButton > button[kind="secondary"]:hover {
    background: rgba(255, 255, 255, 0.08) !important;
    border-color: transparent !important;
    color: #FFFFFF !important;
}

[data-testid="stSidebar"] div[class*="st-key-nav_"] .stButton > button[kind="secondary"]:hover * {
    color: #FFFFFF !important;
}

[data-testid="stSidebar"] div[class*="st-key-nav_active_"] .stButton > button[kind="secondary"] {
    background: rgba(99, 102, 241, 0.28) !important;
    border: 1px solid rgba(129, 140, 248, 0.25) !important;
    color: #FFFFFF !important;
    font-weight: 600 !important;
}

[data-testid="stSidebar"] div[class*="st-key-nav_active_"] .stButton > button[kind="secondary"] * {
    color: #FFFFFF !important;
}

/* ---------------- TYPOGRAPHY ---------------- */
h1, h2, h3, h4 {
    color: var(--text-dark) !important;
    letter-spacing: -0.02em;
}

p, label, li {
    color: #334155;
}

/* ---------------- GENERIC BUTTONS ---------------- */
.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #525CEB 0%, #4F46E5 100%) !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 10px !important;
    padding: 0.55rem 1.15rem !important;
    font-weight: 600 !important;
    font-size: 0.9rem !important;
    box-shadow: 0 4px 12px rgba(79, 70, 229, 0.22) !important;
    transition: all 0.18s ease !important;
}

.stButton > button[kind="primary"] * {
    color: #FFFFFF !important;
}

.stButton > button[kind="primary"]:hover {
    background: linear-gradient(135deg, #4338CA 0%, #3730A3 100%) !important;
    transform: translateY(-1px);
}

.stButton > button[kind="secondary"] {
    background: #FFFFFF !important;
    color: #1E293B !important;
    border: 1px solid #DCE2EE !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04) !important;
}

.stButton > button[kind="secondary"]:hover {
    border-color: #4F46E5 !important;
    color: #4F46E5 !important;
    background: #F8FAFF !important;
}

.stButton > button[kind="tertiary"] {
    background: transparent !important;
    color: #3B5BDB !important;
    border: none !important;
    box-shadow: none !important;
    font-weight: 600 !important;
    font-size: 0.88rem !important;
    padding: 0.25rem 0.5rem !important;
}

.stButton > button[kind="tertiary"] * {
    color: #3B5BDB !important;
}

.stDownloadButton > button {
    background: #FFFFFF !important;
    color: #0F172A !important;
    border: 1px solid #DCE2EE !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
}

.stDownloadButton > button:hover {
    border-color: #4F46E5 !important;
    color: #4F46E5 !important;
}

/* ---------------- TOPBAR & INPUTS ---------------- */
.st-key-topbar_wrap {
    background: #FFFFFF !important;
    border: 1px solid #E5E9F2 !important;
    border-radius: 14px !important;
    padding: 10px 18px !important;
    margin-bottom: 14px !important;
    box-shadow: 0 1px 6px rgba(15, 23, 42, 0.03) !important;
}

.stTextInput input, .stTextArea textarea, .stSelectbox div[data-baseweb="select"] > div {
    background-color: #FFFFFF !important;
    color: #0F172A !important;
    border: 1px solid #DCE2EE !important;
    border-radius: 10px !important;
    box-shadow: none !important;
}

.stTextInput div[data-baseweb="input"],
.stTextInput div[data-baseweb="base-input"] {
    background-color: #FFFFFF !important;
    border-color: #E2E8F0 !important;
    border-radius: 10px !important;
}

.st-key-topbar_search div[data-baseweb="input"] {
    border: 1px solid #E2E8F0 !important;
    border-radius: 10px !important;
    background-color: #F8FAFC !important;
}

.st-key-topbar_search div[data-baseweb="base-input"] {
    background-color: transparent !important;
    border: none !important;
}

.st-key-topbar_search input {
    background-color: transparent !important;
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='%2394A3B8' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='11' cy='11' r='8'/%3E%3Cpath d='m21 21-4.3-4.3'/%3E%3C/svg%3E") !important;
    background-repeat: no-repeat !important;
    background-position: 12px center !important;
    border: none !important;
    color: #0F172A !important;
    height: 38px !important;
    padding-left: 36px !important;
    font-size: 0.9rem !important;
}

.st-key-topbar_search input::placeholder {
    color: #94A3B8 !important;
}

/* Bell Popover Button (hide chevron) */
.st-key-topbar_bell [data-testid="stPopoverButton"] {
    background: #FFFFFF !important;
    border: 1px solid #E2E8F0 !important;
    border-radius: 50% !important;
    width: 38px !important;
    height: 38px !important;
    min-height: 38px !important;
    padding: 0 !important;
    color: #334155 !important;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04) !important;
}

.st-key-topbar_bell [data-testid="stPopoverButton"] > div > div:last-child {
    display: none !important;
}

.st-key-topbar_bell [data-testid="stPopoverButton"] [data-testid="stIconMaterial"] {
    color: #334155 !important;
    font-size: 1.15rem !important;
}

.avatar-circle {
    width: 38px;
    height: 38px;
    border-radius: 50%;
    background: linear-gradient(135deg, #4F46E5 0%, #3B82F6 100%);
    color: #FFFFFF;
    font-weight: 700;
    font-size: 0.95rem;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 2px 8px rgba(79, 70, 229, 0.25);
    margin-left: auto;
}

/* ---------------- HERO BANNER ---------------- */
.suite-hero {
    background-color: #EEF1FF;
    background-image:
        url("data:image/svg+xml,%3Csvg width='520' height='180' viewBox='0 0 520 180' fill='none' xmlns='http://www.w3.org/2000/svg'%3E%3Cpath d='M120 180C170 110 250 110 310 60C360 18 440 0 520 0V180H120Z' fill='%23DCE3FF' fill-opacity='0.65'/%3E%3Cpath d='M250 180C300 120 370 125 430 75C465 46 495 35 520 30V180H250Z' fill='%23C9D4FF' fill-opacity='0.55'/%3E%3C/svg%3E"),
        linear-gradient(125deg, #F6F7FF 0%, #ECEFFF 55%, #DFCFFF 100%);
    background-repeat: no-repeat, no-repeat;
    background-position: right bottom, center;
    background-size: auto 100%, cover;
    border: 1px solid #DCE3F8;
    border-radius: 16px;
    padding: 24px 32px;
    margin: 2px 0 18px 0;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 24px;
    box-shadow: 0 4px 18px rgba(79, 70, 229, 0.06);
    overflow: hidden;
}

.suite-hero-title {
    font-size: 1.78rem;
    font-weight: 800;
    color: #0F172A;
    margin: 0 0 8px 0;
    letter-spacing: -0.025em;
}

.suite-hero-sub {
    color: #475569;
    font-size: 0.96rem;
    line-height: 1.5;
    margin: 0;
    max-width: 560px;
}

/* ---------------- UPLOAD DOCUMENT CARD & CENTERED DROPZONE ---------------- */
.st-key-upload_card, .st-key-docs_upload_card {
    background: #FFFFFF !important;
    border: 1px solid #E5E9F2 !important;
    border-radius: 16px !important;
    padding: 20px 24px 20px 24px !important;
    box-shadow: 0 2px 12px rgba(15, 23, 42, 0.04) !important;
    margin-bottom: 18px !important;
}

[data-testid="stFileUploader"] {
    background: transparent !important;
    border: none !important;
    padding: 0 !important;
}

[data-testid="stFileUploaderDropzone"] {
    display: flex !important;
    flex-direction: column !important;
    align-items: center !important;
    justify-content: center !important;
    text-align: center !important;
    background: #F8FAFF !important;
    border: 1.5px dashed #C7D2FE !important;
    border-radius: 14px !important;
    padding: 26px 20px 24px 20px !important;
    gap: 14px !important;
    transition: border-color 0.2s ease, background 0.2s ease !important;
}

[data-testid="stFileUploaderDropzone"]:hover {
    border-color: #4F46E5 !important;
    background: #F3F6FF !important;
}

[data-testid="stFileUploaderDropzoneInstructions"] {
    order: 1 !important;
    display: flex !important;
    flex-direction: column !important;
    align-items: center !important;
    justify-content: center !important;
    text-align: center !important;
    margin: 0 !important;
    padding: 0 !important;
}

[data-testid="stFileUploaderDropzoneInstructions"]::before {
    content: "" !important;
    display: block !important;
    width: 34px !important;
    height: 34px !important;
    margin-bottom: 8px !important;
    background-image: url("data:image/svg+xml,%3Csvg width='34' height='34' viewBox='0 0 24 24' fill='none' xmlns='http://www.w3.org/2000/svg'%3E%3Cpath d='M12 15V3M12 3L8 7M12 3L16 7' stroke='%234F46E5' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'/%3E%3Cpath d='M4 14V18C4 19.1046 4.89543 20 6 20H18C19.1046 20 20 19.1046 20 18V14' stroke='%234F46E5' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E") !important;
    background-repeat: no-repeat !important;
    background-position: center !important;
}

[data-testid="stFileUploaderDropzoneInstructions"] > div {
    display: flex !important;
    flex-direction: column !important;
    align-items: center !important;
    gap: 4px !important;
}

[data-testid="stFileUploaderDropzoneInstructions"] > div > span {
    display: none !important;
}

[data-testid="stFileUploaderDropzoneInstructions"] > div::before {
    content: "Drag & drop your PDF, DOCX, or TXT here or click to browse" !important;
    font-size: 0.95rem !important;
    font-weight: 700 !important;
    color: #0F172A !important;
}

[data-testid="stFileUploaderDropzoneInstructions"] > div::after {
    content: "Supported formats: PDF, DOCX, TXT (Max 50 MB)" !important;
    font-size: 0.82rem !important;
    font-weight: 400 !important;
    color: #64748B !important;
}

[data-testid="stFileUploaderDropzone"] > span {
    order: 2 !important;
}

[data-testid="stFileUploaderDropzone"] button[kind="secondary"] {
    background: linear-gradient(135deg, #525CEB 0%, #4F46E5 100%) !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 9px !important;
    padding: 0.5rem 1.35rem !important;
    font-weight: 600 !important;
    box-shadow: 0 3px 10px rgba(79, 70, 229, 0.24) !important;
}

[data-testid="stFileUploaderDropzone"] button[kind="secondary"]:hover {
    background: linear-gradient(135deg, #4338CA 0%, #3730A3 100%) !important;
}

[data-testid="stFileUploaderDropzone"] button[kind="secondary"] * {
    color: #FFFFFF !important;
}

[data-testid="stFileUploaderDropzone"] button[kind="secondary"] [data-testid="stMarkdownContainer"] p {
    font-size: 0 !important;
    margin: 0 !important;
}

[data-testid="stFileUploaderDropzone"] button[kind="secondary"] [data-testid="stMarkdownContainer"] p::after {
    content: "Choose File" !important;
    font-size: 0.88rem !important;
    font-weight: 600 !important;
    color: #FFFFFF !important;
}

/* ---------------- 4 PASTEL ACTION CARDS ---------------- */
div[class*="st-key-act_"] .stButton > button[kind="secondary"] {
    height: auto !important;
    min-height: 148px !important;
    padding: 18px 18px !important;
    border-radius: 14px !important;
    display: flex !important;
    flex-direction: column !important;
    align-items: flex-start !important;
    justify-content: flex-start !important;
    text-align: left !important;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03) !important;
    transition: transform 0.18s ease, box-shadow 0.18s ease !important;
}

div[class*="st-key-act_"] .stButton > button[kind="secondary"]:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 8px 20px rgba(15, 23, 42, 0.08) !important;
}

div[class*="st-key-act_"] .stButton > button[kind="secondary"] > div {
    width: 100% !important;
}

div[class*="st-key-act_"] .stButton > button[kind="secondary"] span[data-has-shortcut] {
    display: flex !important;
    flex-direction: column !important;
    align-items: flex-start !important;
    justify-content: flex-start !important;
    gap: 10px !important;
    width: 100% !important;
}

div[class*="st-key-act_"] .stButton > button[kind="secondary"] [data-testid="stMarkdownContainer"] {
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: unset !important;
    text-align: left !important;
    width: 100% !important;
}

div[class*="st-key-act_"] .stButton > button[kind="secondary"] [data-testid="stMarkdownContainer"] p {
    font-size: 0.85rem !important;
    line-height: 1.42 !important;
    color: #475569 !important;
    margin: 0 !important;
    text-align: left !important;
    white-space: normal !important;
}

div[class*="st-key-act_"] .stButton > button[kind="secondary"] [data-testid="stMarkdownContainer"] strong {
    display: inline-block !important;
    font-size: 0.98rem !important;
    font-weight: 700 !important;
    color: #0F172A !important;
    margin-bottom: 4px !important;
}

div[class*="st-key-act_"] .stButton > button[kind="secondary"] [data-testid="stIconMaterial"] {
    font-size: 1.55rem !important;
}

div.st-key-act_summarize .stButton > button[kind="secondary"] {
    background: #EAF2FF !important;
    border: 1px solid #D5E5FF !important;
}
div.st-key-act_summarize .stButton > button[kind="secondary"] [data-testid="stIconMaterial"] {
    color: #2563EB !important;
}

div.st-key-act_find .stButton > button[kind="secondary"] {
    background: #E9F9F0 !important;
    border: 1px solid #CDEFD9 !important;
}
div.st-key-act_find .stButton > button[kind="secondary"] [data-testid="stIconMaterial"] {
    color: #16A34A !important;
}

div.st-key-act_keypoints .stButton > button[kind="secondary"] {
    background: #FFF4E6 !important;
    border: 1px solid #FFE1BF !important;
}
div.st-key-act_keypoints .stButton > button[kind="secondary"] [data-testid="stIconMaterial"] {
    color: #EA580C !important;
}

div.st-key-act_comprehensive .stButton > button[kind="secondary"] {
    background: #F3EEFF !important;
    border: 1px solid #E2D5FE !important;
}
div.st-key-act_comprehensive .stButton > button[kind="secondary"] [data-testid="stIconMaterial"] {
    color: #7C3AED !important;
}

/* ---------------- WHITE PANELS, TABLE & BADGES ---------------- */
.white-card, .st-key-recent_table_card {
    background: #FFFFFF !important;
    border: 1px solid #E5E9F2 !important;
    border-radius: 16px !important;
    padding: 16px 20px !important;
    box-shadow: 0 2px 10px rgba(15, 23, 42, 0.03) !important;
}

.st-key-recent_table_header {
    background: #F3F6FB !important;
    border-radius: 10px !important;
    padding: 8px 12px !important;
    margin-bottom: 8px !important;
}

/* Row menu ••• button (hide chevron) */
div[class*="st-key-row_menu_"] [data-testid="stPopoverButton"] {
    background: transparent !important;
    border: none !important;
    color: #475569 !important;
    font-weight: 700 !important;
    box-shadow: none !important;
    padding: 2px 8px !important;
    min-height: 28px !important;
    margin: 0 auto !important;
}

div[class*="st-key-row_menu_"] [data-testid="stPopoverButton"]:hover {
    background: #F1F5F9 !important;
    border-radius: 8px !important;
}

div[class*="st-key-row_menu_"] [data-testid="stPopoverButton"] > div > div:last-child {
    display: none !important;
}

.doc-card {
    background: #FFFFFF;
    border: 1px solid #E5E9F2;
    border-radius: 14px;
    padding: 16px 18px;
    margin-bottom: 10px;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
    transition: border-color 0.18s ease, box-shadow 0.18s ease;
}

.doc-card:hover {
    border-color: #818CF8;
    box-shadow: 0 6px 16px rgba(79, 70, 229, 0.08);
}

.doc-title {
    color: #0F172A;
    font-weight: 700;
    font-size: 0.96rem;
    margin-bottom: 6px;
    word-break: break-word;
}

.doc-meta {
    color: #64748B;
    font-size: 0.83rem;
}

.badge {
    display: inline-block;
    padding: 3px 8px;
    border-radius: 6px;
    font-size: 0.7rem;
    font-weight: 700;
    letter-spacing: 0.02em;
    flex-shrink: 0;
}

.badge-pdf {
    background: #DC2626;
    color: #FFFFFF;
}

.badge-docx {
    background: #2563EB;
    color: #FFFFFF;
}

.badge-txt {
    background: #0D9488;
    color: #FFFFFF;
}

.badge-green {
    background: #DCFCE7;
    color: #15803D;
    border: 1px solid #BBF7D0;
}

.badge-amber {
    background: #FEF3C7;
    color: #B45309;
    border: 1px solid #FDE68A;
}

.badge-red {
    background: #FEE2E2;
    color: #B91C1C;
    border: 1px solid #FECACA;
}

.badge-indigo {
    background: #EEF2FF;
    color: #4338CA;
    border: 1px solid #C7D2FE;
}

/* Chat Styling */
[data-testid="stChatMessage"] {
    background: #FFFFFF !important;
    border: 1px solid #E5E9F2 !important;
    border-radius: 14px !important;
    padding: 12px 16px !important;
    margin-bottom: 10px !important;
    box-shadow: 0 1px 4px rgba(15, 23, 42, 0.03) !important;
}

.source-pill {
    display: inline-block;
    background: #EEF2FF;
    border: 1px solid #C7D2FE;
    color: #3730A3;
    border-radius: 8px;
    padding: 4px 10px;
    font-size: 0.78rem;
    font-weight: 600;
    margin: 4px 6px 4px 0;
}
</style>
        """,
        unsafe_allow_html=True,
    )


def file_type_badge_html(file_type: str) -> str:
    ft = (file_type or "PDF").upper()
    if ft == "PDF":
        cls = "badge-pdf"
    elif ft == "DOCX":
        cls = "badge-docx"
    elif ft == "TXT":
        cls = "badge-txt"
    else:
        cls = "badge-indigo"
    return f"<span class='badge {cls}'>{html.escape(ft)}</span>"


def status_badge_html(status: str) -> str:
    norm = (status or "Unknown").strip().lower()
    if norm == "indexed":
        cls = "badge-green"
    elif norm in ("processing", "uploaded"):
        cls = "badge-amber"
    elif norm == "failed":
        cls = "badge-red"
    else:
        cls = "badge-indigo"
    return f"<span class='badge {cls}'>● {html.escape(status)}</span>"


def format_file_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def format_date(iso_str: str) -> str:
    if not iso_str or iso_str == "Previously Indexed":
        return "Previously Indexed"
    try:
        from datetime import datetime
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.strftime("%b %d, %Y")
    except Exception:
        return iso_str[:10]


def render_copy_button(text_to_copy: str, label: str = "Copy Response", key: str = "copy") -> None:
    encoded = json.dumps(text_to_copy)
    safe_btn_id = f"copy_btn_{abs(hash(key))}"
    html_code = f"""
    <div style="margin: 2px 0 4px 0;">
      <button id="{safe_btn_id}"
        onclick='navigator.clipboard.writeText({encoded}).then(() => {{
            const b = document.getElementById("{safe_btn_id}");
            b.innerText = "✓ Copied!";
            b.style.borderColor = "#16A34A";
            b.style.color = "#15803D";
            setTimeout(() => {{
                b.innerText = "📋 {html.escape(label)}";
                b.style.borderColor = "#DCE2EE";
                b.style.color = "#334155";
            }}, 1800);
        }})'
        style="
            background:#FFFFFF;
            color:#334155;
            border:1px solid #DCE2EE;
            border-radius:8px;
            padding:5px 12px;
            font-size:12px;
            font-weight:600;
            cursor:pointer;
            font-family:Inter,sans-serif;
        ">📋 {html.escape(label)}</button>
    </div>
    """
    components.html(html_code, height=38)
