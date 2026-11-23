"""Build the local RAG index: python -m runpilot.rag.build."""

from openai import OpenAI

from runpilot.config import load_settings
from runpilot.rag.index import build_index


def main() -> None:
    settings = load_settings()
    client = OpenAI(api_key=settings.api_key, base_url=settings.base_url,
                    timeout=settings.timeout_seconds)
    count = build_index(client)
    print(f"Index Chroma prêt : {count} extraits.")


if __name__ == "__main__":
    main()
