"""Lista de exames radiológicos oferecidos na busca da interface."""

from raiox import paciente

LISTA_EXAMES = [
    # Torax e Aparelho Respiratorio
    "TORAX PA",
    "TORAX PERFIL",
    "COSTELAS / HEMITORAX",
    "ESTERNO",
    "CORACAO E GRANDES VASOS",

    # Coluna Vertebral
    "COLUNA CERVICAL",
    "COLUNA CERVICAL DINAMICA",
    "COLUNA DORSAL (TORACICA)",
    "COLUNA LOMBAR",
    "COLUNA LOMBO-SACRA",
    "COLUNA LOMBAR DINAMICA",
    "REGIAO SACRO-COXIGEA",
    "COLUNA TOTAL (ESCOLIOSE)",

    # Cranio e Face
    "CRANIO",
    "SEIOS DA FACE",
    "CAVUM / ADENOIDES",
    "OSSOS DA FACE",
    "MAXILAR",
    "MANDIBULA",
    "ARCADA ZIGOMATICA",
    "ARTICULACAO TEMPOROMANDIBULAR (ATM)",
    "SELA TURCICA",
    "ORBITAS",
    "MASTOIDES",

    # Membros Superiores
    "MEMBRO SUPERIOR ESQ",
    "MEMBRO SUPERIOR DIR",
    "OMBRO ESQ",
    "OMBRO DIR",
    "ARTICULACAO ACROMIOCLAVICULAR ESQ",
    "ARTICULACAO ACROMIOCLAVICULAR DIR",
    "ESCAPULA ESQ",
    "ESCAPULA DIR",
    "CLAVICULA ESQ",
    "CLAVICULA DIR",
    "BRACO ESQ",
    "BRACO DIR",
    "COTOVELO ESQ",
    "COTOVELO DIR",
    "ANTEBRACO ESQ",
    "ANTEBRACO DIR",
    "PUNHO ESQ",
    "PUNHO DIR",
    "MAO ESQ",
    "MAO DIR",
    "DEDOS DA MAO ESQ",
    "DEDOS DA MAO DIR",
    "MAOS E PUNHOS (IDADE OSSEA)",

    # Membros Inferiores
    "MEMBRO INFERIOR ESQ",
    "MEMBRO INFERIOR DIR",
    "BACIA",
    "ARTICULACAO COXOFEMORAL (QUADRIL) ESQ",
    "ARTICULACAO COXOFEMORAL (QUADRIL) DIR",
    "ARTICULACOES SACROILIACAS",
    "COXA (FEMUR) ESQ",
    "COXA (FEMUR) DIR",
    "JOELHO ESQ",
    "JOELHO DIR",
    "PATELA ESQ",
    "PATELA DIR",
    "PERNA (TIBIA E FIBULA) ESQ",
    "PERNA (TIBIA E FIBULA) DIR",
    "TORNOZELO ESQ",
    "TORNOZELO DIR",
    "PE ESQ",
    "PE DIR",
    "CALCANEO ESQ",
    "CALCANEO DIR",
    "ESCANOMETRIA MMII",

    # Abdomen e Pelve
    "ABDOMEN SIMPLES",
    "ABDOMEN AGUDO",
    "VIAS URINARIAS / RENAL",
]


def filtrar_exames(lista, termo):
    """Retorna os exames da lista que contêm todas as palavras do termo.

    A comparação ignora acentos e maiúsculas. Termo vazio devolve a lista inteira.
    """
    termos = paciente.remover_acentos(termo).upper().split()
    return [
        e for e in lista
        if all(t in paciente.remover_acentos(e).upper() for t in termos)
    ]
