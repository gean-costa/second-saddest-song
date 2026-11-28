"""O classificador de emoção real: `j-hartmann/emotion-english-distilroberta-base`, em CPU.

`build_ranking` recebe o classificador por parâmetro; os testes usam um falso.
O modelo é baixado uma vez (na coleta) para o cache local do Hugging Face, e o
relatório o carrega só do cache, sem rede.
"""

from __future__ import annotations

from typing import Any

MODEL = "j-hartmann/emotion-english-distilroberta-base"
SADNESS = "sadness"


class ModelNotDownloaded(LookupError):
    pass


def download_model() -> None:
    """Baixa o modelo para o cache local, se ainda não estiver lá."""
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    AutoTokenizer.from_pretrained(MODEL)
    AutoModelForSequenceClassification.from_pretrained(MODEL)


class EmotionClassifier:
    """Recebe uma estrofe e devolve a probabilidade do rótulo "sadness".

    Guarda o resultado de cada estrofe: um refrão repetido é classificado uma
    vez só (mas continua contando a cada repetição no Lyrical Signal).
    """

    def __init__(self) -> None:
        from transformers import AutoModelForSequenceClassification, AutoTokenizer, pipeline

        try:
            tokenizer = AutoTokenizer.from_pretrained(MODEL, local_files_only=True)
            model = AutoModelForSequenceClassification.from_pretrained(
                MODEL, local_files_only=True
            )
        except OSError as error:
            raise ModelNotDownloaded(
                f"O modelo {MODEL} não está no cache local. Rode `uv run sss fetch` primeiro."
            ) from error
        self._pipeline: Any = pipeline(
            "text-classification", model=model, tokenizer=tokenizer, top_k=None, device=-1
        )
        self._cache: dict[str, float] = {}

    def __call__(self, stanza: str) -> float:
        if stanza not in self._cache:
            # O núcleo já subdivide as estrofes (MAX_STANZA_WORDS); `truncation`
            # é só a rede de proteção para um pedaço que ainda passe de 512 tokens.
            scores = self._pipeline(stanza, truncation=True)[0]
            self._cache[stanza] = next(
                float(item["score"]) for item in scores if item["label"] == SADNESS
            )
        return self._cache[stanza]
