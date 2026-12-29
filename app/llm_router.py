import time
import agentops
from litellm import completion, completion_cost
from app.config import settings


def run_llm_with_observability(
    trace_id: str,
    model_name: str,
    system_prompt: str,
    user_message: str,
    metadata: dict,
) -> dict:
    """
    Executa a chamada ao LLM via LiteLLM, mede latência, tokens e custo estimado,
    e registra a sessão no AgentOps (se a chave estiver configurada).
    """
    session = None

    # 1. Inicia a sessão de observabilidade no AgentOps (opcional: só roda se houver chave no .env)
    if settings.AGENTOPS_API_KEY:
        session = agentops.init(
            api_key=settings.AGENTOPS_API_KEY,
            # Tags ajudam a filtrar os traces no painel do AgentOps por imóvel, canal, intenção e modelo
            default_tags=[
                metadata.get("property_code", "geral"),
                metadata.get("channel", "whatsapp"),
                metadata.get("intent", "geral"),
                model_name,
            ],
            auto_start_session=True,
        )

    # 2. Marca o tempo inicial com precisão para calcular a latência da IA em milissegundos
    start = time.perf_counter()

    try:
        # 3. Chama o modelo via LiteLLM no formato padrão de mensagens (system + user)
        response = completion(
            model=model_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            # Envia o trace_id e demais metadados junto da chamada
            metadata={"trace_id": trace_id, **metadata},
        )

        # Calcula quanto tempo o modelo levou para responder (em ms)
        latency_ms = int((time.perf_counter() - start) * 1000)

        # 4. Extrai a contagem de tokens da resposta (input e output), se o provedor retornar
        usage = getattr(response, "usage", None)
        prompt_tokens = usage.prompt_tokens if usage else 0
        completion_tokens = usage.completion_tokens if usage else 0

        # Pega o texto final gerado pelo modelo
        reply_text = response.choices[0].message.content

        # 5. Tenta calcular o custo estimado em dólares com base na tabela interna do LiteLLM
        try:
            estimated_cost = float(completion_cost(completion_response=response))
        except Exception:
            # Se o modelo for muito novo ou não tiver preço tabelado, evita quebrar a API
            estimated_cost = 0.0

        # 6. Encerra a sessão no AgentOps marcando como sucesso
        if settings.AGENTOPS_API_KEY:
            agentops.end_session("Success")

        # Devolve um dicionário estruturado para o app/main.py retornar e salvar no Supabase
        return {
            "ok": True,
            "reply": reply_text,
            "model": model_name,
            "latency_ms": latency_ms,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "estimated_cost_usd": round(estimated_cost, 6),
            "agentops_session_id": getattr(session, "session_id", None) if session else None,
            "error": None,
        }

    except Exception as exc:
        # Mesmo se a chamada ao LLM falhar, ainda medimos a latência até o erro acontecer
        latency_ms = int((time.perf_counter() - start) * 1000)

        # Registra a falha no AgentOps
        if settings.AGENTOPS_API_KEY:
            agentops.end_session("Fail")

        # Retorna ok=False com a mensagem de erro para o app/main.py gravar status="error" na auditoria
        return {
            "ok": False,
            "reply": None,
            "model": model_name,
            "latency_ms": latency_ms,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "estimated_cost_usd": 0.0,
            "agentops_session_id": getattr(session, "session_id", None) if session else None,
            "error": str(exc),
        }
