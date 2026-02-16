# Analisi: Persistenza Storica per Delta Analysis

Per implementare la funzionalità di **"Memoria Storica" (Pivot 2)**, dobbiamo scegliere tra un DB locale (SQLite) e semplici file JSON. 
Ecco un'analisi comparativa orientata alla scalabilità e alle future implementazioni AMS (Alerting, Trend Analysis, Muting).

## Opzione A: File JSON (`history_YYYYMMDD.json`)
Semplice: Ogni run salva un file. La Delta Analysis legge `ieri.json` e confronta con `oggi.json`.

*   **Pro:**
    *   Zero configurazione.
    *   Facile da ispezionare manualmente.
    *   Portable (basta copiare la cartella).
*   **Contro:**
    *   **Lento** se lo storico cresce (leggere 30 file da 10MB per fare un grafico mensile diventa pesante).
    *   Difficile fare query complesse (es. "Tutti i ticket che sono stati CRITICAL almeno 3 volte nell'ultimo mese").
    *   Gestione concorrenza (se due utenti lanciano app, rischio corruzione file).

## Opzione B: SQLite (Database Locale) 🏆 **SCELTA CONSIGLIATA**
Un unico file `.db` che funge da archivio strutturato delle esecuzioni passate.

*   **Pro:**
    *   **Query SQL Potenti:**
        *   *Delta Istantaneo:* `SELECT * FROM runs WHERE id_richiesta = X AND run_date = TODAY` vs `YESTERDAY`
        *   *Trend:* `SELECT count(*) FROM runs GROUP BY date` (istantaneo anche su milioni di righe).
        *   *Muting:* Una tabella `whitelist` permette di escludere ID specifici con scadenze (`expire_at`).
    *   **Performance:** Indicizzato. Cercare un ticket tra 100k record è immediato.
    *   **Robustezza:** Transazioni ACID. Meno rischio di corruzione dati rispetto a JSON rw.
    *   **Futuro:** Facile migrare a PostgreSQL/Oracle "vero" se l'applicazione scala a livello Enterprise, mantenendo la stessa logica SQL.

## Schema Proposto (SQLite)

### Tabella: `runs`
Traccia ogni esecuzione dell'analisi (chi l'ha lanciata, quando, quanti record).
```sql
CREATE TABLE runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    total_records INTEGER,
    critical_count INTEGER
);
```

### Tabella: `classifications`
Lo storico vero e proprio.
```sql
CREATE TABLE classifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER,
    id_richiesta TEXT,
    stato TEXT,
    criticita TEXT,
    categoria TEXT,
    FOREIGN KEY(run_id) REFERENCES runs(run_id)
);
CREATE INDEX idx_req_date ON classifications(id_richiesta, run_id);
```

### Tabella: `whitelist` (Per Muting/Eccezioni)
Per gestire i falsi positivi (Pivot 4).
```sql
CREATE TABLE whitelist (
    id_richiesta TEXT PRIMARY KEY,
    reason TEXT,
    expires_at DATETIME,
    added_by TEXT
);
```

## Verdetto
**Vince SQLite.** 
Per un tool AMS che deve evolvere verso dashboard storiche, mute dei falsi positivi e analisi dei trend, il JSON diventa un collo di bottiglia troppo presto. SQLite offre la flessibilità di un DB vero con la semplicità di un file locale.
