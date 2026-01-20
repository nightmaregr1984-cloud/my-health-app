import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import re

# --- ΡΥΘΜΙΣΕΙΣ ---
st.set_page_config(page_title="Health Tracker", layout="centered", page_icon="🩺")
st.title("🩺 Ο Φάκελος Υγείας μου")

# --- ΣΥΝΑΡΤΗΣΕΙΣ ---
def parse_normal_range(range_str):
    """Μετατρέπει το string (π.χ. '10-50') σε αριθμούς min, max"""
    if pd.isna(range_str) or range_str == "": return None, None
    range_str = str(range_str).replace(',', '.') # Αντικατάσταση , με .
    
    # Περίπτωση < 200
    if '<' in range_str:
        nums = re.findall(r"[-+]?\d*\.\d+|\d+", range_str)
        if nums: return 0, float(nums[0])
    # Περίπτωση > 35
    if '>' in range_str:
        nums = re.findall(r"[-+]?\d*\.\d+|\d+", range_str)
        if nums: return float(nums[0]), None
    # Περίπτωση 10-50
    nums = re.findall(r"[-+]?\d*\.\d+|\d+", range_str)
    if len(nums) >= 2: return float(nums[0]), float(nums[1])
    return None, None

def find_header_row(df_preview):
    """Ψάχνει σε ποια γραμμή βρίσκεται η λέξη 'Ημερομηνία'"""
    for idx, row in df_preview.iterrows():
        # Μετατρέπουμε τη γραμμή σε κείμενο για να ψάξουμε
        row_str = " ".join([str(x).lower() for x in row.values])
        if "ημερ" in row_str or "date" in row_str:
            return idx # Επιστρέφουμε ΑΚΡΙΒΩΣ το index που βρέθηκε
    return None

def create_chart(df, date_col, value_col, range_col):
    # Ταξινόμηση και καθαρισμός
    df = df.sort_values(by=date_col)
    df[value_col] = pd.to_numeric(df[value_col], errors='coerce')
    df = df.dropna(subset=[value_col])
    
    if df.empty:
        st.warning(f"Δεν βρέθηκαν αριθμητικά δεδομένα για: {value_col}")
        return

    # Εύρεση ορίων (από την τελευταία μέτρηση που έχει όρια)
    y_min_ref, y_max_ref = None, None
    if range_col and range_col in df.columns:
        # Παίρνουμε την τελευταία μη κενή τιμή ορίων
        last_valid_range = df[range_col].dropna().iloc[-1] if not df[range_col].dropna().empty else ""
        y_min_ref, y_max_ref = parse_normal_range(last_valid_range)

    # Δημιουργία Γραφήματος
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df[date_col], y=df[value_col], mode='lines+markers+text',
        name='Τιμή', line=dict(color='#1f77b4', width=3),
        marker=dict(size=10, color='#1f77b4'),
        text=df[value_col], textposition="top center"
    ))

    # Προσθήκη Πράσινης Ζώνης
    if y_min_ref is not None:
        upper_bound = y_max_ref if y_max_ref is not None else df[value_col].max() * 1.5
        fig.add_hrect(y0=y_min_ref, y1=upper_bound, fillcolor="green", opacity=0.1, layer="below", line_width=0)

    fig.update_layout(
        title=f"Εξέλιξη: {value_col}", xaxis_title="", yaxis_title="Τιμή",
        margin=dict(l=20, r=20, t=40, b=20), hovermode="x unified", height=400
    )
    st.plotly_chart(fig, use_container_width=True)
    
    # Λεζάντα ορίων
    if y_min_ref is not None:
        range_txt = f"{y_min_ref} - {y_max_ref}" if y_max_ref else f"> {y_min_ref}"
        st.caption(f"🎯 Φυσιολογικά Όρια: **{range_txt}**")

# --- MAIN LOGIC ---
uploaded_file = st.file_uploader("📂 Ανέβασε το αρχείο Excel", type=['xlsx', 'xls'])

if uploaded_file:
    # 1. Διαβάζουμε τα ονόματα των φύλλων
    try:
        xls_file = pd.ExcelFile(uploaded_file)
        sheet_names = xls_file.sheet_names
        
        # 2. Φτιάχνουμε Tabs
        tabs = st.tabs(sheet_names)
        
        for i, sheet in enumerate(sheet_names):
            with tabs[i]:
                # Βήμα Α: Σκανάρισμα για την επικεφαλίδα (πρώτες 20 γραμμές)
                # Header=None για να διαβάσουμε τα πάντα ως δεδομένα
                df_preview = pd.read_excel(uploaded_file, sheet_name=sheet, header=None, nrows=20)
                header_row = find_header_row(df_preview)
                
                if header_row is not None:
                    # Βήμα Β: Διάβασμα με τη σωστή επικεφαλίδα
                    df = pd.read_excel(uploaded_file, sheet_name=sheet, header=header_row)
                    
                    # Βήμα Γ: Καθαρισμός Στηλών
                    # Πετάμε στήλες που λένε "Unnamed"
                    df = df.loc[:, ~df.columns.str.contains('^Unnamed', na=False)]
                    
                    # Βρίσκουμε την ημερομηνία
                    date_col = next((c for c in df.columns if "ημερ" in str(c).lower() or "date" in str(c).lower()), None)
                    
                    if date_col:
                        df[date_col] = pd.to_datetime(df[date_col], format="%Y-%m-%d", errors='coerce')
                        
                        # Βρίσκουμε τις εξετάσεις (ότι δεν είναι ημερομηνία και δεν περιέχει "φυσ. τιμές")
                        test_cols = []
                        for col in df.columns:
                            c_str = str(col).lower()
                            if col != date_col and "φυσ" not in c_str:
                                test_cols.append(col)
                        
                        if test_cols:
                            selected_test = st.selectbox(f"Επίλεξε εξέταση ({sheet}):", test_cols)
                            
                            if selected_test:
                                # Βρίσκουμε αν υπάρχει στήλη φυσιολογικών τιμών ΔΙΠΛΑ στην εξέταση
                                loc = df.columns.get_loc(selected_test)
                                potential_range_col = df.columns[loc+1] if loc+1 < len(df.columns) else None
                                
                                # Ελέγχουμε αν η διπλανή στήλη όντως περιέχει "Φυσ" ή "Range" στον τίτλο της
                                # (για να μην πάρουμε κατά λάθος την επόμενη εξέταση ως όριο)
                                range_col = None
                                if potential_range_col and ("φυσ" in str(potential_range_col).lower() or "range" in str(potential_range_col).lower()):
                                    range_col = potential_range_col
                                
                                create_chart(df, date_col, selected_test, range_col)
                        else:
                            st.warning("Δεν βρέθηκαν στήλες εξετάσεων.")
                    else:
                        st.error("Δεν βρέθηκε στήλη 'Ημερομηνία' σε αυτό το φύλλο.")
                else:
                    st.warning(f"⚠️ Δεν βρέθηκε η λέξη 'Ημερομηνία' στις πρώτες 20 γραμμές του φύλλου '{sheet}'.")
                    st.dataframe(df_preview.head()) # Δείξε τι διάβασε για βοήθεια

    except Exception as e:
        st.error(f"Υπήρξε πρόβλημα με το αρχείο: {e}")

else:
    st.info("👆 Ανέβασε το αρχείο Excel (με τα φύλλα) για να ξεκινήσουμε!")