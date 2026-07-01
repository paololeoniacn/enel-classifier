import streamlit as st
import pandas as pd
import os
import sys

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from classifier.analyzer import analizza_dataset, classifica_richiesta
from classifier.reporting import genera_report_sintetico
from database.oracle_client import extract_data
from database.history_manager import HistoryManager
import json
from datetime import datetime
import time # For spinner delay

st.set_page_config(layout="wide", page_title="Enel Classifier")

# --- CSS Styling ---
st.markdown("""
<style>
    /* Global Styles */
    .stApp {
        font-family: 'Inter', sans-serif;
    }
    
    /* Headers */
    h1, h2, h3 {
        color: #0d47a1; /* Enel Blueish */
        font-weight: 700;
    }
    
    /* Sidebar */
    .css-1d391kg {
       background-color: #e9ecef;
    }
    
    /* Buttons */
    .stButton>button {
        background-color: #0d47a1;
        color: white;
        border-radius: 5px;
        padding: 0.5rem 1rem;
        font-weight: 600;
        border: none;
        transition: background-color 0.3s ease;
    }
    .stButton>button:hover {
        background-color: #1565c0;
        color: white;
    }
    
    /* Dataframes */
    .stDataFrame {
        border-radius: 8px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        background-color: white;
    }
    
    /* Metric Cards */
    div[data-testid="stMetric"] {
        #background-color: #ffffff;
        padding: 15px;
        border-radius: 8px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        border-left: 5px solid #0d47a1;
    }
    
    /* Specific styling for critical items */
    .critical-alert {
        background-color: #ffebee;
        color: #c62828;
        padding: 10px;
        border-radius: 5px;
        border-left: 5px solid #c62828;
        margin-bottom: 10px;
    }

</style>
""", unsafe_allow_html=True)


def load_data(file_path):
    try:
        df = pd.read_csv(file_path)
        if 'ID_RICHIESTA' not in df.columns and len(df.columns) == 1:
            # Fallback for semicolon separator
            df = pd.read_csv(file_path, sep=';')
        return df
    except Exception:
        # Last resort try with semicolon
        return pd.read_csv(file_path, sep=';')

# --- Header ---
st.title("⚡️ Sistema di Classificazione Richieste")
st.markdown("---")

# --- Sidebar ---
input_dir = "data/input"
output_dir = "data/output"

# 1. Action Container (Reserved for DB Buttons)
db_action_container = st.sidebar.container()
st.sidebar.markdown("---")

# 2. Configuration & Scheduling Section
st.sidebar.header("⚙️ Configurazione & Schedulazione")

# A. Query Selection
config_dir = os.path.join(os.path.dirname(__file__), '..', 'config')
os.makedirs(config_dir, exist_ok=True)

query_files = [f for f in os.listdir(config_dir) if f.endswith('.json')]
query_map = {}

# Map Query Names to Filenames
for qf in query_files:
    try:
        with open(os.path.join(config_dir, qf), 'r') as f:
            data = json.load(f)
            name = data.get('name', qf.replace('.json', '').replace('_', ' ').title())
            query_map[name] = qf
    except:
        query_map[qf] = qf

selected_query_name = None
default_name = None

# Find default name for extraction_query.json
for name, filename in query_map.items():
    if filename == "extraction_query.json":
        default_name = name
        break

if query_map:
    query_names = list(query_map.keys())
    # Sort names
    query_names.sort()
    
    index = 0
    if default_name and default_name in query_names:
        index = query_names.index(default_name)
        
    selected_query_name = st.sidebar.selectbox("Query", query_names, index=index)
    selected_query_file = query_map[selected_query_name]
else:
    selected_query_file = "extraction_query.json"

config_path = os.path.join(config_dir, selected_query_file)

# B. Load Config
query_name = "Esegui Estrazione"
query_params_defaults = {}
default_interval = 0
default_auto_refresh = False

if os.path.exists(config_path):
    try:
        with open(config_path, 'r') as f:
            q_conf = json.load(f)
            query_name = q_conf.get('name', query_name)
            query_params_defaults = q_conf.get('query_params', {})
            default_interval = q_conf.get('refresh_interval_minutes', 0)
            default_auto_refresh = q_conf.get('auto_refresh_enabled', False)
    except:
        pass

# Helper function to persist configuration
def save_config(widget_key, json_key, section=None):
    try:
        new_value = st.session_state[widget_key]
        if os.path.exists(config_path):
            with open(config_path, 'r') as f:
                conf = json.load(f)
            
            if section:
                if section not in conf:
                    conf[section] = {}
                conf[section][json_key] = new_value
            else:
                conf[json_key] = new_value
            
            with open(config_path, 'w') as f:
                json.dump(conf, f, indent=4)
            # st.toast(f"Configurazione salvata: {json_key}={new_value}") 
    except Exception as e:
        st.error(f"Errore salvataggio config: {e}")

# C. Parameters Input
selected_params = {}
if query_params_defaults:
    with st.sidebar.expander("Parametri Query", expanded=False):
        for key, default_val in query_params_defaults.items():
            widget_key = f"param_{key}"
            
            # Ensure session state is synced with file on load if not modified yet?
            # Actually standard initialization:
            # We pass 'value' from JSON (default_val).
            # We set 'key'. Streamlit uses 'value' if key is new.
            # Only catch: "The widget with key ... was created with a default value..." warning if we are not careful.
            # But here we don't manually set session_state. So it's fine.
            
            if isinstance(default_val, int):
                selected_params[key] = st.number_input(
                    f"{key}", 
                    value=default_val, 
                    step=1,
                    key=widget_key,
                    on_change=save_config,
                    args=(widget_key, key, 'query_params')
                )
            else:
                selected_params[key] = st.text_input(
                    f"{key}", 
                    value=str(default_val),
                    key=widget_key,
                    on_change=save_config,
                    args=(widget_key, key, 'query_params')
                )

# D. Scheduler Input

schedule_interval = st.sidebar.number_input(
    "Intervallo (minuti)", 
    min_value=0, 
    value=default_interval, 
    step=1, 
    help="0 per disattivare.",
    key="refresh_interval_input",
    on_change=save_config,
    args=("refresh_interval_input", "refresh_interval_minutes", None)
)

# Helper function to persist auto-refresh state (Specific for toggle)
def update_auto_refresh_config():
    save_config("auto_refresh_state", "auto_refresh_enabled", None)


auto_refresh = st.sidebar.toggle(
    "Attiva Auto-Refresh", 
    value=default_auto_refresh, # This is used if key not in session state yet (first load)
    key="auto_refresh_state",
    on_change=update_auto_refresh_config
)
scheduler_placeholder = st.sidebar.empty()

# Draw Buttons for EACH Query found
selected_run_file = None      # Which file to run
selected_run_params = None    # which params to use
selected_run_name = None      # Name for UI

with db_action_container:
    st.header("🔌 Connessione DB")
    
    # Iterate all available queries
    for q_name_label, q_file_name in query_map.items():
        # Check if this query is the one currently "configured" in sidebar
        is_configured = (q_file_name == selected_query_file)
        
        # Button label
        btn_label = f"🚀 {q_name_label}"
        if is_configured:
            btn_label += " (Configurata)"
            
        if st.button(btn_label, key=f"btn_run_{q_file_name}", use_container_width=True):
            selected_run_file = q_file_name
            selected_run_name = q_name_label
            # If it's the configured one, use the Sidebar Params (which might be modified by user)
            if is_configured:
                selected_run_params = selected_params
            else:
                # Load defaults from the JSON file itself
                try:
                    with open(os.path.join(config_dir, q_file_name), 'r') as f:
                        q_data = json.load(f)
                        selected_run_params = q_data.get('query_params', {})
                except:
                    selected_run_params = {}

# 3. Data Input Section (Moved to Bottom)
st.sidebar.markdown("---")
st.sidebar.header("📂 Input Dati")
os.makedirs(input_dir, exist_ok=True)
os.makedirs(output_dir, exist_ok=True)

# File uploader
uploaded_file = st.sidebar.file_uploader("Carica un nuovo file CSV", type="csv")
if uploaded_file is not None:
    with open(os.path.join(input_dir, uploaded_file.name), "wb") as f:
        f.write(uploaded_file.getbuffer())
    st.sidebar.success(f"File {uploaded_file.name} caricato!")

# File Selector
input_files = sorted([f for f in os.listdir(input_dir) if f.endswith('.csv')], 
                     key=lambda x: os.path.getmtime(os.path.join(input_dir, x)), 
                     reverse=True)
selected_file = st.sidebar.selectbox("Seleziona file da analizzare", input_files, index=0 if input_files else None)

process_btn = st.sidebar.button("🚀 Avvia Classificazione", use_container_width=True)

# 4. Handle Execution (if button pressed)
if selected_run_file:
    # Use the identified file and params
    run_config_path = os.path.join(config_dir, selected_run_file)
    
    timestamp = datetime.now().strftime("%Y%m%d%H%M")
    # Sanitize name for filename
    safe_name = selected_run_name.replace(' ', '_').lower()
    new_filename = f"estrazione_{safe_name}_{timestamp}.csv"
    output_path = os.path.join(input_dir, new_filename)
    
    # Show info in MAIN area
    main_placeholder = st.empty()
    with main_placeholder.container():
        st.info(f"⏳ Esecuzione query: {selected_run_name}")
        with st.expander("Dettagli Query & Parametri", expanded=True):
            try:
                from database.oracle_client import load_query_from_json
                preview_params = selected_run_params.copy()
                max_r = int(preview_params.get('max_rows', 0))
                if max_r > 0:
                    preview_params['rownum_clause'] = f"AND ROWNUM <= {max_r}"
                else:
                    preview_params['rownum_clause'] = ""
                
                final_sql = load_query_from_json(run_config_path, preview_params)
                st.code(final_sql, language='sql')
            except Exception as e:
                st.error(f"Errore visualizzazione query: {e}")
    
    status_text = st.sidebar.empty()
    status_text.info(f"Connessione DB ({selected_run_name})...")
    
    try:
        elapsed = extract_data(run_config_path, output_path, params=selected_run_params)
        status_text.success(f"Estrazione completata in {elapsed:.1f}s!")
        main_placeholder.success(f"✅ Dati estratti con successo: {new_filename} ({elapsed:.1f}s)")
        time.sleep(2)
        # Force refresh to show new file
        st.session_state['auto_run'] = True
        st.rerun()
    except Exception as e:
        status_text.error(f"Errore: {e}")
        st.sidebar.error(f"Dettagli: {e}")
        main_placeholder.error(f"❌ Errore durante l'estrazione: {e}")



# --- Main Content ---
# Ensure selected_file is defined even if not in sidebar flow (init)
if 'selected_file' not in locals():
    selected_file = None

if selected_file and (process_btn or st.session_state.get('auto_run', False)):
    st.session_state['auto_run'] = False # Reset auto-run flag after triggering
    
    # 1. Load Data
    input_path = os.path.join(input_dir, selected_file)
    
    with st.spinner("Analisi in corso..."):
        try:
            # Load Data
            df = load_data(input_path)
            
            # Check columns
            required_columns = ['ID_RICHIESTA', 'ID_SOTTOSTATO_RICHIESTA', 'DESCR_SOTTOSTATO_RICHIESTA']
            missing_columns = [col for col in required_columns if col not in df.columns]
            
            if missing_columns:
                st.error(f"❌ Il file input manca delle colonne richieste: {', '.join(missing_columns)}")
            else:
                # Run Analysis
                df_classificato = analizza_dataset(df)

                # --- History Saving ---
                try:
                    hm = HistoryManager()
                    run_id = hm.save_run(df_classificato)
                    
                    # Delta Analysis (Simple toast for immediate feedback)
                    delta = hm.get_delta(run_id)
                    n_new = len(delta['new'])
                    n_res = len(delta['resolved'])
                    
                    msg = f"Run ID {run_id}: "
                    if n_new > 0: msg += f"🚨 {n_new} Nuovi "
                    if n_res > 0: msg += f"✅ {n_res} Risolti "
                    if n_new == 0 and n_res == 0: msg += "Nessuna variazione critica."
                    
                    st.toast(msg)
                except Exception as e:
                    st.error(f"Errore salvataggio storico: {e}")
                
                 # --- Dashboard ---
                
                # 1. Key Metrics
                col1, col2, col3, col4 = st.columns(4)
                
                n_totale = len(df_classificato)
                n_critical = len(df_classificato[df_classificato['CRITICITA'].isin(['CRITICAL', 'BLOCKED'])])
                n_warning = len(df_classificato[df_classificato['CRITICITA'] == 'WARNING'])
                n_ok = len(df_classificato[df_classificato['CRITICITA'].isin(['OK', 'INFO'])])
                
                
                col1.metric("Totale Richieste", n_totale)
                
                pct_critical = (n_critical / n_totale) * 100 if n_totale > 0 else 0
                col2.metric("Critiche/Bloccate", n_critical, delta=f"{pct_critical:.1f}% del tot", delta_color="inverse")
                
                pct_warning = (n_warning / n_totale) * 100 if n_totale > 0 else 0
                col3.metric("Warning", n_warning, delta=f"{pct_warning:.1f}% del tot", delta_color="inverse")
                
                # Check if GIORNI_TOTALI has meaningful data
                avg_days = df_classificato['GIORNI_TOTALI'].mean()
                col4.metric("Età Media (gg)", f"{avg_days:.1f}" if pd.notna(avg_days) else "N/A")
                
                st.markdown("### 📊 Risultati Analisi")
                
                # --- Tabs for Visualization ---
                critiche_df = df_classificato[df_classificato['CRITICITA'].isin(['CRITICAL', 'BLOCKED', 'WARNING'])]
                
                tab1, tab2, tab3 = st.tabs([
                    f"🔴 Criticità ({len(critiche_df)})", 
                    f"📋 Dati Completi ({len(df_classificato)})", 
                    "📈 Distribuzione"
                ])
                
                with tab1:
                    st.subheader("Richieste che richiedono attenzione")
                    
                    if not critiche_df.empty:
                         # Styling the dataframe
                        def highlight_crit(val):
                            color = 'red' if val in ['CRITICAL', 'BLOCKED'] else 'orange' if val == 'WARNING' else 'black'
                            return f'color: {color}; font-weight: bold'

                        st.dataframe(
                            critiche_df.style.map(highlight_crit, subset=['CRITICITA']).format({'GIORNI_TOTALI': '{:.1f}'}, na_rep=""), 
                            use_container_width=True,
                            hide_index=True
                        )
                    else:
                        st.success("Nessuna criticità relavata! 🎉")

                with tab2:
                    st.subheader("Dataset Classificato")
                    st.dataframe(
                        df_classificato, 
                        use_container_width=True,
                        column_config={
                            "GIORNI_TOTALI": st.column_config.NumberColumn(
                                "Giorni Totali",
                                help="Giorni trascorsi dall'acquisizione",
                                format="%.1f"
                            )
                        }
                    )
                    
                    # CSV Download
                    csv = df_classificato.to_csv(index=False).encode('utf-8')
                    st.download_button(
                        "📥 Scarica CSV Classificato",
                        csv,
                        f"processed_{selected_file}",
                        "text/csv",
                        key='download-csv'
                    )

                with tab3:
                    st.subheader("📊 Analisi Multidimensionale")
                    
                    col_p1, col_p2 = st.columns(2)
                    
                    # 1. Pivot Matrix: Category vs Severity
                    with col_p1:
                        st.markdown("##### 🔥 Matrice Criticità per Categoria")
                        pivot_cat = pd.pivot_table(
                            df_classificato, 
                            index='CATEGORIA', 
                            columns='CRITICITA', 
                            aggfunc='size', 
                            fill_value=0
                        )
                        # Reorder columns: Critical first
                        ordered_cols = [c for c in ['CRITICAL', 'BLOCKED', 'WARNING', 'INFO', 'OK'] if c in pivot_cat.columns]
                        pivot_cat = pivot_cat[ordered_cols]
                        
                        # Add Total Column
                        pivot_cat['Total'] = pivot_cat.sum(axis=1)
                        # Sort by Total desc
                        pivot_cat = pivot_cat.sort_values('Total', ascending=False).drop(columns='Total') # Remove Total for heatmap viz, or keep?
                        # Let's keep data clean for heatmap.
                        
                        st.dataframe(
                            pivot_cat.style.background_gradient(cmap='Reds', axis=None), 
                            use_container_width=True
                        )

                    # 2. Pivot Matrix: State vs Severity
                    with col_p2:
                        st.markdown("##### 📍 Top 10 Stati per Criticità")
                        pivot_state = pd.pivot_table(
                            df_classificato, 
                            index='DESCRIZIONE_STATO', 
                            columns='CRITICITA', 
                            aggfunc='size', 
                            fill_value=0
                        )
                        pivot_state = pivot_state[[c for c in ordered_cols if c in pivot_state.columns]]
                        
                        # Sort by Critical count if exists, else Total
                        sort_col = 'CRITICAL' if 'CRITICAL' in pivot_state.columns else pivot_state.columns[0]
                        pivot_state = pivot_state.sort_values(sort_col, ascending=False).head(10)
                        
                        st.dataframe(
                            pivot_state.style.background_gradient(cmap='YlOrRd', axis=None),
                            use_container_width=True
                        )

                    st.markdown("---")
                    
                    # 3. Drill Down by Work Type
                    if 'TIPO_LAVORO' in df_classificato.columns and df_classificato['TIPO_LAVORO'].nunique() > 1:
                        st.markdown("##### 🛠 Analisi per Tipo Lavoro")
                        # Split TIPO_LAVORO Analysis
                        pivot_work = pd.pivot_table(
                            df_classificato,
                            index='TIPO_LAVORO',
                            columns='CRITICITA',
                            aggfunc='size',
                            fill_value=0
                        )
                        pivot_work = pivot_work[[c for c in ordered_cols if c in pivot_work.columns]]
                        st.bar_chart(pivot_work, stack=True)
                    
                    # 4. Aging Buckets
                    st.markdown("##### ⏳ Distribuzione Età Pratiche (Giorni)")
                    # Create Buckets safely handling NAs
                    if 'GIORNI_TOTALI' in df_classificato.columns:
                        # Copy to avoid SettingWithCopy warning on slice
                        df_age = df_classificato.copy()
                        df_age['GIORNI_TOTALI'] = pd.to_numeric(df_age['GIORNI_TOTALI'], errors='coerce').fillna(0)
                        
                        df_age['Fascia Età'] = pd.cut(
                            df_age['GIORNI_TOTALI'], 
                            bins=[-1, 3, 7, 30, 9999], 
                            labels=['< 3gg', '3-7 gg', '7-30 gg', '> 30 gg']
                        )
                        
                        pivot_age = pd.pivot_table(
                            df_age, 
                            index='Fascia Età', 
                            columns='CRITICITA', 
                            aggfunc='size', 
                            fill_value=0
                        )
                        st.bar_chart(pivot_age)

                # Generate Text Report (hidden by default)
                with st.expander("Vedi Report Testuale Completo"):
                    report = genera_report_sintetico(df_classificato)
                
                # Save Output automatically
                output_filename = f"processed_{selected_file}"
                output_path = os.path.join(output_dir, output_filename)
                df_classificato.to_csv(output_path, index=False)
                st.toast(f"✅ Output salvato in {output_path}")
                
            # Reset auto_run
            st.session_state['auto_run'] = False

        except Exception as e:
            st.error(f"Errore durante l'analisi: {e}")
            st.exception(e)

elif not selected_file:
     st.info("👈 Carica o seleziona un file CSV dalla sidebar per iniziare.")

# --- Scheduler Execution Logic ---
if auto_refresh and schedule_interval > 0:
    # Initialize last run to 0 to force immediate execution on first toggle
    if 'last_auto_extract' not in st.session_state:
        st.session_state['last_auto_extract'] = 0
    
    # Calculate next run
    last_run = st.session_state['last_auto_extract']
    next_run = last_run + (schedule_interval * 60)
    now = time.time()
    
    if now >= next_run:
        # Time strictly passed, run immediately
        
        # --- Visual Feedback in Main Area (Like Manual Button) ---
        main_placeholder = st.empty()
        with main_placeholder.container():
            st.info(f"⏳ Esecuzione schedulata: {query_name}")
            with st.expander("Dettagli Query (Effettiva)", expanded=True):
                try:
                    from database.oracle_client import load_query_from_json
                    preview_params = selected_params.copy()
                    max_r = int(preview_params.get('max_rows', 0))
                    if max_r > 0:
                        preview_params['rownum_clause'] = f"AND ROWNUM <= {max_r}"
                    else:
                        preview_params['rownum_clause'] = ""
                    
                    final_sql = load_query_from_json(config_path, preview_params)
                    st.code(final_sql, language='sql')
                except Exception as e:
                    st.error(f"Errore visualizzazione query: {e}")

        # Update Sidebar status too
        scheduler_placeholder.info("⏳ Esecuzione in corso...")
        
        timestamp = datetime.now().strftime("%Y%m%d%H%M")
        new_filename = f"estrazione_{timestamp}.csv"
        output_path = os.path.join(input_dir, new_filename)
        
        try:
            elapsed = extract_data(config_path, output_path, params=selected_params)
            
            # Success Feedback
            msg = f"✅ Auto-Estrazione completata: {new_filename} ({elapsed:.1f}s)"
            st.toast(msg)
            main_placeholder.success(msg)
            
            st.session_state['last_auto_extract'] = time.time()
            st.session_state['auto_run'] = True # Trigger analysis on reload
            time.sleep(2) 
            st.rerun()
        except Exception as e:
            st.sidebar.error(f"Errore schedulazione: {e}")
            main_placeholder.error(f"❌ Errore schedulazione: {e}")
            time.sleep(60)
            st.rerun()
            
    else:
        # Client-side Countdown using Streamlit's HTML component
        seconds_left = int(next_run - now)
        next_run_str = datetime.fromtimestamp(next_run).strftime("%H:%M:%S")
        scheduler_placeholder.info(f"⏳ Prossimo run alle {next_run_str}")
        
        # Inject JS to reload page when time is up
        # Add a small buffer (e.g. 1s) to ensure server time has passed
        js_timeout = (seconds_left + 1) * 1000 
        
        if js_timeout > 0:
            import streamlit.components.v1 as components
            # Javascript to refresh page
            components.html(
                f"""
                <script>
                    var timeout = {js_timeout};
                    if (timeout > 0) {{
                        setTimeout(function() {{
                            window.parent.location.reload();
                        }}, timeout);
                    }}
                </script>
                """,
                height=0,
                width=0
            )

