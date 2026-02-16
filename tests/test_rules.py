import pytest
import pandas as pd
from datetime import datetime, timedelta
import yaml
import os
import sys

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from classifier.engine import RuleEngine
from classifier.models import Criticita

# --- Fixtures ---
@pytest.fixture
def engine():
    config_path = os.path.join(os.path.dirname(__file__), '..', 'config', 'knowledge_base.yaml')
    return RuleEngine(config_path)

# --- Dynamic Test Generation ---
# This approach reads a "test suite" from a JSON/YAML file and generates test cases automatically.
# But for now, let's explicitely test each MAJOR rule to ensure stability.

# 1. Test INL.052 Logic
def test_rule_INL052_expired(engine):
    """
    R_INL052_EXPIRED_PREVENTIVO: Should trigger BLOCKED if DATA_SCADENZA_PREVENTIVO is passed.
    """
    row = pd.Series({
        'ID_RICHIESTA': 'TEST_EXPIRED',
        'ID_SOTTOSTATO_RICHIESTA': 'INL.052',
        'DATA_SCADENZA_PREVENTIVO': datetime.now() - timedelta(days=1) # Expired yesterday
    })
    
    result = engine.evaluate(row)
    
    # Assertions
    assert result.severity == Criticita.BLOCKED, f"Expected BLOCKED, got {result.severity}"
    rule_ids = [f.rule_id for f in result.findings]
    assert 'R_INL052_EXPIRED_PREVENTIVO' in rule_ids
    assert result.category.value == 'ATTESA_CLIENTE'

def test_rule_INL052_wait_long(engine):
    """
    R_INL052_WAIT_LONG: Should trigger WARNING if DATA_ATTESA_ACC > 7 days.
    """
    row = pd.Series({
        'ID_RICHIESTA': 'TEST_WAIT',
        'ID_SOTTOSTATO_RICHIESTA': 'INL.052',
        'DATA_ATTESA_ACC': datetime.now() - timedelta(days=8), # 8 days ago
        # Ensure it doesn't trigger expired rule
        'DATA_SCADENZA_PREVENTIVO': datetime.now() + timedelta(days=10) 
    })
    
    result = engine.evaluate(row)
    
    assert result.severity == Criticita.WARNING
    rule_ids = [f.rule_id for f in result.findings]
    assert 'R_INL052_WAIT_LONG' in rule_ids

# 2. Test INL.108 Logic
def test_rule_INL108_critical_delay(engine):
    """
    R_INL108_SMILE_NO_CONSUNTIVO: Should trigger CRITICAL if DATA_RDL_SMILE > 3 days.
    """
    row = pd.Series({
        'ID_RICHIESTA': 'TEST_SMILE_DELAY',
        'ID_SOTTOSTATO_RICHIESTA': 'INL.108',
        'DATA_RDL_SMILE': datetime.now() - timedelta(days=4)
    })
    
    result = engine.evaluate(row)
    
    assert result.severity == Criticita.CRITICAL
    assert result.category.value == 'CONSUNTIVAZIONE'
    rule_ids = [f.rule_id for f in result.findings]
    assert 'R_INL108_SMILE_NO_CONSUNTIVO' in rule_ids

def test_rule_INL108_incongruence(engine):
    """
    R_INL108_CONSUNTIVO_PRESENTE_MESSAGGI_MANCANTI: WARNING if CONS present but MESSAGES missing.
    """
    row = pd.Series({
        'ID_RICHIESTA': 'TEST_INCONGRUENCE',
        'ID_SOTTOSTATO_RICHIESTA': 'INL.108',
        'DATA_RDL_SMILE': datetime.now(), # Recent, so no critical delay
        'STGIN_SMILE_CONS': 'PRESENT',
        'STGIN_SMILE_MESSAGES': None
    })
    
    result = engine.evaluate(row)
    
    assert result.severity == Criticita.WARNING
    rule_ids = [f.rule_id for f in result.findings]
    assert 'R_INL108_CONSUNTIVO_PRESENTE_MESSAGGI_MANCANTI' in rule_ids

# 3. Test PREVENTIVAZIONE Logic
def test_rule_PREV_APPROVATO_no_rif(engine):
    """
    R_PREV_APPROVATO_NO_NUMERO_RIF: BLOCKED if NUMERO_RIF is null.
    """
    row = pd.Series({
        'ID_RICHIESTA': 'TEST_NO_RIF',
        'PROC_NAME': 'APRRSPR', # Matches Trigger
        'NUMERO_RIF': None
    })
    
    result = engine.evaluate(row)
    
    assert result.severity == Criticita.BLOCKED
    assert result.category.value == 'PREVENTIVAZIONE'
    rule_ids = [f.rule_id for f in result.findings]
    assert 'R_PREV_APPROVATO_NO_NUMERO_RIF' in rule_ids

def test_rule_PREV_APPROVATO_firma_mancante(engine):
    """
    R_PREV_APPROVATO_FIRMA_MANCANTE: BLOCKED if FLA_ERQ_SIGN=True via DATA_FIRMA=None.
    """
    row = pd.Series({
        'ID_RICHIESTA': 'TEST_NO_FIRMA',
        'PROC_NAME': 'APRRSPR',
        'FLA_ERQ_SIGN': 'Y',   # Assuming flag_is_true handles 'Y', '1', True
        'DATA_FIRMA': None
    })
    
    result = engine.evaluate(row)
    
    assert result.severity == Criticita.BLOCKED
    rule_ids = [f.rule_id for f in result.findings]
    assert 'R_PREV_APPROVATO_FIRMA_MANCANTE' in rule_ids

# 4. Test Fallback
def test_fallback_normal(engine):
    """
    If no rule matches, should fallback to OK.
    """
    row = pd.Series({
        'ID_RICHIESTA': 'TEST_NORMAL',
        'ID_SOTTOSTATO_RICHIESTA': 'INL.052',
        'DATA_SCADENZA_PREVENTIVO': datetime.now() + timedelta(days=10),
        'DATA_ATTESA_ACC': datetime.now() # Just started
    })
    
    result = engine.evaluate(row)
    
    assert result.severity == Criticita.OK
    # Ensure findings contain fallback or empty (depending on specific logic choice, 
    # currently we implemented fallback rule R_FALLBACK_DEFAULT)
    rule_ids = [f.rule_id for f in result.findings]
    assert 'R_FALLBACK_DEFAULT' in rule_ids
    assert len(rule_ids) == 1 # Only fallback should be present

