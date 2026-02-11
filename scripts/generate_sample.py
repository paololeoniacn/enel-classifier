import pandas as pd
import numpy as np
from datetime import datetime, timedelta

def generate_sample_data(num_rows=20):
    data = []
    base_id = 1000000
    
    # Define some scenarios
    scenarios = [
        # 1. OK - Completed
        {
            'ID_SOTTOSTATO_RICHIESTA': 'EVA.001',
            'DESCR_SOTTOSTATO_RICHIESTA': 'Evasa con successo'
        },
        # 2. INFO - Waiting customer (recent)
        {
            'ID_SOTTOSTATO_RICHIESTA': 'INL.052',
            'DESCR_SOTTOSTATO_RICHIESTA': 'Attesa accettazione',
            'DATA_ATTESA_ACC': (datetime.now() - timedelta(days=2)).isoformat()
        },
        # 3. WARNING - Waiting customer (old)
        {
            'ID_SOTTOSTATO_RICHIESTA': 'INL.052',
            'DESCR_SOTTOSTATO_RICHIESTA': 'Attesa accettazione',
            'DATA_ATTESA_ACC': (datetime.now() - timedelta(days=20)).isoformat()
        },
        # 4. CRITICAL - SAP Error
        {
            'ID_SOTTOSTATO_RICHIESTA': 'INL.108',
            'DESCR_SOTTOSTATO_RICHIESTA': 'Attesa consuntivazione',
            'DATA_RIC_SAP_R3': (datetime.now() - timedelta(days=4)).isoformat(),
            'DELTA_RIC_SAP_R3': 300000 # > 3 days
        },
        # 5. WARNING - Area Tecnica
        {
            'ID_SOTTOSTATO_RICHIESTA': 'INL.070',
            'DESCR_SOTTOSTATO_RICHIESTA': 'Lavorazione Area Tecnica',
            'DELTA_AREA_TECN': 200000 # > 2 days
        },
         # 6. CRITICAL - Error System
        {
            'ID_SOTTOSTATO_RICHIESTA': 'INL.110',
            'DESCR_SOTTOSTATO_RICHIESTA': 'Errore Notifica'
        }
    ]

    for i in range(num_rows):
        scenario = scenarios[i % len(scenarios)]
        row = {
            'ID_RICHIESTA': base_id + i,
            'ID_SOTTOSTATO_RICHIESTA': scenario['ID_SOTTOSTATO_RICHIESTA'],
            'DESCR_SOTTOSTATO_RICHIESTA': scenario['DESCR_SOTTOSTATO_RICHIESTA'],
            'DATA_ATTESA_ACC': scenario.get('DATA_ATTESA_ACC', np.nan),
            'DELTA_AREA_TECN': scenario.get('DELTA_AREA_TECN', np.nan),
            'DATA_CLOSURE_SAP_R3': scenario.get('DATA_CLOSURE_SAP_R3', np.nan),
            'DATA_RIC_SAP_R3': scenario.get('DATA_RIC_SAP_R3', np.nan),
            'DELTA_RIC_SAP_R3': scenario.get('DELTA_RIC_SAP_R3', np.nan),
            'DATA_PUB_RSP_SMILE': datetime.now().isoformat(),
            'DATA_ACK_BEAT': (datetime.now() + timedelta(seconds=10)).isoformat(), # OK
            'DATA_ACK_WESITPRE': datetime.now().isoformat(),
            'DATA_BPM_WESITPRE': (datetime.now() + timedelta(seconds=10)).isoformat(), # OK
            'DELTA_BPM_WESITPRE': 10
        }
        data.append(row)

    df = pd.DataFrame(data)
    return df

if __name__ == "__main__":
    df = generate_sample_data(20)
    output_path = 'data/input/sample_data.csv'
    df.to_csv(output_path, index=False)
    print(f"Sample data generated at {output_path}")
