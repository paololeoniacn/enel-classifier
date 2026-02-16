from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from enum import Enum
from .constants import Criticita, CategoriaProblema

@dataclass
class Action:
    type: str
    target: Optional[str] = None
    description: str = "" # Descrizione operativa (human readable)
    manual: bool = True
    payload: Dict[str, Any] = field(default_factory=dict)

@dataclass
class Finding:
    rule_id: str
    severity: Criticita
    diagnosis: str
    action: Optional[Action] = None

@dataclass
class ClassificationResult:
    """Risultato della classificazione deterministica"""
    id_richiesta: str
    state: str
    phase: str
    severity: Criticita
    category: CategoriaProblema
    findings: List[Finding] = field(default_factory=list)
    
    # Metadata calcolati (non da rule engine puro, ma utili per UI)
    giorni_totali: Optional[float] = None
    tipo_lavoro: str = ""
    description: str = "" # Descrizione stato
