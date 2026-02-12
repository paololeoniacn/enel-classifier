import streamlit as st
import pandas as pd
import os
import sys

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from classifier.analyzer import analizza_dataset, classifica_richiesta
from classifier.reporting import genera_report_sintetico
from database.oracle_client import extract_data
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
st.sidebar.header("📂 Input Dati")
input_dir = "data/input"
output_dir = "data/output"

# Ensure directories exist
os.makedirs(input_dir, exist_ok=True)
os.makedirs(output_dir, exist_ok=True)

# File uploader in sidebar might be better than just listing files
uploaded_file = st.sidebar.file_uploader("Carica un nuovo file CSV", type="csv")
if uploaded_file is not None:
    # Save uploaded file
    with open(os.path.join(input_dir, uploaded_file.name), "wb") as f:
        f.write(uploaded_file.getbuffer())
    st.sidebar.success(f"File {uploaded_file.name} caricato!")

# List files
input_files = [f for f in os.listdir(input_dir) if f.endswith('.csv')]
selected_file = st.sidebar.selectbox("Seleziona file da analizzare", input_files, index=0 if input_files else None)

process_btn = st.sidebar.button("🚀 Avvia Classificazione", use_container_width=True)

# 2. Add Oracle Button if Config Exists
config_path = os.path.join(os.path.dirname(__file__), '..', 'config', 'extraction_query.json')
query_name = "Esegui Estrazione"
if os.path.exists(config_path):
    try:
        with open(config_path, 'r') as f:
            q_conf = json.load(f)
            query_name = q_conf.get('name', query_name)
    except:
        pass

st.sidebar.markdown("---")
st.sidebar.header("🔌 Connessione DB")
extract_btn = st.sidebar.button(f"🔄 {query_name}", use_container_width=True)

if extract_btn:
    timestamp = datetime.now().strftime("%Y%m%d%H%M")
    new_filename = f"estrazione_{timestamp}.csv"
    output_path = os.path.join(input_dir, new_filename)
    
    # Show info in MAIN area
    main_placeholder = st.empty()
    with main_placeholder.container():
        st.info(f"⏳ Esecuzione query: {query_name}")
        with st.expander("Dettagli Query", expanded=True):
            # Load query to show preview
            try:
                with open(config_path, 'r') as f:
                    q_data = json.load(f)
                    st.code(q_data.get('query_sql', '')[:500] + "...", language='sql')
                    st.caption(q_data.get('description', ''))
            except:
                pass
    
    status_text = st.sidebar.empty()
    status_text.info("Connessione al DB in corso...")
    
    try:
        extract_data(config_path, output_path)
        status_text.success("Estrazione completata!")
        main_placeholder.success(f"✅ Dati estratti con successo: {new_filename}")
        time.sleep(2) # Give time to read
        st.session_state['auto_run'] = True
        st.rerun() # Refresh to show new file in list
    except Exception as e:
        status_text.error(f"Errore: {e}")
        st.sidebar.error(f"Dettagli: {e}")
        main_placeholder.error(f"❌ Errore durante l'estrazione: {e}")

# --- Main Content ---

if selected_file and (process_btn or st.session_state.get('auto_run', False)):
    # Reset auto_run immediately so it doesn't loop forever if we change files manually later, 
    # but we need it to persist for THIS run.
    # Actually, st.rerun() re-executes the script. If I set auto_run=True, it will run this block on the next pass.
    # I should probably clear it after use? Or just let it stick until another action?
    # Let's clear it at the end of the analysis block.
    file_path = os.path.join(input_dir, selected_file)
    
    with st.spinner("Analisi in corso..."):
        try:
            # Load Data
            df = load_data(file_path)
            
            # Check columns
            required_columns = ['ID_RICHIESTA', 'ID_SOTTOSTATO_RICHIESTA', 'DESCR_SOTTOSTATO_RICHIESTA']
            missing_columns = [col for col in required_columns if col not in df.columns]
            
            if missing_columns:
                st.error(f"❌ Il file input manca delle colonne richieste: {', '.join(missing_columns)}")
            else:
                # Run Analysis
                df_classificato = analizza_dataset(df)
                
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
                
                # 2. Tabs for detailed view
                tab1, tab2, tab3 = st.tabs(["🔴 Criticità", "📋 Dati Completi", "📈 Distribuzione"])
                
                with tab1:
                    st.subheader("Richieste che richiedono attenzione")
                    critiche = df_classificato[df_classificato['CRITICITA'].isin(['CRITICAL', 'BLOCKED', 'WARNING'])]
                    
                    if not critiche.empty:
                         # Styling the dataframe
                        def highlight_crit(val):
                            color = 'red' if val in ['CRITICAL', 'BLOCKED'] else 'orange' if val == 'WARNING' else 'black'
                            return f'color: {color}; font-weight: bold'

                        st.dataframe(
                            critiche[['ID_RICHIESTA', 'TIPO_LAVORO', 'GIORNI_TOTALI', 'CRITICITA', 'CATEGORIA', 'DIAGNOSI', 'SUGGERIMENTO']]
                            .style.map(highlight_crit, subset=['CRITICITA'])
                            .format({'GIORNI_TOTALI': "{:.1f}"}),
                            use_container_width=True
                        )
                    else:
                        st.success("Nessuna criticità rilevata!")

                with tab2:
                    st.subheader("Dataset Classificato")
                    st.dataframe(df_classificato, use_container_width=True)
                    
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
                    col_chart1, col_chart2 = st.columns(2)
                    
                    with col_chart1:
                        st.subheader("Per Criticità")
                        st.bar_chart(df_classificato['CRITICITA'].value_counts())
                        
                    with col_chart2:
                        st.subheader("Per Categoria")
                        st.bar_chart(df_classificato['CATEGORIA'].value_counts())

                # Generate Text Report (hidden by default)
                with st.expander("Vedi Report Testuale Completo"):
                    report = genera_report_sintetico(df_classificato)
                    st.text(report)
                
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
