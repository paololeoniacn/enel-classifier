import pytest
import pandas as pd
import os
import sys
# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from database.history_manager import HistoryManager

@pytest.fixture
def temp_db_path(tmp_path):
    return str(tmp_path / "test_history.db")

def test_history_save_and_delta(temp_db_path):
    """
    Test HistoryManager:
    1. Save a run
    2. Save another run
    3. Check delta
    """
    hm = HistoryManager(temp_db_path)
    
    # Run 1: Request A (CRITICAL), Request B (OK)
    df1 = pd.DataFrame([
        {'ID_RICHIESTA': 'A', 'STATO': 'S1', 'CRITICITA': 'CRITICAL', 'CATEGORIA': 'TEST', 'DIAGNOSI': 'D1', 'GIORNI_TOTALI': 1.0},
        {'ID_RICHIESTA': 'B', 'STATO': 'S1', 'CRITICITA': 'OK', 'CATEGORIA': 'TEST', 'DIAGNOSI': 'OK', 'GIORNI_TOTALI': 2.0}
    ])
    
    run1_id = hm.save_run(df1)
    assert run1_id == 1, "First run ID should be 1"
    
    # Run 2: Request A (RESOLVED/OK), Request B (Becomes CRITICAL), Request C (New CRITICAL)
    df2 = pd.DataFrame([
        {'ID_RICHIESTA': 'A', 'STATO': 'S2', 'CRITICITA': 'OK', 'CATEGORIA': 'TEST', 'DIAGNOSI': 'Resolved', 'GIORNI_TOTALI': 2.0},
        {'ID_RICHIESTA': 'B', 'STATO': 'S1', 'CRITICITA': 'CRITICAL', 'CATEGORIA': 'TEST', 'DIAGNOSI': 'New Issue', 'GIORNI_TOTALI': 3.0},
        {'ID_RICHIESTA': 'C', 'STATO': 'S1', 'CRITICITA': 'CRITICAL', 'CATEGORIA': 'TEST', 'DIAGNOSI': 'New Request', 'GIORNI_TOTALI': 0.5}
    ])
    
    run2_id = hm.save_run(df2)
    assert run2_id == 2
    
    # Calculate Delta
    delta = hm.get_delta(run2_id, run1_id)
    
    # Expected:
    # New Issues: B (was OK, now crit), C (new record crit)
    # Resolved: A (was crit, now OK)
    # But wait, get_delta logic:
    # "New": exist in current CRIT set, not in prev CRIT set.
    # "Resolved": exist in prev CRIT set, not in current CRIT set.
    
    # Prev Criticals: {A}
    # Curr Criticals: {B, C}
    
    # New: {B, C} - {A} = {B, C}
    # Resolved: {A} - {B, C} = {A}
    
    # Wait, B was present in Run 1 but OK. So technically it IS a new ISSUE.
    # My logic handles this correctly as sets of IDs *in critical state*.
    
    assert 'C' in delta['new']
    assert 'B' in delta['new']
    assert 'A' in delta['resolved']
    assert len(delta['new']) == 2
    assert len(delta['resolved']) == 1

