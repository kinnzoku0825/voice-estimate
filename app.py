


import streamlit as st
import pandas as pd
import io
import re
from datetime import date
from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
)
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from streamlit_mic_recorder import speech_to_text

# ----------------------------
# ページ設定
# ----------------------------
st.set_page_config(
    page_title="音声見積書作成ソフト",
    page_icon="🎤",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ----------------------------
# 画面デザイン（PC・スマホ両対応）
# ----------------------------
st.markdown("""
<style>
header[data-testid="stHeader"] { display: none; }
footer { display: none; }
#MainMenu { display: none; }

.stApp {
    background-color: #f5f7fa;
}
.block-container {
    max-width: 1100px !important;
    padding: 1rem 1.2rem !important;
}
h1 {
    font-size: clamp(20px, 4vw, 27px) !important;
    color: #17365d;
}
h2 {
    font-size: clamp(17px, 3vw, 19px) !important;
    color: #17365d;
    margin-top: 0.8rem !important;
}
div[data-testid="stVerticalBlock"] {
    gap: 0.4rem;
}
div[data-testid="stTextInput"] input,
div[data-testid="stDateInput"] input,
div[data-testid="stNumberInput"] input,
div[data-testid="stSelectbox"] div {
    min-height: 38px;
    font-size: 16px !important; /* スマホでタップ時の自動ズーム防止 */
}
.stButton button, .stDownloadButton button {
    border-radius: 8px;
    min-height: 42px;
    font-weight: bold;
}
</style>
""", unsafe_allow_html=True)

# ----------------------------
# 入力内容の初期設定
# ----------------------------
defaults = {
    "company": "",
    "subject": "",
    "quote_no": "001",
    "issue_date": date.today(),
    "deadline": "",
    "delivery": "",
    "method": "",
    "validity": "発行日より30日間",
    "payment": "",
    "remarks": ""
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

if "quote_items" not in st.session_state:
    st.session_state["quote_items"] = pd.DataFrame([
        {
            "商品名": "",
            "数量": 1,
            "単位": "個",
            "単価": 0
        }
    ])

# ----------------------------
# 音声入力（基本情報）
# ----------------------------
st.title("🎤 音声見積書作成ソフト")
st.caption("PC（Mac / Windows）・スマホ対応 ※iPhoneの場合は各入力欄をタップし、キーボードのマイクボタンでも音声入力できます。")

voice_fields = {
    "会社名・お客様名": "company",
    "件名": "subject",
    "見積番号": "quote_no",
    "納期": "deadline",
    "納品場所": "delivery",
    "取引方法": "method",
    "有効期限": "validity",
    "支払条件": "payment",
    "備考": "remarks"
}

left, right = st.columns([3, 2])

with left:
    st.markdown("**🎙️ 音声入力する項目を選択**")
    selected_label = st.selectbox(
        "入力先",
        list(voice_fields.keys()),
        label_visibility="collapsed",
        key="voice_target"
    )

with right:
    st.markdown("**音声入力（Chrome / Edge推奨）**")
    voice_text = speech_to_text(
        language="ja-JP",
        start_prompt="🎤 音声入力開始",
        stop_prompt="⏹️ 音声入力終了",
        just_once=True,
        use_container_width=True,
        key="voice_recorder"
    )

if voice_text and voice_text.strip():
    target = voice_fields[selected_label]
    st.session_state[target] = voice_text.strip()
    st.success(f"「{selected_label}」に音声を入力しました。")
    st.rerun()

st.divider()

# ----------------------------
# お客様情報
# ----------------------------
st.subheader("👤 お客様情報")

c1, c2 = st.columns(2)
with c1:
    st.text_input("会社名・お客様名", key="company")
    st.text_input("件名", key="subject")
with c2:
    st.text_input("見積番号", key="quote_no")
    st.date_input("発行日", key="issue_date")

# ----------------------------
# 見積情報
# ----------------------------
st.subheader("📋 見積情報")

c1, c2, c3 = st.columns(3)
with c1:
    st.text_input("納期", key="deadline")
with c2:
    st.text_input("納品場所", key="delivery")
with c3:
    st.text_input("取引方法", key="method")

c1, c2, c3 = st.columns(3)
with c1:
    st.text_input("有効期限", key="validity")
with c2:
    st.text_input("支払条件", key="payment")
with c3:
    st.text_input("備考", key="remarks")

# ----------------------------
# 商品明細
# ----------------------------
st.subheader("📦 商品明細")
st.caption("音声またはテキストで明細を追加できます。下の表を直接タップして編集・行削除も可能です。")

def parse_item_voice(text):
    clean = text.replace(",", "").replace("、", " ").replace("円", "")
    clean = clean.translate(str.maketrans("０１２３４５６７８９", "0123456789"))
    match = re.search(r"(.+?)\s*(\d+(?:\.\d+)?)\s*([^\d\s]+)?\s*(\d+)$", clean.strip())
    if match:
        name = match.group(1).strip()
        qty = float(match.group(2))
        unit = match.group(3).strip() if match.group(3) else "個"
        price = int(match.group(4))
        return name, qty, unit, price
    else:
        return text.strip(), 1, "個", 0

def add_item_row(name, qty, unit, price):
    new_row = pd.DataFrame([{
        "商品名": name,
        "数量": qty,
        "単位": unit,
        "単価": price
    }])
    current_df = st.session_state["quote_items"]
    if len(current_df) == 1 and str(current_df.iloc[0]["商品名"]).strip() == "" and float(current_df.iloc[0]["単価"]) == 0:
        st.session_state["quote_items"] = new_row
    else:
        st.session_state["quote_items"] = pd.concat([current_df, new_row], ignore_index=True)

# 1. 音声で一括追加エリア
v_col1, v_col2 = st.columns([3, 2])
with v_col1:
    st.markdown("**🎙️ 音声で明細をまとめて追加**（例：「ウェブデザイン 1 式 50000」と発話）")
with v_col2:
    item_voice_text = speech_to_text(
        language="ja-JP",
        start_prompt="🎤 明細を音声で追加",
        stop_prompt="⏹️ 音声入力終了",
        just_once=True,
        use_container_width=True,
        key="item_voice_recorder"
    )

if item_voice_text and item_voice_text.strip():
    name, qty, unit, price = parse_item_voice(item_voice_text)
    add_item_row(name, qty, unit, price)
    st.success(f"明細を追加しました：{name}（{qty:g}{unit} / {price:,}円）")
    st.rerun()

# 2. テキスト＆スマホキーボード音声入力エリア
with st.expander("⌨️ テキスト入力で明細を追加する（スマホのキーボード音声入力も可）", expanded=True):
    f1, f2, f3, f4, f5 = st.columns([4, 1.5, 1.5, 2, 1.5])
    with f1:
        in_name = st.text_input("商品名", key="in_item_name", placeholder="例：ホームページ制作")
    with f2:
        in_qty = st.number_input("数量", min_value=0, value=1, step=1, key="in_item_qty")
    with f3:
        in_unit = st.text_input("単位", value="個", key="in_item_unit")
    with f4:
        in_price = st.number_input("単価（円）", min_value=0, value=0, step=100, key="in_item_price")
    with f5:
        st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
        if st.button("＋ 追加", use_container_width=True):
            if in_name.strip():
                add_item_row(in_name.strip(), in_qty, in_unit.strip() or "個", in_price)
                st.rerun()
            else:
                st.warning("商品名を入力してください。")

# 3. 明細テーブル
edited_items = st.data_editor(
    st.session_state["quote_items"],
    num_rows="dynamic",
    use_container_width=True,
    hide_index=True,
    height=180,
    key="item_editor",
    column_config={
        "商品名": st.column_config.TextColumn("商品名", width="large"),
        "数量": st.column_config.NumberColumn("数量", min_value=0, step=1),
        "単位": st.column_config.TextColumn("単位"),
        "単価": st.column_config.NumberColumn("単価（円）", min_value=0, step=100)
    }
)

st.session_state["quote_items"] = edited_items

# ----------------------------
# 金額計算
# ----------------------------
valid_items = edited_items.fillna({
    "商品名": "",
    "数量": 0,
    "単位": "",
    "単価": 0
})

subtotal = sum(
    float(row["数量"]) * float(row["単価"])
    for _, row in valid_items.iterrows()
)

tax = int(subtotal * 0.10)
total = int(subtotal + tax)

st.subheader("💰 金額計算")

c1, c2, c3 = st.columns(3)
with c1:
    st.metric("小計", f"{subtotal:,.0f} 円")
with c2:
    st.metric("消費税（10%）", f"{tax:,.0f} 円")
with c3:
    st.metric("合計金額（税込）", f"{total:,.0f} 円")

# ----------------------------
# PDF作成
# ----------------------------
def create_pdf():
    buffer = io.BytesIO()
    pdfmetrics.registerFont(UnicodeCIDFont("HeiseiKakuGo-W5"))

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=35,
        leftMargin=35,
        topMargin=35,
        bottomMargin=35
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "JapaneseTitle",
        parent=styles["Title"],
        fontName="HeiseiKakuGo-W5",
        fontSize=22,
        alignment=1,
        spaceAfter=20
    )
    normal = ParagraphStyle(
        "JapaneseNormal",
        parent=styles["Normal"],
        fontName="HeiseiKakuGo-W5",
        fontSize=9,
        leading=14
    )

    story = []
    story.append(Paragraph("御 見 積 書", title_style))
    story.append(Paragraph(f"{st.session_state.company} 様", normal))
    story.append(Spacer(1, 12))

    info = [
        ["見積番号", st.session_state.quote_no, "発行日", str(st.session_state.issue_date)],
        ["件名", st.session_state.subject, "納期", st.session_state.deadline],
        ["納品場所", st.session_state.delivery, "取引方法", st.session_state.method],
        ["有効期限", st.session_state.validity, "支払条件", st.session_state.payment]
    ]

    info_table = Table(info, colWidths=[75, 180, 75, 180])
    info_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "HeiseiKakuGo-W5"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
        ("BACKGROUND", (2, 0), (2, -1), colors.lightgrey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("PADDING", (0, 0), (-1, -1), 7)
    ]))

    story.append(info_table)
    story.append(Spacer(1, 20))

    data = [["No.", "商品名", "数量", "単位", "単価（円）", "金額（円）"]]
    for _, row in valid_items.iterrows():
        if str(row["商品名"]).strip():
            amount = float(row["数量"]) * float(row["単価"])
            data.append([
                str(len(data)),
                str(row["商品名"]),
                f"{float(row['数量']):g}",
                str(row["単位"]),
                f"{float(row['単価']):,.0f}",
                f"{amount:,.0f}"
            ])

    item_table = Table(data, colWidths=[35, 190, 45, 45, 85, 85], repeatRows=1)
    item_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "HeiseiKakuGo-W5"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("ALIGN", (4, 1), (-1, -1), "RIGHT"),
        ("PADDING", (0, 0), (-1, -1), 7)
    ]))

    story.append(item_table)
    story.append(Spacer(1, 20))

    money = [
        ["小計", f"{subtotal:,.0f} 円"],
        ["消費税（10%）", f"{tax:,.0f} 円"],
        ["合計金額（税込）", f"{total:,.0f} 円"]
    ]

    money_table = Table(money, colWidths=[130, 150], hAlign="RIGHT")
    money_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "HeiseiKakuGo-W5"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("PADDING", (0, 0), (-1, -1), 8)
    ]))

    story.append(money_table)
    story.append(Spacer(1, 15))
    story.append(Paragraph(f"備考：{st.session_state.remarks}", normal))

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()

# ----------------------------
# PDFダウンロード（スマホでも確実に保存できるよう直接配置）
# ----------------------------
st.divider()

c1, c2 = st.columns([1, 2])
with c1:
    try:
        pdf_data = create_pdf()
        st.download_button(
            "📄 見積書PDFをダウンロード",
            data=pdf_data,
            file_name=f"見積書_{st.session_state.quote_no}.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True
        )
    except Exception as e:
        st.error(f"PDF作成エラー：{e}")

with c2:
    st.caption("※消費税率は10%で計算しています。スマホでもワンタップでPDFを保存できます。")