from .engine import KnowledgeBase
import pandas as pd
from .constants import Criticita, CategoriaProblema
from .models import ClassificazioneRichiesta

class ClassifierEngine:
    def __init__(self, kb_path: str = './config/knowledge_base.yaml'):
        self.kb = KnowledgeBase(kb_path)
    
    def classify(self, row: pd.Series) -> ClassificazioneRichiesta:
        # 1. Base classification using YAML rules
        result = self.kb.evaluate_rules(row)
        
        # 2. Extract standard fields
        id_richiesta = row['ID_RICHIESTA']
        stato = row['ID_SOTTOSTATO_RICHIESTA']
        descrizione = row['DESCR_SOTTOSTATO_RICHIESTA']
        
        # 3. Augment with state info from KB
        state_info = self.kb.get_state_info(stato)
        phase = state_info.get('phase', 'SCONOSCIUTO')
        
        # 4. Map result to our model
        return ClassificazioneRichiesta(
            id_richiesta=id_richiesta,
            stato_attuale=stato,
            descrizione_stato=descrizione,
            criticita=result['criticita'],
            categoria=result['categoria'],
            fase_flusso=phase,
            diagnosi=result['diagnosi'],
            suggerimento=result['suggerimento'],
            dettagli=result['dettagli']
        )
