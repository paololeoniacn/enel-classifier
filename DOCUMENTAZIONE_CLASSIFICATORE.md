# Sistema di Classificazione Richieste

## Panoramica

Questo sistema analizza i dati estratti dalla query di monitoraggio del flusso richieste/preventivi e classifica automaticamente ogni richiesta in base alla sua situazione attuale.

---

## Classificazioni

### Livelli di Criticità

| Livello | Valore | Significato |
|---------|--------|-------------|
| **OK** | 0 | Tutto normale, nessuna azione |
| **INFO** | 1 | Informativo, processo in corso |
| **WARNING** | 2 | Attenzione, potenziale problema |
| **CRITICAL** | 3 | Critico, richiede intervento |
| **BLOCKED** | 4 | Bloccato, intervento urgente |

### Categorie di Problema

| Categoria | Descrizione |
|-----------|-------------|
| `OK` | Nessun problema |
| `ATTESA_CLIENTE` | In attesa risposta/accettazione cliente |
| `ATTESA_SAP` | In attesa risposta da SAP R3 |
| `ATTESA_BEAT` | In attesa ACK da BEAT |
| `ATTESA_BPM` | In attesa sblocco BPM |
| `LAVORAZIONE_TECNICA` | In lavorazione area tecnica |
| `ERRORE_SISTEMA` | Errore su un sistema (SGQ, MELT, notifica) |
| `STEP_SALTATO` | Anomalia nel flusso (step mancante) |
| `DELTA_ANOMALO` | Delta temporale negativo o anomalo |
| `TIMEOUT` | Superata soglia temporale |

---

## Regole di Classificazione

### 1. Richiesta Completata (EVA.001)
- **Criticità:** OK
- **Diagnosi:** Richiesta evasa correttamente
- **Azione:** Nessuna

### 2. In Attesa Accettazione (INL.052)
- **Criticità:** INFO → WARNING (dopo 14 giorni)
- **Diagnosi:** Preventivo inviato, attesa cliente
- **Azione:** Se > 14 giorni → sollecitare cliente

### 3. Area Tecnica (INL.070)
- **Criticità:** INFO → WARNING (dopo 7 giorni)
- **Diagnosi:** In lavorazione presso area tecnica
- **Azione:** Verificare avanzamento

### 4. Attesa Consuntivazione (INL.108)
- **Criticità:** INFO → WARNING → CRITICAL
- **Diagnosi:** Attesa risposta SAP o SMILE
- **Azione:** Se SAP non risponde > 3 giorni → verificare urgentemente

### 5. Errori Sistema
Stati: `INL.026`, `INL.028`, `INL.110`, `INL.112`, `INL.154`, `EVA.110`, `EVA.111`, `EVA.118`
- **Criticità:** CRITICAL
- **Diagnosi:** Errore specifico del sistema
- **Azione:** Intervento tecnico per sblocco

### 6. Controlli Aggiuntivi
- **Delta negativi:** Segnalati come DELTA_ANOMALO
- **Blocco BEAT:** Se PUB ma no ACK → WARNING
- **Blocco BPM:** Se ACK ma BPM non risponde → WARNING

---

## Soglie Temporali

| Sistema | WARNING | CRITICAL |
|---------|---------|----------|
| SAP | 1 giorno | 3 giorni |
| BEAT | 1 ora | 1 giorno |
| BPM | 30 minuti | 2 ore |
| Area Tecnica | 2 giorni | 7 giorni |
| Attesa Cliente | 7 giorni | 14 giorni |

---

## Flusso Standard di una Richiesta

```
1. DATA_ACQUISIZIONE      → Richiesta acquisita
2. DATA_INIT_GEST_COST    → Inizio gestione
3. DATA_APERT_PREST       → Apertura prestazione SGQ (INL.015)
4. DATA_INIZ_GEST_APP     → Inizio gestione appuntamento (INL.320)
5. DATA_ATTES_CONF_APP    → Attesa conferma appuntamento (INL.321)
6. DATA_FINE_GEST_APP     → Fine gestione appuntamento (INL.322)
7. DATA_PUB_RSP_SMILE     → Pubblicazione su SMILE
8. DATA_ACK_BEAT          → ACK da BEAT
9. DATA_ACK_WESITPRE      → ACK evento WESITPRE
10. DATA_BPM_WESITPRE     → Sblocco BPM WESITPRE
11. DATA_AREA_TECN        → Inizio area tecnica (INL.070)
12. DATA_RIC_SAP_R3       → Richiesta a SAP R3
13. DATA_CLOSURE_SAP_R3   → Risposta SAP R3
14. DATA_ESITO_BEAT       → Esito da BEAT
15. DATA_ACK_WPPVALPC_MIN → ACK WPPVALPC
16. DATA_BPM_WPPVALPC     → Sblocco BPM WPPVALPC
17. DATA_VAL_AREA_TECN    → Validazione area tecnica (INL.051)
18. DATA_PREV_COMM_VAL    → Preventivo commerciale (INL.072)
19. DATA_PREV_APPROV      → Approvazione preventivo (INL.071)
20. DATA_PREV_PUBBL       → Pubblicazione preventivo (INL.074)
21. DATA_PREST_CHIUS      → Chiusura prestazione (INL.054)
22. DATA_ATTESA_ACC       → Attesa accettazione (INL.052)
23. DATA_PREV_ACCETT      → Preventivo accettato (INL.010)
24. DATA_FINE_GEST_COST   → Fine gestione (INL.043)
25. → EVA.001             → Evasa con successo
```

---

## Output del Classificatore

Il classificatore produce un CSV con le seguenti colonne:

| Colonna | Descrizione |
|---------|-------------|
| `ID_RICHIESTA` | ID della richiesta |
| `STATO` | Sottostato attuale |
| `DESCRIZIONE_STATO` | Descrizione testuale dello stato |
| `CRITICITA` | Livello (OK, INFO, WARNING, CRITICAL, BLOCKED) |
| `CRITICITA_LIVELLO` | Valore numerico (0-4) |
| `CATEGORIA` | Categoria del problema |
| `FASE_FLUSSO` | Fase nel flusso standard |
| `DIAGNOSI` | Descrizione del problema |
| `SUGGERIMENTO` | Azione consigliata |
| `DETTAGLI` | Informazioni aggiuntive (JSON) |

---

## Utilizzo

```python
from classificatore_richieste import analizza_dataset, genera_report_sintetico
import pandas as pd

# Carica i dati dalla query
df = pd.read_csv('dati_query.csv')

# Classifica
df_classificato = analizza_dataset(df)

# Stampa report
print(genera_report_sintetico(df_classificato))

# Filtra solo le critiche
critiche = df_classificato[df_classificato['CRITICITA'] == 'CRITICAL']
```

---

## Estensioni Future

1. **Notifiche automatiche** per richieste CRITICAL
2. **Dashboard real-time** con grafici
3. **Machine Learning** per predire blocchi
4. **Integrazione API** per monitoraggio continuo
