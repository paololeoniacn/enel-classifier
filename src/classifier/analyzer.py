import pandas as pd
from datetime import datetime
from typing import Dict, List, Optional
from .models import ClassificationResult
from .wrapper import ClassifierEngine

# Global engine instance to avoid reloading KB for every row
# In a production app, this should be managed by dependency injection or a singleton
_engine = None

def get_engine():
    global _engine
    if _engine is None:
        _engine = ClassifierEngine()
    return _engine

def classifica_richiesta(row: pd.Series) -> ClassificationResult:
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
    
    import json
    
    # Initialize engine once
    engine = get_engine()
    
    for idx, row in df.iterrows():
        c = engine.classify(row)
        
        # Flatten findings
        diagnoses = [f.diagnosis for f in c.findings]
        suggestions = []
        for f in c.findings:
            if f.action:
                # Format action: "[MANUAL] type: target - Description"
                prefix = "[MANUAL] " if f.action.manual else "[AUTO] "
                # Simplify action type for UI
                type_clean = f.action.type.replace('_', ' ').title()
                tgt = f" -> {f.action.target}" if f.action.target else ""
                desc = f" ({f.action.description.strip()})" if f.action.description else ""
                suggestions.append(f"{prefix}{type_clean}{tgt}{desc}")
        
        # Format details as simplified JSON for readability
        details_list = []
        for f in c.findings:
            details_list.append({
                "rule": f.rule_id,
                "severity": f.severity.name,
                "diagnosis": f.diagnosis,
                "action": f.action.type if f.action else None
            })
        
        classificazioni.append({
            'ID_RICHIESTA': c.id_richiesta,
            'STATO': c.state,
            'DESCRIZIONE_STATO': c.description,
            'CRITICITA': c.severity.name,
            # Merge Phase into Category if Category is generic/empty, to avoid redundancy
            'CATEGORIA': c.category.value if (hasattr(c.category, 'value') and c.category.value != "NESSUNO") else c.phase,
            # 'FASE_FLUSSO': c.phase, # Removed as redundant
            'DIAGNOSI': " | ".join(diagnoses),
            'SUGGERIMENTO': " | ".join(suggestions),
            'DETTAGLI': json.dumps(details_list, ensure_ascii=False),
            'GIORNI_TOTALI': round(c.giorni_totali, 1) if c.giorni_totali is not None else None,
            'TIPO_LAVORO': c.tipo_lavoro
        })
    
    return pd.DataFrame(classificazioni)
