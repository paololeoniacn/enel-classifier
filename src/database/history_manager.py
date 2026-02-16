import sqlite3
import os
import json
from datetime import datetime
import pandas as pd
from typing import List, Dict, Tuple

class HistoryManager:
    """
    Manages historical classification data using a local SQLite database.
    Enable Delta Analysis and History Tracking.
    """
    def __init__(self, db_path: str = "data/history.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self._init_db()

    def _init_db(self):
        """Create tables if they don't exist."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Runs Table: Metadata for each execution
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS runs (
                    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    total_records INTEGER,
                    critical_count INTEGER,
                    warning_count INTEGER
                )
            ''')

            # Classifications Table: Stores the state of each request per run
            # Note: We store only critical/warning items or all? 
            # Storing all enables "Trend Analysis" even for solved items.
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS classifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER,
                    id_richiesta TEXT,
                    stato TEXT,
                    criticita TEXT,
                    categoria TEXT,
                    diagnosi TEXT,
                    days_active REAL,
                    FOREIGN KEY(run_id) REFERENCES runs(run_id)
                )
            ''')
            
            # Indexes for performance
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_req_run ON classifications(id_richiesta, run_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_run_criticita ON classifications(run_id, criticita)')

            # Whitelist Table (Pivot 4: Muting)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS whitelist (
                    id_richiesta TEXT PRIMARY KEY,
                    reason TEXT,
                    added_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    expires_at DATETIME,
                    active BOOLEAN DEFAULT 1
                )
            ''')
            conn.commit()

    def save_run(self, df: pd.DataFrame) -> int:
        """
        Save a classification run to history.
        Returns the new run_id.
        """
        # Calculate summary metrics
        total = len(df)
        critical = len(df[df['CRITICITA'].isin(['CRITICAL', 'BLOCKED'])])
        warning = len(df[df['CRITICITA'] == 'WARNING'])
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # 1. Insert Run
            cursor.execute(
                "INSERT INTO runs (total_records, critical_count, warning_count) VALUES (?, ?, ?)",
                (total, critical, warning)
            )
            run_id = cursor.lastrowid
            
    # 2. Insert Classifications (Batch)
            records = []
            try:
                for _, row in df.iterrows():
                    # Safely handle potential missing columns or None values
                    cat = row.get('CATEGORIA', '')
                    cat = cat if cat is not None else ''
                    
                    diag = row.get('DIAGNOSI', '')
                    diag = diag if diag is not None else ''
                    
                    days = row.get('GIORNI_TOTALI')
                    days = float(days) if days is not None else 0.0

                    records.append((
                        run_id,
                        str(row['ID_RICHIESTA']),
                        str(row['STATO']),
                        str(row['CRITICITA']),
                        str(cat),
                        str(diag),
                        days
                    ))
                
                cursor.executemany('''
                    INSERT INTO classifications (run_id, id_richiesta, stato, criticita, categoria, diagnosi, days_active)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', records)
                
                conn.commit()
                return run_id
            except Exception as e:
                print(f"Error saving to history: {e}")
                raise e

    def get_delta(self, current_run_id: int, previous_run_id: int = None) -> Dict[str, List[str]]:
        """
        Compare two runs to identify New, Resolved, and persistent Critical issues.
        If previous_run_id is None, it uses the last run before current.
        """
        with sqlite3.connect(self.db_path) as conn:
            if previous_run_id is None:
                # Find the run immediately preceding current_run_id
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT run_id FROM runs WHERE run_id < ? ORDER BY run_id DESC LIMIT 1", 
                    (current_run_id,)
                )
                row = cursor.fetchone()
                if not row:
                    return {"new": [], "resolved": [], "persisting": []}
                previous_run_id = row[0]

            # Get Critical/Blocked IDs from both runs
            def get_ids(rid):
                curr = conn.execute(
                    "SELECT id_richiesta FROM classifications WHERE run_id = ? AND criticita IN ('CRITICAL', 'BLOCKED')",
                    (rid,)
                ).fetchall()
                return set([r[0] for r in curr])

            curr_ids = get_ids(current_run_id)
            prev_ids = get_ids(previous_run_id)

            new_issues = list(curr_ids - prev_ids)
            resolved_issues = list(prev_ids - curr_ids)
            persisting = list(curr_ids & prev_ids)

            return {
                "new": new_issues,
                "resolved": resolved_issues,
                "persisting": persisting,
                "prev_run_id": previous_run_id
            }

    def get_recent_runs(self, limit: int = 10) -> pd.DataFrame:
        """Get list of recent runs for UI."""
        with sqlite3.connect(self.db_path) as conn:
            return pd.read_sql(
                "SELECT * FROM runs ORDER BY run_id DESC LIMIT ?", 
                conn, 
                params=(limit,)
            )
            
    def get_history_for_request(self, id_richiesta: str) -> pd.DataFrame:
        """Get history of a specific request over time."""
        with sqlite3.connect(self.db_path) as conn:
            return pd.read_sql('''
                SELECT c.*, r.run_timestamp 
                FROM classifications c
                JOIN runs r ON c.run_id = r.run_id
                WHERE c.id_richiesta = ?
                ORDER BY r.run_timestamp DESC
            ''', conn, params=(id_richiesta,))

