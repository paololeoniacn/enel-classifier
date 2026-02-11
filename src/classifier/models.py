from dataclasses import dataclass
from typing import Dict
from .constants import Criticita, CategoriaProblema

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
    giorni_totali: float = 0.0 # Giorni totali dall'acquisizione
    tipo_lavoro: str = "" # Descrizione del tipo di lavoro
