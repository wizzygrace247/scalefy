
from engines.models import Finding
from engines.risk_flags.card_data import check_card_data_outside_pci_sdk
from engines.risk_flags.consent_flow import check_consent_flow_presence
from engines.risk_flags.unencrypted_fields import check_unencrypted_sensitive_fields
from engines.risk_flags.without_consent import check_pii_without_consent


RULES = [
    check_consent_flow_presence,
    check_pii_without_consent,
    check_unencrypted_sensitive_fields,
    check_card_data_outside_pci_sdk
    

]

def run_risk_flags_engine(file_tree: list[dict], root_path: str) -> list[Finding]:
    findings = []
    for rule in RULES:
        findings.extend(rule(file_tree, root_path))
    return findings