import os
from engines.scalability.route_context import is_in_route_handler
from engines.models import Finding

CONTEXT_WINDOW = 8

CARD_FIELD_SIGNATURES = {
    "python": ["card_number", "cardNumber", "cvv", "cvc", "card_expiry"],
    "javascript": ['name="cardNumber"', 'name="cvv"', "cardNumber:", "cvv:", "cvc:"],
    "typescript": ['name="cardNumber"', 'name="cvv"', "cardNumber:", "cvv:", "cvc:"],
    "go": ['json:"card_number"', 'json:"cvv"'],
    "rust": ["card_number: String", "cvv: String"],
    "php": ["$table->string('card_number')", "$table->string('cvv')"],
    "ruby": ["t.string :card_number", "t.string :cvv"],
    "java": ['@Column(name = "card_number")', "private String cvv"],
    "kotlin": ['@Column(name = "card_number")', "val cvv"],
    "csharp": ["public string CardNumber", "public string Cvv"],
}

PCI_SDK_SIGNATURES = {
    "python": ["import stripe", "stripe.PaymentIntent", "stripe.Charge", "braintree", "paddle"],
    "javascript": ["@stripe/stripe-js", "Stripe(", "CardElement", "StripeElements", "braintree-web", "paddle"],
    "typescript": ["@stripe/stripe-js", "Stripe(", "CardElement", "StripeElements", "braintree-web", "paddle"],
    "go": ["stripe-go", "stripe.PaymentIntent"],
    "rust": ["async-stripe", "stripe::PaymentIntent"],
    "php": ["stripe-php", "\\Stripe\\PaymentIntent"],
    "ruby": ["Stripe::PaymentIntent", "stripe gem"],
    "java": ["com.stripe", "PaymentIntent.create"],
    "kotlin": ["com.stripe", "PaymentIntent.create"],
    "csharp": ["Stripe.net", "PaymentIntentService"],
}

def check_card_data_outside_pci_sdk(file_tree: list[dict], root_path: str) -> list[Finding]:
    findings = []

    for entry in file_tree:
        language = entry["language"]
        card_sigs = CARD_FIELD_SIGNATURES.get(language)
        pci_sigs = PCI_SDK_SIGNATURES.get(language)
        if not card_sigs:
            continue

        full_path = os.path.join(root_path, entry["path"])
        with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()

        for i, line in enumerate(lines):
            matched = next((sig for sig in card_sigs if sig in line), None)
            if not matched:
                continue

            if not is_in_route_handler(lines, i, language):
                continue

            window_start = max(0, i - CONTEXT_WINDOW)
            window_end = min(len(lines), i + CONTEXT_WINDOW + 1)
            window = "".join(lines[window_start:window_end])

            if not any(sig in window for sig in pci_sigs):
                findings.append(Finding(
                    file=entry["path"], line=i + 1,
                    rule="card-data-outside-pci-sdk", severity="high",
                    message=f"Raw card-data field detected ({matched.strip()}) with no PCI-compliant "
                            "SDK (Stripe/Braintree/Paddle) found nearby. Pattern detected only — not a "
                            "compliance determination. Handling raw card numbers directly usually means "
                            "PCI-DSS scope applies to your own servers.",
                ))

    return findings