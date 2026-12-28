import os
from dotenv import load_dotenv

# Lê o arquivo .env da raiz do projeto e joga os valores para a memória do sistema
load_dotenv()

class Settings:
    # Chave interna para proteger sua API (ex.: só o seu n8n pode chamar o /v1/chat)
    INTERNAL_GATEWAY_KEY: str = os.getenv("INTERNAL_GATEWAY_KEY", "")
    # Chaves dos provedores de IA
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
    # Chave do AgentOps para telemetria/observabilidade
    AGENTOPS_API_KEY: str = os.getenv("AGENTOPS_API_KEY", "")
    # URL do Supabase (rstrip("/") remove barra sobrando no final para evitar erro na URL)
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "").rstrip("/")
    SUPABASE_SERVICE_ROLE_KEY: str = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")

# Cria uma única instância pronta para ser importada por qualquer outro arquivo
settings = Settings()
