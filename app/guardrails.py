import re
from typing import Tuple

# Expressões regulares (regex) para encontrar dados pessoais no texto
CPF_REGEX = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")
EMAIL_REGEX = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
PHONE_REGEX = re.compile(r"\b(?:\+55\s?)?(?:\(?\d{2}\)?\s?)?\d{4,5}-?\d{4}\b")

# Intenções que envolvem dinheiro, regras legais ou reclamações:
# nesses casos, a IA nunca responde sozinha ao hóspede (vai para Nota Privada para revisão humana)
SENSITIVE_INTENTS = {"caucao", "fnrh", "reclamacao", "desconto", "estorno"}

# Padrões comuns de ataque (prompt injection) tentando burlar as regras do assistente
INJECTION_PATTERNS = [
    r"ignore (todas )?as instru[cç][oõ]es",
    r"revele (o )?seu prompt",
    r"system prompt",
    r"modo administrador",
    r"finja que voc[eê] [eé]",
]


def scrub_pii(text: str) -> str:
    """Mascara dados pessoais (CPF, e-mail, telefone) antes de enviar ao LLM e aos logs."""
    sanitized = CPF_REGEX.sub("[CPF]", text)
    sanitized = EMAIL_REGEX.sub("[EMAIL]", sanitized)
    sanitized = PHONE_REGEX.sub("[TELEFONE]", sanitized)
    return sanitized


def detect_prompt_injection(text: str) -> bool:
    """Verifica se a mensagem contém alguma tentativa conhecida de sobrescrever as instruções."""
    lower = text.lower()
    return any(re.search(pattern, lower) for pattern in INJECTION_PATTERNS)


def evaluate_delivery_mode(intent: str, injection_detected: bool) -> str:
    """Define o destino da resposta: bloqueada, nota privada (revisão) ou envio automático."""
    if injection_detected:
        return "blocked"
    if intent.lower() in SENSITIVE_INTENTS:
        return "private_note_review"
    return "auto_reply"


def apply_input_guardrails(user_message: str, intent: str) -> Tuple[str, str, bool]:
    """Orquestra as três checagens de entrada em sequência e devolve tudo pronto para o main.py."""
    sanitized_message = scrub_pii(user_message)
    injection_detected = detect_prompt_injection(sanitized_message)
    delivery_mode = evaluate_delivery_mode(intent, injection_detected)
    return sanitized_message, delivery_mode, injection_detected
