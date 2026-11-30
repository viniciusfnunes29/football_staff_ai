
from pathlib import Path

from agno.db.sqlite import SqliteDb


# Caminho raiz do projeto
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Diretório de dados
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Banco exclusivo para histórico e memória dos agentes
DB_FILE = DATA_DIR / "agno.db"

agno_db = SqliteDb(
    db_file=str(DB_FILE)
)
