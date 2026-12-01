"""Diagnóstico da conexão com o Gemini (``--testar``), sem abrir a câmera."""

from raiox import config
from raiox.gemini import cliente


def testar_conexao():
    """Teste rápido pelo terminal: python raiox_colimador.py --testar"""
    print(
        "Biblioteca google-genai:",
        "ok" if cliente.GENAI_OK else "NÃO INSTALADA (pip install google-genai)",
    )
    chave = cliente.obter_chave_gemini()
    print(
        "Chave encontrada:",
        f"sim ({len(chave)} caracteres)"
        if chave
        else f"NÃO (crie o arquivo {config.CAMINHO_CHAVE} só com a chave)",
    )
    if not (cliente.GENAI_OK and chave):
        return
    client = cliente.criar_cliente()
    for rotulo, modelos in (
        ("texto (etapa 1)", config.MODELOS_VISAO),
        ("imagem (etapa 2)", config.MODELOS_IMAGEM),
    ):
        for modelo in modelos:
            try:
                client.models.get(model=modelo)
                print(f"[OK]     {rotulo}: {modelo}")
            except Exception as erro:  # diagnóstico: relatar qualquer falha
                print(f"[FALHOU] {rotulo}: {modelo} -> {cliente.traduzir_erro(erro)}")
    try:
        r = client.models.generate_content(
            model=config.MODELOS_VISAO[0], contents="Responda apenas com a palavra: ok"
        )
        print("Chamada de teste:", cliente.texto_da_resposta(r)[:40] or "(sem texto)")
    except Exception as erro:  # diagnóstico: relatar qualquer falha
        print("Chamada de teste FALHOU ->", cliente.traduzir_erro(erro))
