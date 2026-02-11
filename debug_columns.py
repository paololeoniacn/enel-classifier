
import pandas as pd
try:
    df = pd.read_csv('data/input/30gg_202602031105.csv', sep=';', encoding='latin1', nrows=5)
    with open('columns.txt', 'w') as f:
        for col in df.columns:
            f.write(f"{col}\n")
            print(col)
except Exception as e:
    # Try comma separator if semicolon fails
    try:
        df = pd.read_csv('data/input/30gg_202602031105.csv', sep=',', encoding='latin1', nrows=5)
        with open('columns.txt', 'w') as f:
            for col in df.columns:
                f.write(f"{col}\n")
                print(col)
    except Exception as e2:
        print(f"Error: {e2}")
