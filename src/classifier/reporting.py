import pandas as pd
from typing import List

def genera_report_sintetico(df_classificato: pd.DataFrame) -> str:
    """
    Genera un report sintetico delle classificazioni.
    """
    
    report = []
    report.append("=" * 60)
    report.append("REPORT CLASSIFICAZIONE RICHIESTE")
    report.append("=" * 60)
    report.append(f"\nTotale richieste analizzate: {len(df_classificato)}")
    
    report.append("\n--- DISTRIBUZIONE PER CRITICITA ---")
    for crit in ['BLOCKED', 'CRITICAL', 'WARNING', 'INFO', 'OK']:
        count = len(df_classificato[df_classificato['CRITICITA'] == crit])
        if count > 0:
            report.append(f"  {crit}: {count}")
    
    report.append("\n--- DISTRIBUZIONE PER CATEGORIA ---")
    for cat, count in df_classificato['CATEGORIA'].value_counts().items():
        report.append(f"  {cat}: {count}")
    
    report.append("\n--- RICHIESTE CRITICHE (da gestire) ---")
    critiche = df_classificato[df_classificato['CRITICITA'].isin(['CRITICAL', 'BLOCKED'])]
    if len(critiche) > 0:
        for _, row in critiche.head(10).iterrows():
            report.append(f"  ID {row['ID_RICHIESTA']}: {row['DIAGNOSI']}")
    else:
        report.append("  Nessuna richiesta critica")
    
    report.append("\n" + "=" * 60)
    
    return "\n".join(report)
