import yaml
import os
import pandas as pd
from typing import Dict, List, Any
from datetime import datetime
from .constants import Criticita, CategoriaProblema

class KnowledgeBase:
    def __init__(self, config_path: str):
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        self.rules = self.config.get('rules', [])
        # Index states for quick lookup
        self.states = {s['code']: s for s in self.config.get('states', [])}

    def get_state_info(self, state_code: str) -> Dict[str, str]:
        return self.states.get(state_code, {})

    def evaluate_rules(self, row: pd.Series) -> Dict[str, Any]:
        """
        Evaluates rules against a row. Returns the highest severity result found.
        """
        best_result = {
            'criticita': Criticita.OK,
            'categoria': CategoriaProblema.NESSUNO,
            'diagnosi': "",
            'suggerimento': "",
            'dettagli': {}
        }
        
        # Keep track of matched diagnoses to append
        diagnoses = []
        suggestions = []

        for rule in self.rules:
            if self._check_trigger(rule['trigger'], row):
                res = self._evaluate_checks(rule.get('checks', []), row, rule['id'])
                if res:
                    # Upgrade severity if higher
                    if res['criticita'].value > best_result['criticita'].value:
                        best_result['criticita'] = res['criticita']
                        # Primary diagnosis comes from most critical rule
                        # But we might want to collect all of them
                        
                        # Update category if specified in the rule check
                        if 'categoria' in res and res['categoria']:
                            best_result['categoria'] = res['categoria']
                    
                    if res['diagnosi']:
                        diagnoses.append(res['diagnosi'])
                    if res['suggerimento']:
                        suggestions.append(res['suggerimento'])
                    
        
        if diagnoses:
             best_result['diagnosi'] = " | ".join(diagnoses)
        if suggestions:
             best_result['suggerimento'] = " | ".join(suggestions)

        # If category is still NESSUNO, try to infer from state phase
        if best_result['categoria'] == CategoriaProblema.NESSUNO:
            state_code = row.get('ID_SOTTOSTATO_RICHIESTA')
            state_info = self.get_state_info(state_code)
            phase = state_info.get('phase')
            if phase:
                try:
                    best_result['categoria'] = CategoriaProblema[phase]
                except KeyError:
                    pass # Phase name might not match CategoriaProblema enum perfectly

        return best_result

    def _check_trigger(self, trigger: Dict, row: pd.Series) -> bool:
        t_type = trigger.get('type')
        field = trigger.get('field')
        
        if t_type == 'state_match':
            val = trigger.get('value')
            vals = trigger.get('values')
            current = row.get(field)
            if vals:
                return current in vals
            return current == val
            
        elif t_type == 'field_exists' or t_type == 'field_not_null':
            val = row.get(field)
            return pd.notna(val)
            
        return False

    def _evaluate_checks(self, checks: List[Dict], row: pd.Series, rule_id: str) -> Dict:
        """
        Evaluates a list of checks. Stops at the first match (if ordered by severity usually).
        """
        for check in checks:
            condition = check.get('condition')
            field = check.get('field')
            
            is_match = False
            
            if condition == 'always':
                is_match = True
            
            elif 'elapsed_time' in condition:
                # Parse "elapsed_time > X"
                try:
                    threshold = float(condition.split('>')[1].strip())
                    val_time = row.get(field)
                    if pd.notna(val_time):
                        # Assuming field is ISO string datetime
                        # If field is already delta in seconds (float), handle that
                        if isinstance(val_time, (int, float)):
                            delta_seconds = val_time
                        else:
                            # Parse date
                            dt = pd.to_datetime(val_time)
                            delta_seconds = (datetime.now() - dt).total_seconds()
                        
                        if delta_seconds > threshold:
                            is_match = True
                except Exception as e:
                    # print(f"Error parsing condition {condition}: {e}")
                    pass
            
            elif condition == 'field_is_null':
                 is_match = pd.isna(row.get(field))
            
            elif condition == 'field_not_null':
                 is_match = pd.notna(row.get(field))

            if is_match:
                # Handle nested checks if any
                if 'nested_checks' in check:
                   nested_res = self._evaluate_checks(check['nested_checks'], row, rule_id)
                   if nested_res:
                       return nested_res
                   # If nested checks didn't match, continue to next check? 
                   # Or does this check fail? Usually if condition matches but nested don't, 
                   # we fall through.
                   continue

                # Map Severity string to Enum
                sev_str = check.get('severity', 'INFO')
                try:
                    sev_enum = Criticita[sev_str]
                except:
                    sev_enum = Criticita.INFO
                
                return {
                    'criticita': sev_enum,
                    'diagnosi': check.get('diagnosis', ''),
                    'suggerimento': check.get('action', '')
                }
        
        return None
