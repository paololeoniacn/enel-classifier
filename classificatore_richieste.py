"""
CLASSIFICATORE RICHIESTE - Sistema di Analisi Flusso Preventivi/Richieste

Questo modulo analizza i dati estratti dalla query di monitoraggio e classifica
ogni richiesta in base alla sua situazione attuale nel flusso di lavorazione.

FLUSSO STANDARD:
1. Acquisizione richiesta
2. Apertura prestazione (INL.015)
3. Gestione appuntamento (INL.320 -> INL.321 -> INL.322)
4. Pubblicazione RSP SMILE
5. ACK BEAT + WESITPRE
6. Area Tecnica (INL.070)
7. SAP R3 (richiesta + closure)
8. Esito BEAT + WPPVALPC
9. Validazione Area Tecnica (INL.051)
10. Preventivo commerciale (INL.072) -> Approvato (INL.071) -> Pubblicato (INL.074)
11. Prestazione chiusa (INL.054)
12. Attesa accettazione (INL.052)
13. Preventivo accettato (INL.010)
14. Fine gestione (INL.043) -> Evasa (EVA.001)
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum


class Criticita(Enum):
    """Livelli di criticità della situazione"""
    OK = 0          # Tutto normale
    INFO = 1        # Informativo, nessuna azione richiesta
    WARNING = 2     # Attenzione, potenziale problema
    CRITICAL = 3    # Critico, richiede intervento
    BLOCKED = 4     # Bloccato, intervento urgente


class CategoriaProblema(Enum):
    """Categorie di problemi identificabili"""
    NESSUNO = "OK"
    ATTESA_CLIENTE = "ATTESA_CLIENTE"
    ATTESA_SAP = "ATTESA_SAP"
    ATTESA_BEAT = "ATTESA_BEAT"
    ATTESA_BPM = "ATTESA_BPM"
    LAVORAZIONE_TECNICA = "LAVORAZIONE_TECNICA"
    ERRORE_SISTEMA = "ERRORE_SISTEMA"
    STEP_SALTATO = "STEP_SALTATO"
    DELTA_ANOMALO = "DELTA_ANOMALO"
    TIMEOUT = "TIMEOUT"


@dataclass
class ClassificazioneRichiesta:
    """Risultato della classificazione di una singola richiesta"""
    id_richiesta: int
    stato_attuale: str
    descrizione_stato: str
    criticita: Criticita
    categoria: CategoriaProblema
    fase_flusso: str
    diagnosi: str
    suggerimento: str
    dettagli: Dict


# Mappatura stati -> fase del flusso
FASE_FLUSSO = {
    'INL.015': 'APERTURA',
    'INL.320': 'GESTIONE_APPUNTAMENTO',
    'INL.321': 'ATTESA_CONFERMA_APPUNTAMENTO',
    'INL.322': 'APPUNTAMENTO_CONFERMATO',
    'INL.070': 'AREA_TECNICA',
    'INL.051': 'VALIDAZIONE_TECNICA',
    'INL.072': 'PREVENTIVO_COMMERCIALE',
    'INL.071': 'PREVENTIVO_APPROVATO',
    'INL.074': 'PREVENTIVO_PUBBLICATO',
    'INL.054': 'PRESTAZIONE_CHIUSA',
    'INL.052': 'ATTESA_ACCETTAZIONE',
    'INL.010': 'PREVENTIVO_ACCETTATO',
    'INL.043': 'FINE_GESTIONE',
    'INL.108': 'ATTESA_CONSUNTIVAZIONE',
    'INL.116': 'FATTURAZIONE_MELT',
    'INL.009': 'IN_LAVORAZIONE',
    'INL.028': 'ERRORE_ANNULLAMENTO',
    'INL.026': 'ERRORE_CHIUSURA_SGQ',
    'INL.040': 'INIZIO_GESTIONE_ISTANZA',
    'INL.046': 'FINE_GESTIONE_LAVORI',
    'INL.110': 'ERRORE_NOTIFICA',
    'INL.112': 'ERRORE_FATTURAZIONE',
    'INL.154': 'ERRORE_XML',
    'INL.166': 'ATTESA_DOCUMENTI',
    'INL.280': 'NOTIFICA_SGQ_OK',
    'INL.381': 'RINUNCIA_POTENZA',
    'INL.610': 'ATTESA_FATTURA_STORNO',
    'EVA.001': 'COMPLETATA',
    'EVA.045': 'AGG_ANAGRAFICA_INIZIO',
    'EVA.046': 'AGG_ANAGRAFICA_FINE',
    'EVA.109': 'NOTIFICA_OK',
    'EVA.110': 'ERRORE_NOTIFICA',
    'EVA.111': 'ERRORE_CONSUNTIVAZIONE_MELT',
    'EVA.115': 'CONSUNTIVAZIONE_MELT',
    'EVA.116': 'FATTURAZIONE_MELT',
    'EVA.118': 'ERRORE_XML_NOTIFICA',
}

# Soglie temporali (in secondi)
SOGLIE = {
    'SAP_WARNING': 86400,      # 1 giorno
    'SAP_CRITICAL': 259200,    # 3 giorni
    'BEAT_WARNING': 3600,      # 1 ora
    'BEAT_CRITICAL': 86400,    # 1 giorno
    'BPM_WARNING': 1800,       # 30 minuti
    'BPM_CRITICAL': 7200,      # 2 ore
    'AREA_TECN_WARNING': 172800,   # 2 giorni
    'AREA_TECN_CRITICAL': 604800,  # 7 giorni
    'ATTESA_CLIENTE_WARNING': 604800,   # 7 giorni
    'ATTESA_CLIENTE_CRITICAL': 1209600, # 14 giorni
}


def classifica_richiesta(row: pd.Series) -> ClassificazioneRichiesta:
    """
    Classifica una singola richiesta in base ai suoi dati.
    
    Args:
        row: Una riga del DataFrame con tutti i campi della query
        
    Returns:
        ClassificazioneRichiesta con diagnosi completa
    """
    
    id_richiesta = row['ID_RICHIESTA']
    stato = row['ID_SOTTOSTATO_RICHIESTA']
    descrizione = row['DESCR_SOTTOSTATO_RICHIESTA']
    
    # Inizializzo valori di default
    criticita = Criticita.OK
    categoria = CategoriaProblema.NESSUNO
    diagnosi = ""
    suggerimento = ""
    dettagli = {}
    
    fase = FASE_FLUSSO.get(stato, 'SCONOSCIUTO')
    
    # =====================================================
    # REGOLE DI CLASSIFICAZIONE
    # =====================================================
    
    # CASO 1: Richiesta completata con successo
    if stato == 'EVA.001':
        criticita = Criticita.OK
        categoria = CategoriaProblema.NESSUNO
        diagnosi = "Richiesta evasa correttamente"
        suggerimento = "Nessuna azione richiesta"
    
    # CASO 2: In attesa accettazione cliente
    elif stato == 'INL.052':
        criticita = Criticita.INFO
        categoria = CategoriaProblema.ATTESA_CLIENTE
        diagnosi = "Preventivo inviato, in attesa che il cliente accetti"
        suggerimento = "Monitorare. Se supera 14 giorni, contattare cliente"
        
        # Calcolo tempo in attesa
        if pd.notna(row.get('DATA_ATTESA_ACC')):
            try:
                data_attesa = pd.to_datetime(row['DATA_ATTESA_ACC'])
                giorni_attesa = (datetime.now() - data_attesa).days
                dettagli['giorni_in_attesa'] = giorni_attesa
                if giorni_attesa > 14:
                    criticita = Criticita.WARNING
                    diagnosi = f"Cliente non risponde da {giorni_attesa} giorni"
                    suggerimento = "Sollecitare il cliente"
                elif giorni_attesa > 7:
                    criticita = Criticita.INFO
            except:
                pass
    
    # CASO 3: In carico area tecnica
    elif stato == 'INL.070':
        criticita = Criticita.INFO
        categoria = CategoriaProblema.LAVORAZIONE_TECNICA
        diagnosi = "Richiesta in lavorazione presso area tecnica"
        suggerimento = "Verificare avanzamento con team tecnico"
        
        # Verifica tempo in area tecnica
        delta = row.get('DELTA_AREA_TECN')
        if pd.notna(delta):
            dettagli['secondi_in_area_tecnica'] = delta
            if delta > SOGLIE['AREA_TECN_CRITICAL']:
                criticita = Criticita.WARNING
                diagnosi = f"In area tecnica da oltre {delta/86400:.1f} giorni"
                suggerimento = "Verificare se ci sono blocchi o necessità di supporto"
    
    # CASO 4: Attesa consuntivazione SMILE (INL.108)
    elif stato == 'INL.108':
        categoria = CategoriaProblema.ATTESA_SAP
        
        # Verifica se SAP ha risposto
        if pd.isna(row.get('DATA_CLOSURE_SAP_R3')) and pd.notna(row.get('DATA_RIC_SAP_R3')):
            criticita = Criticita.WARNING
            diagnosi = "In attesa risposta da SAP R3"
            suggerimento = "Verificare stato richiesta su SAP"
            
            delta_sap = row.get('DELTA_RIC_SAP_R3')
            if pd.notna(delta_sap):
                dettagli['secondi_attesa_sap'] = delta_sap
                if delta_sap > SOGLIE['SAP_CRITICAL']:
                    criticita = Criticita.CRITICAL
                    diagnosi = f"SAP non risponde da {delta_sap/86400:.1f} giorni"
                    suggerimento = "URGENTE: Verificare problema su SAP R3"
        else:
            criticita = Criticita.INFO
            diagnosi = "In attesa consuntivazione da SMILE"
            suggerimento = "Processo in corso, monitorare"
    
    # CASO 5: Errori di sistema
    elif stato in ['INL.026', 'INL.028', 'INL.110', 'INL.112', 'INL.154', 
                   'EVA.110', 'EVA.111', 'EVA.118']:
        criticita = Criticita.CRITICAL
        categoria = CategoriaProblema.ERRORE_SISTEMA
        diagnosi = f"ERRORE: {descrizione}"
        suggerimento = "Richiede intervento tecnico per sblocco"
        dettagli['tipo_errore'] = stato
    
    # CASO 6: Validazione area tecnica
    elif stato == 'INL.051':
        criticita = Criticita.INFO
        categoria = CategoriaProblema.LAVORAZIONE_TECNICA
        diagnosi = "Preventivo valorizzato, in validazione tecnica"
        suggerimento = "Attendere completamento validazione"
    
    # CASO 7: In attesa conferma appuntamento
    elif stato == 'INL.321':
        criticita = Criticita.INFO
        categoria = CategoriaProblema.ATTESA_CLIENTE
        diagnosi = "In attesa conferma appuntamento dal cliente"
        suggerimento = "Monitorare risposta cliente"
    
    # CASO 8: Processi di fatturazione
    elif stato in ['INL.116', 'EVA.115', 'EVA.116']:
        criticita = Criticita.INFO
        categoria = CategoriaProblema.NESSUNO
        diagnosi = "Processo di fatturazione/consuntivazione in corso"
        suggerimento = "Processo automatico, monitorare"
    
    # CASO 9: Preventivo in approvazione
    elif stato in ['INL.071', 'INL.072']:
        criticita = Criticita.INFO
        categoria = CategoriaProblema.LAVORAZIONE_TECNICA
        diagnosi = "Preventivo in fase di approvazione"
        suggerimento = "Verificare con responsabile approvazione"
    
    # CASO 10: Stati vari di lavorazione
    elif stato in ['INL.009', 'INL.040', 'INL.046']:
        criticita = Criticita.INFO
        categoria = CategoriaProblema.NESSUNO
        diagnosi = "Richiesta in lavorazione"
        suggerimento = "Processo in corso"
    
    # CASO DEFAULT
    else:
        criticita = Criticita.INFO
        categoria = CategoriaProblema.NESSUNO
        diagnosi = f"Stato: {descrizione}"
        suggerimento = "Verificare manualmente lo stato"
    
    # =====================================================
    # CONTROLLI AGGIUNTIVI (anomalie delta)
    # =====================================================
    
    # Controllo delta negativi (anomalia temporale)
    delta_cols = [c for c in row.index if c.startswith('DELTA_')]
    for col in delta_cols:
        val = row.get(col)
        if pd.notna(val) and val < 0:
            if criticita.value < Criticita.WARNING.value:
                criticita = Criticita.WARNING
            categoria = CategoriaProblema.DELTA_ANOMALO
            diagnosi += f" | ANOMALIA: {col} negativo ({val}s)"
            dettagli[f'anomalia_{col}'] = val
    
    # Controllo blocco su BEAT
    if pd.notna(row.get('DATA_PUB_RSP_SMILE')) and pd.isna(row.get('DATA_ACK_BEAT')):
        if criticita.value < Criticita.WARNING.value:
            criticita = Criticita.WARNING
        categoria = CategoriaProblema.ATTESA_BEAT
        diagnosi = "ATTENZIONE: Pubblicato su SMILE ma BEAT non ha risposto"
        suggerimento = "Verificare integrazione BEAT"
    
    # Controllo blocco su BPM
    if pd.notna(row.get('DATA_ACK_WESITPRE')) and pd.isna(row.get('DATA_BPM_WESITPRE')):
        delta_bpm = row.get('DELTA_BPM_WESITPRE')
        if pd.notna(delta_bpm) and delta_bpm > SOGLIE['BPM_CRITICAL']:
            criticita = Criticita.WARNING
            categoria = CategoriaProblema.ATTESA_BPM
            diagnosi = f"BPM WESITPRE non risponde da {delta_bpm}s"
            suggerimento = "Verificare processo BPM"
    
    return ClassificazioneRichiesta(
        id_richiesta=id_richiesta,
        stato_attuale=stato,
        descrizione_stato=descrizione,
        criticita=criticita,
        categoria=categoria,
        fase_flusso=fase,
        diagnosi=diagnosi,
        suggerimento=suggerimento,
        dettagli=dettagli
    )


def analizza_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """
    Analizza un intero dataset e restituisce le classificazioni.
    
    Args:
        df: DataFrame con i dati della query
        
    Returns:
        DataFrame con le classificazioni aggiunte
    """
    
    classificazioni = []
    
    for idx, row in df.iterrows():
        c = classifica_richiesta(row)
        classificazioni.append({
            'ID_RICHIESTA': c.id_richiesta,
            'STATO': c.stato_attuale,
            'DESCRIZIONE_STATO': c.descrizione_stato,
            'CRITICITA': c.criticita.name,
            'CRITICITA_LIVELLO': c.criticita.value,
            'CATEGORIA': c.categoria.value,
            'FASE_FLUSSO': c.fase_flusso,
            'DIAGNOSI': c.diagnosi,
            'SUGGERIMENTO': c.suggerimento,
            'DETTAGLI': str(c.dettagli) if c.dettagli else ''
        })
    
    return pd.DataFrame(classificazioni)


def genera_report_sintetico(df_classificato: pd.DataFrame) -> str:
    """
    Genera un report sintetico delle classificazioni.
    """
    
    report = []
    report.append("=" * 60)
    report.append("REPORT CLASSIFICAZIONE RICHIESTE")
    report.append("=" * 60)
    report.append(f"\nTotale richieste analizzate: {len(df_classificato)}")
    
    report.append("\n--- DISTRIBUZIONE PER CRITICITA ---")
    for crit in ['BLOCKED', 'CRITICAL', 'WARNING', 'INFO', 'OK']:
        count = len(df_classificato[df_classificato['CRITICITA'] == crit])
        if count > 0:
            report.append(f"  {crit}: {count}")
    
    report.append("\n--- DISTRIBUZIONE PER CATEGORIA ---")
    for cat, count in df_classificato['CATEGORIA'].value_counts().items():
        report.append(f"  {cat}: {count}")
    
    report.append("\n--- RICHIESTE CRITICHE (da gestire) ---")
    critiche = df_classificato[df_classificato['CRITICITA'].isin(['CRITICAL', 'BLOCKED'])]
    if len(critiche) > 0:
        for _, row in critiche.head(10).iterrows():
            report.append(f"  ID {row['ID_RICHIESTA']}: {row['DIAGNOSI']}")
    else:
        report.append("  Nessuna richiesta critica")
    
    report.append("\n" + "=" * 60)
    
    return "\n".join(report)


# =====================================================
# MAIN - Esempio di utilizzo
# =====================================================

if __name__ == "__main__":
    # Carica dati
    df = pd.read_csv('/mnt/user-data/uploads/30gg_202602031105.csv')
    
    print("Analisi in corso...")
    
    # Classifica
    df_classificato = analizza_dataset(df)
    
    # Report
    print(genera_report_sintetico(df_classificato))
    
    # Salva risultato
    output_path = '/mnt/user-data/outputs/classificazione_richieste.csv'
    df_classificato.to_csv(output_path, index=False)
    print(f"\nClassificazione salvata in: {output_path}")
