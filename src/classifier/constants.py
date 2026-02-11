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
