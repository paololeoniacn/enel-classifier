# 🚀 Roadmap Miglioramenti per Operatività AMS

Per potenziare l'efficacia del **Sistema di Classificazione** nel contesto reale di un AMS (Application Management Service), sono stati identificati 4 pilastri strategici di miglioramento.

## 1. Azione Diretta (Click-to-Work)
Attualmente il sistema diagnostica il problema ma richiede frizione operativa per intervenire.

*   **Necessità:** Ridurre il tempo tra *diagnosi* e *apertura pratica*.
*   **Proposta Implementativa:**
    *   **Deep Linking:** Generare una colonna con link diretto al sistema di gestione (es. Siebel/Pega):
        `http://crm.internal/case?id={ID_RICHIESTA}`
    *   **Integrazione Contestuale:** Se l'errore è su SAP, linkare la transazione SAP GUI (se web-enabled) o fornire il comando esatto da copiare.

## 2. Memoria Storica & Delta Analysis
L'AMS lavora su flussi continui. Vedere ogni volta l'intero backlog statico crea "rumore".

*   **Necessità:** Identificare subito i *nuovi problemi* rispetto a ieri e i *problemi stagnanti*.
*   **Proposta Implementativa:**
    *   **Snapshot Giornaliero:** Salvare un hash dello stato precedente.
    *   **Indicatori Visivi:**
        *   🆕 **NEW:** Problema apparso nell'ultima run.
        *   🔥 **STUCK:** Problema persistente da >3 run (o >X giorni).
        *   ✅ **RESOLVED:** Scomparso rispetto alla run precedente.

## 3. Automazione "Ultimo Miglio" (Communication Helper)
Per le casistiche ricorrenti (es. "Attesa Cliente"), l'attività è puramente transazionale (inviare sollecito).

*   **Necessità:** Standardizzare e velocizzare le comunicazioni verso l'esterno.
*   **Proposta Implementativa:**
    *   **Template Generatori:** Per azioni tipo `solicit_customer`, generare nel JSON di dettaglio il testo precompilato:
        *   *Oggetto:* Sollecito Pratica {ID_RICHIESTA}
        *   *Corpo:* "Gentile cliente, la pratica è ferma in attesa di {DOC}..."
    *   **Mailto Links:** Bottone che apre il client di posta con destinatario e testo già pronti.

## 4. Gestione Falsi Positivi (Muting & Whitelisting)
Alcune pratiche sono "eccezioni note" (es. blocchi legali, test) che non devono sporcare le dashboard operative.

*   **Necessità:** Evitare la "cecità da allarme" causata da falsi positivi ricorrenti.
*   **Proposta Implementativa:**
    *   **Ack/Silenzia:** Permettere all'operatore di marcare un ID come "Visto, ignora per 7 giorni".
    *   **Whitelist YAML:** Sezione `exclusions` nel Knowledge Base per ignorare ID specifici o pattern noti di test.
