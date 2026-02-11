import pandas as pd
from datetime import datetime
from typing import Dict, List, Optional
from .models import ClassificazioneRichiesta
from .wrapper import ClassifierEngine

# Global engine instance to avoid reloading KB for every row
# In a production app, this should be managed by dependency injection or a singleton
_engine = None

def get_engine():
    global _engine
    if _engine is None:
        _engine = ClassifierEngine()
    return _engine

def classifica_richiesta(row: pd.Series) -> ClassificazioneRichiesta:
    """
    Classifica una singola richiesta utilizzando il ClassifierEngine basato su KB.
    """
    engine = get_engine()
    return engine.classify(row)

def analizza_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """
    Analizza un intero dataset e restituisce le classificazioni.
    """
    classificazioni = []
    
    # Initialize engine once
    engine = get_engine()
    
    for idx, row in df.iterrows():
        c = engine.classify(row)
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
            'DETTAGLI': str(c.dettagli) if c.dettagli else '',
            'GIORNI_TOTALI': round(c.giorni_totali, 1),
            'TIPO_LAVORO': c.tipo_lavoro
        })
    
    return pd.DataFrame(classificazioni)
