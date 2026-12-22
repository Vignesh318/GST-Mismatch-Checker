import streamlit as st
import pandas as pd
import re
from thefuzz import fuzz
import io

# Page configuration
st.set_page_config(page_title="GST Mismatch Checker", layout="wide")

st.markdown("""
    <style>
    .main {
        background-color: #f6ecdb;
    }
    .stMetric {
        background-color: #fffaf2;
        padding: 15px;
        border-radius: 10px;
        border: 1px solid #ead9bf;
    }
    </style>
    """, unsafe_allow_html=True)

def clean_gstin(s):
    if pd.isna(s): return ""
    return re.sub(r'[^A-Z0-9]', '', str(s).upper())

def clean_inv(s):
    if pd.isna(s): return ""
    # Remove spaces, hyphens, slashes, dots and leading zeros
    s = re.sub(r'[\s\-\/\.]', '', str(s).upper())
    return s.lstrip('0')

def num(v):
    if pd.isna(v) or v == '': return 0.0
    try:
        if isinstance(v, str):
            v = re.sub(r'[^0-9.\-]', '', v)
        return float(v)
    except:
        return 0.0

def get_total_tax(df):
    return df.get('igst', 0) + df.get('cgst', 0) + df.get('sgst', 0)

def load_data(file):
    if file.name.endswith('.csv'):
        return pd.read_csv(file)
    else:
        return pd.read_excel(file)

st.title("GST Mismatch Checker")
st.write("Purchase register vs GSTR-2B")

# Sidebar for inputs
with st.sidebar:
    st.header("Upload Files")
    reg_file = st.file_uploader("Purchase Register (CSV/XLSX)", type=['csv', 'xlsx'])
    b2b_file = st.file_uploader("GSTR-2B (CSV/XLSX)", type=['csv', 'xlsx'])

    tolerance = st.number_input("Rounding tolerance (₹)", value=1.0, step=0.5)

    run_analysis = st.button("Run Analysis", type="primary")

    st.info("No files are uploaded to any server. Everything runs locally in this Streamlit app.")

if reg_file and b2b_file:
    reg_df_raw = load_data(reg_file)
    b2b_df_raw = load_data(b2b_file)

    st.header("Column Mapping")
    st.write("Map the columns in your purchase register to the standard fields.")

    cols = reg_df_raw.columns.tolist()

    # Auto-mapping logic
    def find_best_match(target, options):
        target = target.lower()
        for opt in options:
            o = opt.lower().replace(" ", "").replace("_", "")
            if target in o:
                return opt
        return options[0] if options else None

    col1, col2, col3 = st.columns(3)
    with col1:
        map_gstin = st.selectbox("Supplier GSTIN", cols, index=cols.index(find_best_match("gstin", cols)))
        map_name = st.selectbox("Supplier Name", cols, index=cols.index(find_best_match("name", cols)))
    with col2:
        map_invno = st.selectbox("Invoice No", cols, index=cols.index(find_best_match("invno", cols)))
        map_invdate = st.selectbox("Invoice Date", cols, index=cols.index(find_best_match("date", cols)))
    with col3:
        map_taxable = st.selectbox("Taxable Value", cols, index=cols.index(find_best_match("taxable", cols)))
        map_igst = st.selectbox("IGST", cols, index=cols.index(find_best_match("igst", cols)))
        map_cgst = st.selectbox("CGST", cols, index=cols.index(find_best_match("cgst", cols)))
        map_sgst = st.selectbox("SGST", cols, index=cols.index(find_best_match("sgst", cols)))

    if run_analysis:
        # Process Data
        reg = pd.DataFrame()
        reg['gstin'] = reg_df_raw[map_gstin].apply(clean_gstin)
        reg['name'] = reg_df_raw[map_name].fillna('')
        reg['invno'] = reg_df_raw[map_invno].apply(clean_inv)
        reg['invdate'] = reg_df_raw[map_invdate].astype(str)
        reg['taxable'] = reg_df_raw[map_taxable].apply(num)
        reg['igst'] = reg_df_raw[map_igst].apply(num)
        reg['cgst'] = reg_df_raw[map_cgst].apply(num)
        reg['sgst'] = reg_df_raw[map_sgst].apply(num)
        reg['total_tax'] = reg['igst'] + reg['cgst'] + reg['sgst']
        reg['key'] = reg['gstin'] + "|" + reg['invno']

        # Process B2B (assuming standard names or similar auto-detection)
        b2b_cols = b2b_df_raw.columns.tolist()
        b2b = pd.DataFrame()

        def get_b2b_col(targets):
            for t in targets:
                match = find_best_match(t, b2b_cols)
                if match and t in match.lower().replace(" ", ""):
                    return match
            return b2b_cols[0]

        b2b['gstin'] = b2b_df_raw[get_b2b_col(['gstin'])].apply(clean_gstin)
        b2b['name'] = b2b_df_raw[get_b2b_col(['suppliername', 'name'])].fillna('')
        b2b['invno'] = b2b_df_raw[get_b2b_col(['invno', 'invoiceno'])].apply(clean_inv)
        b2b['invdate'] = b2b_df_raw[get_b2b_col(['invdate', 'date'])].astype(str)
        b2b['taxable'] = b2b_df_raw[get_b2b_col(['taxable'])].apply(num)
        b2b['igst'] = b2b_df_raw[get_b2b_col(['igst'])].apply(num)
        b2b['cgst'] = b2b_df_raw[get_b2b_col(['cgst'])].apply(num)
        b2b['sgst'] = b2b_df_raw[get_b2b_col(['sgst'])].apply(num)
        b2b['total_tax'] = b2b['igst'] + b2b['cgst'] + b2b['sgst']
        b2b['key'] = b2b['gstin'] + "|" + b2b['invno']

        # Analysis logic
        matched = []
        mismatch = []
        missing_in_2b = []

        b2b_dict = b2b.groupby('key').first().to_dict('index')
        used_b2b_keys = set()

        for idx, r in reg.iterrows():
            k = r['key']
            if k in b2b_dict:
                cand = b2b_dict[k]
                diff = abs(r['total_tax'] - cand['total_tax'])
                if diff <= tolerance:
                    matched.append({**r, 'diff': diff, 'b2b_tax': cand['total_tax']})
                else:
                    mismatch.append({**r, 'diff': diff, 'b2b_tax': cand['total_tax']})
                used_b2b_keys.add(k)
            else:
                missing_in_2b.append(r)

        missing_in_books = b2b[~b2b['key'].isin(reg['key'])]

        # Possible matches (Fuzzy)
        possible = []
        reg_missing = [r for r in missing_in_2b]
        b2b_unused = b2b[~b2b['key'].isin(used_b2b_keys)]

        for r in reg_missing:
            # Match by GSTIN first
            same_gstin = b2b_unused[b2b_unused['gstin'] == r['gstin']]
            for _, b in same_gstin.iterrows():
                score = fuzz.ratio(r['invno'], b['invno'])
                if score >= 80: # Roughly equivalent to distance 2
                    possible.append({
                        'gstin': r['gstin'],
                        'name': r['name'],
                        'reg_inv': r['invno'],
                        'b2b_inv': b['invno'],
                        'score': score
                    })

        # Results Display
        st.header("Analysis Results")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Matched", len(matched))
        m2.metric("Value Mismatch", len(mismatch))
        m3.metric("Missing in 2B", len(missing_in_2b))
        m4.metric("Missing in Books", len(missing_in_books))

        m5, m6, m7, m8 = st.columns(4)
        total_risk = sum(m['total_tax'] for m in mismatch) + sum(r['total_tax'] for r in missing_in_2b)
        m5.metric("Tax at Risk", f"₹{total_risk:,.2f}")
        m6.metric("Possible Matches", len(possible))
        m7.metric("Match Rate", f"{len(matched)/len(reg)*100:.1f}%" if len(reg)>0 else "0%")

        # Risk Chart
        st.subheader("Tax at risk per supplier")
        risk_data = {}
        for m in mismatch:
            risk_data[m['gstin']] = risk_data.get(m['gstin'], 0) + m['total_tax']
        for r in missing_in_2b:
            risk_data[r['gstin']] = risk_data.get(r['gstin'], 0) + r['total_tax']

        if risk_data:
            risk_df = pd.DataFrame(list(risk_data.items()), columns=['GSTIN', 'Risk']).sort_values('Risk', ascending=False).head(10)
            st.bar_chart(risk_df.set_index('GSTIN'))
        else:
            st.write("No tax at risk identified.")

        # Tabs for details
        tab1, tab2, tab3, tab4, tab5 = st.tabs(["Matched", "Mismatch", "Missing in 2B", "Missing in Books", "Possible Matches"])

        with tab1:
            st.dataframe(pd.DataFrame(matched)[['gstin', 'name', 'invno', 'invdate', 'taxable', 'total_tax', 'diff']] if matched else pd.DataFrame())
        with tab2:
            st.dataframe(pd.DataFrame(mismatch)[['gstin', 'name', 'invno', 'total_tax', 'b2b_tax', 'diff']] if mismatch else pd.DataFrame())
        with tab3:
            st.dataframe(pd.DataFrame(missing_in_2b)[['gstin', 'name', 'invno', 'taxable', 'total_tax']] if missing_in_2b else pd.DataFrame())
        with tab4:
            st.dataframe(missing_in_books[['gstin', 'name', 'invno', 'taxable', 'total_tax']] if not missing_in_books.empty else pd.DataFrame())
        with tab5:
            st.dataframe(pd.DataFrame(possible) if possible else pd.DataFrame())

        # Export
        st.subheader("Export Report")
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
            if matched: pd.DataFrame(matched).to_excel(writer, sheet_name='Matched', index=False)
            if mismatch: pd.DataFrame(mismatch).to_excel(writer, sheet_name='Mismatch', index=False)
            if missing_in_2b: pd.DataFrame(missing_in_2b).to_excel(writer, sheet_name='Missing_in_2B', index=False)
            if not missing_in_books.empty: missing_in_books.to_excel(writer, sheet_name='Missing_in_Books', index=False)
            if possible: pd.DataFrame(possible).to_excel(writer, sheet_name='Possible_Matches', index=False)
            if risk_data: pd.DataFrame(list(risk_data.items()), columns=['GSTIN', 'Risk']).to_excel(writer, sheet_name='Risk_Summary', index=False)

        st.download_button(
            label="Download Excel Report",
            data=buffer.getvalue(),
            file_name="gst_mismatch_report.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

else:
    st.info("Please upload both the Purchase Register and GSTR-2B files to begin.")

    if st.button("Load Sample Data"):
        st.warning("Sample data functionality would involve generating dummy CSVs. Please upload your own files.")

