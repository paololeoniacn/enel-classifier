import sys
import os
import pandas as pd
import unittest
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from classifier.engine import RuleEngine
from classifier.models import ClassificationResult, Criticita, CategoriaProblema
from classifier.constants import Criticita as CEnum
from classifier.constants import CategoriaProblema as CPEnum

class TestGuardrails(unittest.TestCase):
    def setUp(self):
        # We assume knowledge_base.yaml is in config/
        self.config_path = os.path.join(os.path.dirname(__file__), '..', 'config', 'knowledge_base.yaml')
        self.engine = RuleEngine(self.config_path)

    def test_guardrail_fallback_always_matches(self):
        """Guardrail 8: If no other rule matches, the Fallback rule must trigger."""
        # Create a row with unknown state
        row = pd.Series({'ID_RICHIESTA': '123', 'ID_SOTTOSTATO_RICHIESTA': 'UNKNOWN.STATE'})
        result = self.engine.evaluate(row)
        
        self.assertTrue(len(result.findings) > 0, "No findings generated for fallback case.")
        
        # Check that we have the OK finding from Fallback
        ok_finding = next((f for f in result.findings if f.rule_id == 'R_FALLBACK_DEFAULT'), None)
        self.assertIsNotNone(ok_finding, "Default fallback rule did not trigger.")
        self.assertEqual(result.severity, CEnum.OK)

    def test_guardrail_severity_max(self):
        """Guardrail 4: Severity is max(findings)."""
        # We need a case where multiple rules trigger with different severities.
        # Let's mock a row that triggers INL.108 rules if possible.
        # YAML has:
        # R_INL108_SMILE_NO_CONSUNTIVO (CRITICAL) if elapsed > 3 days
        # R_INL108_CONSUNTIVO_PRESENTE_MESSAGGI_MANCANTI (WARNING) if cons present & msg missing
        
        # Construct row:
        # ID_SOTTOSTATO_RICHIESTA: INL.108
        # DATA_RDL_SMILE: old enough (> 3 days) -> Triggers CRITICAL
        # STGIN_SMILE_CONS: 'X' (not null)
        # STGIN_SMILE_MESSAGES: NaN (null) -> Triggers WARNING
        
        from datetime import datetime, timedelta
        old_date = datetime.now() - timedelta(days=5)
        
        row = pd.Series({
            'ID_RICHIESTA': 'TEST_SEV',
            'ID_SOTTOSTATO_RICHIESTA': 'INL.108',
            'DATA_RDL_SMILE': old_date,
            'STGIN_SMILE_CONS': 'PRESENT',
            'STGIN_SMILE_MESSAGES': None
        })
        
        result = self.engine.evaluate(row)
        
        # Verify both triggered
        rule_ids = [f.rule_id for f in result.findings]
        self.assertIn('R_INL108_SMILE_NO_CONSUNTIVO', rule_ids)
        self.assertIn('R_INL108_CONSUNTIVO_PRESENTE_MESSAGGI_MANCANTI', rule_ids)
        
        # Guardrail Update: Fallback must be REMOVED if specific rules trigger
        self.assertNotIn('R_FALLBACK_DEFAULT', rule_ids)
        
        # Verify Max Severity wins (CRITICAL > WARNING > OK)
        self.assertEqual(result.severity, CEnum.CRITICAL)
        
        # Verify findings are sorted: CRITICAL first
        self.assertEqual(result.findings[0].severity, CEnum.CRITICAL)

    def test_guardrail_category_from_yaml(self):
        """Guardrail 2: Category determined ONLY by YAML rule."""
        # Using the same test case as above, the CRITICAL rule has category CONSUNTIVAZIONE
        from datetime import datetime, timedelta
        old_date = datetime.now() - timedelta(days=5)
        
        row = pd.Series({
            'ID_RICHIESTA': 'TEST_CAT',
            'ID_SOTTOSTATO_RICHIESTA': 'INL.108',
            'DATA_RDL_SMILE': old_date
        })
        
        result = self.engine.evaluate(row)
        
        # R_INL108_SMILE_NO_CONSUNTIVO should follow through
        self.assertEqual(result.category.value, "CONSUNTIVAZIONE")

    def test_guardrail_unresolved_variable(self):
        """Guardrail 6: Unresolved variable raises error."""
        from datetime import datetime
        
        row = pd.Series({
            'ID_SOTTOSTATO_RICHIESTA': 'INL.052',
            'DATA_SCADENZA_PREVENTIVO': datetime.now() # triggers check elapsed > threshold
        })
        
        # Backup var
        original_vars = self.engine.variables.copy()
        # Delete the relevant var
        if 'EXPIRED_THRESHOLD' in self.engine.variables:
            del self.engine.variables['EXPIRED_THRESHOLD']
            
        try:
            with self.assertRaises(ValueError) as cm:
                self.engine.evaluate(row)
            self.assertIn("Unresolved variable", str(cm.exception))
        finally:
            self.engine.variables = original_vars

if __name__ == '__main__':
    unittest.main()
