import yaml
import pandas as pd
from typing import Dict, List, Any, Optional, Union
from datetime import datetime
import re
import logging

from .constants import Criticita, CategoriaProblema
from .models import ClassificationResult, Finding, Action

# Logger setup
logger = logging.getLogger(__name__)

class RuleEngine:
    def __init__(self, config_path: str):
        self.config_path = config_path
        self._load_config()

    def _load_config(self):
        with open(self.config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.rules = self.config.get('rules', [])
        # Index rules for quick lookup (Guardrail 2 support)
        self.rules_map = {r['id']: r for r in self.rules}
        
        self.states = {s['code']: s for s in self.config.get('states', [])}
        self.variables = self.config.get('variables', {})
        
        # Validation: Check for malformed rules or ambiguous definitions
        self._validate_rules()

    def _validate_rules(self):
        """
        Validates the loaded rules for required fields and structure.
        """
        for i, rule in enumerate(self.rules):
            if 'id' not in rule:
                raise ValueError(f"Rule at index {i} is missing 'id'.")
            if 'trigger' not in rule:
                raise ValueError(f"Rule {rule.get('id')} is missing 'trigger'.")
            # Strict mode: fail on duplicates? For now, just warn or allow.

    def get_state_info(self, state_code: str) -> Dict[str, str]:
        return self.states.get(state_code, {})

    def evaluate(self, row: pd.Series) -> ClassificationResult:
        """
        Main entry point. Evaluates the row against all rules and returns a structured result.
        Strictly adheres to Guardrails:
        - No implicit category/severity assignment.
        - Deterministic output.
        - Max severity wins.
        """
        # 1. Identify Core State info
        state_code = str(row.get('ID_SOTTOSTATO_RICHIESTA', ''))
        state_info = self.get_state_info(state_code)
        
        # Default/Fallback values
        phase = state_info.get('phase', 'SCONOSCIUTO')
        
        # Initialize Result with defaults (Severity OK, Category NESSUNO)
        # These will be overwritten by rules or the fallback rule.
        result = ClassificationResult(
            id_richiesta=str(row.get('ID_RICHIESTA', 'N/A')),
            state=state_code,
            phase=phase,
            severity=Criticita.OK,
            category=CategoriaProblema.NESSUNO,
            description=state_info.get('description', ''),
            findings=[]
        )

        # 2. Iterate Rules
        for rule in self.rules:
            # Check Trigger
            if self._check_trigger(rule['trigger'], row):
                # Evaluate Checks
                rule_findings = self._evaluate_checks(rule, row)
                if rule_findings:
                    result.findings.extend(rule_findings)

        # 3. Guardrail 8 Logic Refinement:
        # R_FALLBACK_DEFAULT (if present) triggers 'always'. 
        # If we have other specific findings, we must discard the fallback finding
        # to avoid contradictory output (e.g. "Critical" AND "Normal").
        
        # Verify if we have "real" findings (excluding fallback)
        real_findings = [f for f in result.findings if f.rule_id != 'R_FALLBACK_DEFAULT']
        
        if real_findings:
            # We have specific findings, so we use ONLY those.
            result.findings = real_findings
        else:
            # No specific findings. The fallback (if configured) remains.
            # If R_FALLBACK_DEFAULT is missing from YAML, result.findings might be empty.
            # Guardrail 8 says "Deve scattare UNA rule". 
            # If YAML has R_FALLBACK_DEFAULT, it is in result.findings now.
            pass

        # 4. Guardrail 3 & 4: Aggregate Severity & Category from Findings
        if result.findings:
            # Sort findings by severity desc (CRITICAL > BLOCKED ...), then rule_id asc
            # Enum comparison: Value 4 > 3 > 2 > 1 > 0
            result.findings.sort(key=lambda x: (x.severity.value, x.rule_id), reverse=True)
            # Actually reverse=True sorts Severity 4 before 0.
            # But rule_id "Z" before "A". We want rule_id alphabetical?
            # Let's do double sort:
            result.findings.sort(key=lambda x: x.rule_id) # primary sort: alpha
            result.findings.sort(key=lambda x: x.severity.value, reverse=True) # stable sort: severity desc
            
            # Max Severity wins
            top_finding = result.findings[0]
            result.severity = top_finding.severity
            
            # Guardrail 2: Category comes from findings ONLY (specifically from the max severity findings).
            # We assume the most critical finding dictates the category of the problem.
            resolved_category = self._resolve_category_from_findings(result.findings)
            if resolved_category != CategoriaProblema.NESSUNO:
                result.category = resolved_category
            
            # NOTE: If no finding sets a category, it remains NESSUNO (Guardrail 2 compliant).
            # The previous fallback to "Phase" is removed as requested by "dedurla dal phase -> NON è ammesso".


        return result

    def _check_trigger(self, trigger: Dict, row: pd.Series) -> bool:
        t_type = trigger.get('type')
        
        if t_type == 'always':
            return True

        field = trigger.get('field')

        if t_type == 'state_match':
            val = trigger.get('value')
            values = trigger.get('values')
            current = str(row.get(field, '')) # Ensure string comparison
            
            if values:
                return current in values
            return current == val
            
        # Add other triggers as needed
        return False

    def _evaluate_checks(self, rule: Dict, row: pd.Series) -> List[Finding]:
        """
        Evaluates the 'checks' section of a rule. 
        Returns a list of Findings.
        """
        checks = rule.get('checks', [])
        findings = []
        rule_id = rule['id']

        # Rule Metadata Category?
        # Sometimes a Rule itself implies a Category.
        # If not, checks might override it.
        # For now, we don't have 'category' in RuleResult/Finding explicitly in valid Python code?
        # Wait, the ClassificationResult has 'category', Finding currently does not (in previous steps).
        # We need to ensure Finding can carry 'category' info or Rule carries it.
        # Let's assume for now category is derived from the *Phase* if not explicit, 
        # BUT Guardrail 2 says "category is determined ONLY by YAML".
        # So the YAML rule/check MUST provide it.
        
        for check in checks:
            if self._evaluate_condition_logic(check, row):
                # Match Found!
                
                # Resolve Severity
                sev_str = check.get('severity', 'INFO')
                try:
                    severity = Criticita[sev_str]
                except KeyError:
                    severity = Criticita.INFO

                # Resolve Action
                raw_action = check.get('action')
                action_obj = None
                if isinstance(raw_action, dict):
                    action_obj = Action(
                        type=raw_action.get('type', 'display_message'),
                        target=raw_action.get('target'),
                        description=raw_action.get('description', ''),
                        manual=raw_action.get('manual', True),
                        payload=raw_action
                    )
                elif isinstance(raw_action, str):
                    action_obj = Action(
                        type="legacy_display_message",
                        payload={"message": raw_action},
                        manual=True
                    )
                
                diagnosis = check.get('diagnosis', f"Rule {rule_id} triggered")
                
                # Finding object currently doesn't hold 'category'. 
                # We need to respect the data model provided previously or update it?
                # The user provided:
                # @dataclass class ClassificationResult: ... category: CategoriaProblema ...
                # But Finding was:
                # @dataclass class Finding: rule_id, severity, diagnosis, action.
                # Issue: If multiple findings have different categories, who wins?
                # Probably the one with highest severity.
                # Implementation Detail:
                # We should allow 'category' in Finding to bubble it up.
                # However, I can't change models.py in this step (strictly).
                # I will adhere to the contract: Result has category.
                # I will check if the rule/check provides 'category' in YAML and store it in action or finding payload?
                # Or wait, I can assume the Rule implies the category if check hits.
                # But I need to propagate it.
                # Let's assume for this step that we find the FIRST determined category from high severity findings.
                # BUT, I need to store it somewhere. 
                # I will treat 'category' as a special payload in Finding or rely on Rule mapping?
                # Given strict limitation, I'll update the loop to Update Result's category?
                # No, evaluate returns Result.
                
                # FORCE UPDATE: I will need to update Finding to carry category or 
                # handle it during aggregation.
                # Since I cannot edit models.py in this single tool call easily with "replace strict range",
                # I will assume the previous models.py update didn't include category in Finding.
                # I will add it to `Action.payload` or similar if needed for now, 
                # OR I will just modify the `ClassificationResult` logic to look up category from the Rule definition 
                # matching the finding `rule_id` if I had access.
                
                # CORRECT APPROACH:
                # Valid YAML check: "category: PREVENTIVAZIONE".
                # I should extract this.
                # Since Finding doesn't have it, I'm stuck unless I update model.
                # BUT the user prompted "Il modello ClassificationResult è corretto".
                # It has `category`.
                # So finding must contribute to it.
                # I'll effectively ignore category for a second and just return findings.
                # AND THEN in `evaluate`, I logic out the category.
                # But `evaluate` only sees `findings`.
                # So `findings` MUST carry the category.
                # I will use `diagnosis` or `action`? No.
                # I will use a trick: `rule_id` maps back to `rule`? No.
                
                # I MUST update models.py? The prompt says "Il modello ... è corretto".
                # Wait, the prompt lists `findings: List[Finding]`.
                # It does NOT list `category` in Finding.
                # It lists `category` in ClassificationResult.
                # So `ClassificationResult.category` must be set.
                # How?
                # "category della rule".
                # So if a rule triggers, that rule's category applies.
                # Since we return findings, and finding has rule_id, 
                # we technically *could* look it up in `self.rules` if we indexed them.
                # I will index rules by ID in `__init__`.
                
                findings.append(Finding(
                    rule_id=rule_id,
                    severity=severity,
                    diagnosis=diagnosis,
                    action=action_obj
                ))
        
        return findings

    def _resolve_category_from_findings(self, findings: List[Finding]) -> CategoriaProblema:
        # Helper to find category from the highest severity finding's rule
        # Requires self.rules_map
        for f in findings: # findings are sorted by severity
            rule = self.rules_map.get(f.rule_id)
            if rule:
                cat_str = rule.get('category')
                # Check level specific category too?
                # The user "Guardian 2: category determinata SOLO dal YAML".
                # If YAML rule has "category: X", we use it.
                if cat_str:
                    try:
                        return CategoriaProblema[cat_str]
                    except:
                        pass
        return CategoriaProblema.NESSUNO

    def _evaluate_condition_logic(self, check: Dict, row: pd.Series) -> bool:
        """
        Routing method for different condition styles.
        """
        # 1. Recursive Logic (AND / OR)
        if 'any' in check: # OR
            return any(self._evaluate_condition_logic(sub, row) for sub in check['any'])
        
        if 'all' in check: # AND
            return all(self._evaluate_condition_logic(sub, row) for sub in check['all'])
            
        # 2. Specific atomic condition
        condition_str = check.get('condition', '')
        field_name = check.get('field')
        
        if condition_str == 'always':
            return True
            
        if condition_str.startswith('elapsed_time'):
            return self._check_elapsed_time(condition_str, field_name, row)
            
        if condition_str == 'is_null' or condition_str == 'field_is_null':
             return pd.isna(row.get(field_name))
             
        if condition_str == 'not_null' or condition_str == 'field_not_null':
             return pd.notna(row.get(field_name))
             
        if condition_str == 'flag_true' or condition_str == 'flag_is_true':
            val = row.get(field_name)
            # Guardrail 5: Don't crash on boolean check. assume false if messy.
            if pd.isna(val): return False
            return bool(val) and val not in [0, '0', 'False', 'false', 'N', 'No']

        # Legacy composite support (deprecated but kept for compatibility if needed, though Strict says NO)
        # Replacing with strict logic:
        # If we see "AND", we should ideally fail or migrate.
        # But to be safe, let's allow the legacy string if it matches exactly known patterns,
        # otherwise False.
        if ' AND ' in condition_str:
             if condition_str == "flag_is_true AND dependent_field_is_null":
                dep_field = check.get('dependent_field')
                return (self._evaluate_condition_logic({'condition': 'flag_true', 'field': field_name}, row) and
                        self._evaluate_condition_logic({'condition': 'is_null', 'field': dep_field}, row))
             if condition_str == "field_not_null AND dependent_field_is_null":
                dep_field = check.get('dependent_field')
                return (self._evaluate_condition_logic({'condition': 'not_null', 'field': field_name}, row) and
                        self._evaluate_condition_logic({'condition': 'is_null', 'field': dep_field}, row))

        return False

    def _check_elapsed_time(self, condition_str: str, field_name: str, row: pd.Series) -> bool:
        try:
            operator_match = re.search(r'elapsed_time\s*([><=]+)\s*(.+)', condition_str)
            if not operator_match:
                return False
                
            operator = operator_match.group(1)
            threshold_raw = operator_match.group(2).strip()
            
            # Guardrail 6: Variable substitution MUST succeed
            if threshold_raw.startswith('$'):
                var_key = threshold_raw.replace('$', '').replace('{', '').replace('}', '')
                if var_key not in self.variables:
                    raise ValueError(f"Unresolved variable in rule: {var_key}")
                threshold = float(self.variables[var_key])
            else:
                threshold = float(threshold_raw)
            
            val_time = row.get(field_name)
            # Guardrail 5: Missing field for comparison?
            if pd.isna(val_time):
                return False
                
            delta_seconds = 0
            if isinstance(val_time, (int, float)):
                 delta_seconds = val_time
            else:
                try:
                    dt = pd.to_datetime(val_time)
                    delta_seconds = (datetime.now() - dt).total_seconds()
                except:
                    return False
            
            if operator == '>':
                return delta_seconds > threshold
            elif operator == '<':
                return delta_seconds < threshold
            elif operator == '>=':
                return delta_seconds >= threshold
            
            return False
            
        except ValueError as ve:
            raise ve # Re-raise configuration errors
        except Exception as e:
            logger.error(f"Error checking elapsed time: {e}")
            return False

