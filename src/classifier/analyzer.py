import pandas as pd
from datetime import datetime
from typing import Dict, List, Optional
from .constants import Criticita, CategoriaProblema, FASE_FLUSSO, SOGLIE
from .models import ClassificazioneRichiesta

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
