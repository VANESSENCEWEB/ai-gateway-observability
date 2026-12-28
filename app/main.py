from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

# Configurações do .env (criado hoje)
from app.config import settings
# Módulos que você vai criar nos Dias 3, 4 e 5:
from app.prompts import build_system_prompt
from app.guardrails import apply_input_guardrails
from app.llm_router import run_llm_with_observability
from app.audit_supabase import log_audit_event

# Cria a aplicação FastAPI (isso também gera a documentação automática em /docs)
app = FastAPI(
    title="AI Gateway Observability",
    description="Gateway desacoplado com Guardrails, LiteLLM, AgentOps e auditoria Supabase.",
    version="1.0.0",
)

# Molde (schema) do JSON que quem chamar a API precisa enviar.
# O Pydantic valida automaticamente: se faltar campo obrigatório ou for inválido, recusa antes de rodar a lógica.
class ChatRequest(BaseModel):
    trace_id: str
    chatwoot_conversation_id: str
    property_code: str = "apt-demo-01"
    channel: str = "whatsapp_direto"
    intent: str = "duvida_estadia"
    model: str = "gemini/gemini-2.5-flash"
    # Field(..., min_length=1) impede mensagens vazias
    user_message: str = Field(..., min_length=1)

# Rota simples para checar se a API está viva (Health Check)
@app.get("/health")
def health():
    return {"status": "ok"}

# Rota principal onde a mensagem do hóspede entra (POST /v1/chat)
@app.post("/v1/chat")
async def handle_chat(payload: ChatRequest, x_api_key: str = Header(default="")):
    # 1. Segurança de acesso: confere se o cabeçalho `x-api-key` bate com a senha do .env
    if settings.INTERNAL_GATEWAY_KEY and x_api_key != settings.INTERNAL_GATEWAY_KEY:
        raise HTTPException(status_code=401, detail="Unauthorized")

    # 2. Guardrails de entrada (Dia 4): mascara CPF/email/telefone, define se vai
    #    para resposta automática ou nota privada, e detecta prompt injection
    sanitized_message, delivery_mode, injection_detected = apply_input_guardrails(
        user_message=payload.user_message,
        intent=payload.intent,
    )

    # 3. Se detectar ataque (prompt injection), barra na hora sem nem gastar tokens de IA
    if injection_detected:
        blocked_reply = (
            "Não consigo atender a esse pedido. Um membro da nossa equipe "
            "vai continuar o seu atendimento por aqui."
        )
        # Registra a tentativa bloqueada no Supabase (Dia 5)
        await log_audit_event({
            "trace_id": payload.trace_id,
            "chatwoot_conversation_id": payload.chatwoot_conversation_id,
            "property_code": payload.property_code,
            "channel": payload.channel,
            "agentops_session_id": None,
            "intent": payload.intent,
            "model": payload.model,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "latency_ms": 0,
            "estimated_cost_usd": 0.0,
            "input_summary": sanitized_message[:250],
            "output_text": blocked_reply,
            "status": "blocked",
            "error_message": "prompt_injection_detected",
        })
        return {
            "trace_id": payload.trace_id,
            "delivery_mode": "blocked",
            "ok": True,
            "reply": blocked_reply,
            "model": payload.model,
        }

    # 4. Monta o prompt de sistema (Dia 4) com o imóvel, canal e intenção
    system_prompt = build_system_prompt(
        property_code=payload.property_code,
        channel=payload.channel,
        intent=payload.intent,
    )

    # 5. Chama o LLM (Gemini/Claude) via LiteLLM + mede latência/tokens no AgentOps (Dia 3)
    result = run_llm_with_observability(
        trace_id=payload.trace_id,
        model_name=payload.model,
        system_prompt=system_prompt,
        user_message=sanitized_message,
        metadata={
            "property_code": payload.property_code,
            "channel": payload.channel,
            "intent": payload.intent,
            "chatwoot_conversation_id": payload.chatwoot_conversation_id,
        },
    )

    # 6. Define o status final e salva todo o log de auditoria no Supabase (Dia 5)
    status = delivery_mode if result["ok"] else "error"
    await log_audit_event({
        "trace_id": payload.trace_id,
        "chatwoot_conversation_id": payload.chatwoot_conversation_id,
        "property_code": payload.property_code,
        "channel": payload.channel,
        "agentops_session_id": result.get("agentops_session_id"),
        "intent": payload.intent,
        "model": result["model"],
        "prompt_tokens": result["prompt_tokens"],
        "completion_tokens": result["completion_tokens"],
        "latency_ms": result["latency_ms"],
        "estimated_cost_usd": result["estimated_cost_usd"],
        "input_summary": sanitized_message[:250],
        "output_text": result.get("reply"),
        "status": status,
        "error_message": result.get("error"),
    })

    # 7. Devolve a resposta final + trace_id + metadados (**result desempacota o dicionário)
    return {
        "trace_id": payload.trace_id,
        "delivery_mode": status,
        **result,
    }
