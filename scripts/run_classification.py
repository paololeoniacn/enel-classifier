#!/usr/bin/env python3
import sys
import os
import argparse
import pandas as pd

# Add src to path to allow importing classifier package
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from classifier import analizza_dataset, genera_report_sintetico

def main():
    parser = argparse.ArgumentParser(description="Classificatore Richieste - Analisi Flusso Preventivi/Richieste")
    parser.add_argument('input_file', help="Path to the input CSV file")
    parser.add_argument('--output', '-o', default='classificazione_richieste.csv', help="Path to the output CSV file")
    parser.add_argument('--verbose', '-v', action='store_true', help="Print verbose output")

    args = parser.parse_args()

    if not os.path.exists(args.input_file):
        print(f"Error: Input file '{args.input_file}' not found.")
        sys.exit(1)

    print(f"Loading data from {args.input_file}...")
    try:
        df = pd.read_csv(args.input_file)
    except Exception as e:
        print(f"Error reading CSV: {e}")
        sys.exit(1)

    print("Analyzing dataset...")
    
    # Validate columns
    required_columns = ['ID_RICHIESTA', 'ID_SOTTOSTATO_RICHIESTA', 'DESCR_SOTTOSTATO_RICHIESTA']
    missing_columns = [col for col in required_columns if col not in df.columns]
    
    if missing_columns:
        print(f"Error: The input CSV is missing required columns: {', '.join(missing_columns)}")
        print("Please ensure you are using the raw input file, not a previously processed output file.")
        
        # Check if it looks like an output file
        if 'STATO' in df.columns and 'DIAGNOSI' in df.columns:
            print("The file appears to be an output file from a previous run.")
            
        sys.exit(1)

    df_classificato = analizza_dataset(df)

    print("Generating report...")
    report = genera_report_sintetico(df_classificato)
    print(report)

    output_path = args.output
    # Ensure directory exists
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    
    df_classificato.to_csv(output_path, index=False)
    print(f"\nClassification saved to: {output_path}")

if __name__ == "__main__":
    main()
