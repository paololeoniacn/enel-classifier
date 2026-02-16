from .engine import RuleEngine, ClassificationResult
import pandas as pd
from datetime import datetime

class ClassifierEngine:
    def __init__(self, kb_path: str = './config/knowledge_base.yaml'):
        self.engine = RuleEngine(kb_path)
    
    def classify(self, row: pd.Series) -> ClassificationResult:
        # 1. Deterministic Rule Evaluation
        result = self.engine.evaluate(row)
        
        # 2. Augment with calculated metadata (Data Extraction)
        # These are not "decisions", just computed properties for the UI
        
        # Calculate total days
        data_acq = row.get('DATA_ACQUISIZIONE')
        if pd.notna(data_acq):
            try:
                dt_acq = pd.to_datetime(data_acq)
                now = datetime.now()
                result.giorni_totali = (now - dt_acq).total_seconds() / 86400.0
            except:
                pass

        # Extract Work Type
        # Updated based on CSV inspection: DESCR_TIPO_RICH is the correct field
        for col in ['DESCR_TIPO_RICH', 'DESCR_TIPO_LAVORO', 'TIPO_PRESTAZIONE']:
            val = row.get(col)
            if pd.notna(val):
                result.tipo_lavoro = str(val)
                break

        return result
