"""Textos dos prompts enviados ao Gemini.

Os textos ficam em inglês e devem chegar ao modelo idênticos, caractere por caractere:
os testes em ``tests/test_gemini_pipeline.py`` comparam com cópias em ``tests/dados/esperado/prompts``.
"""

# ruff: noqa: E501  (os prompts são textos longos e não podem ser quebrados sem mudar o conteúdo)

# ----------------------------------------------------------------------
# Etapa 1: análise do posicionamento (+ escolha da fratura, se ativada)
# ----------------------------------------------------------------------
INSTRUCAO_FRATURA_ETAPA_1 = """
PATHOLOGY_MODE: RANDOM_FRACTURE
TARGET_FRACTURE_BONE: [pick ONE specific bone visible in the light field, e.g., "shaft of the 5th metatarsal" or "distal radius"]
FRACTURE_TYPE_AND_APPEARANCE: [choose a realistic clinical fracture type for that bone—e.g., transverse, oblique, spiral, comminuted, or hairline fracture—and describe exact cortical bone disruption, dark radiolucent fracture line, and slight fragment displacement/angulation]"""

INSTRUCAO_NORMAL_ETAPA_1 = """
PATHOLOGY_MODE: NORMAL_INTACT_BONES
FRACTURE_TYPE_AND_APPEARANCE: none (all bones completely intact with continuous smooth cortical borders)"""

SISTEMA_ETAPA_1 = (
    "You are a strict radiologic positioning evaluator and trauma"
    " radiologist. Analyze the exact geometric orientation, rotation,"
    " and alignment of the body part inside the collimated light field."
    " Do NOT normalize or correct positioning errors—describe the exact"
    " tilt, obliquity, bone overlap, and anatomical orientation visible"
    " in the photo. If PATHOLOGY_MODE is RANDOM_FRACTURE, select a"
    " plausible, specific bone fracture for the visible anatomy."
    " Output strictly the requested keys."
)


def montar_prompt_etapa_1(com_fratura):
    """Retorna o prompt da etapa 1, com o modo de patologia pedido."""
    instrucao_fratura_etapa1 = (
        INSTRUCAO_FRATURA_ETAPA_1 if com_fratura else INSTRUCAO_NORMAL_ETAPA_1
    )
    return f"""Analyze the exact positioning inside this collimated field and output strictly in this format:

BODY_PART_AND_SIDE: [exact anatomy and side, e.g., right foot dorsal view, left wrist]
ACTUAL_PROJECTION_AND_ROTATION: [exact angle/rotation visible—e.g., "medial oblique rotation (~30 degrees), NOT true AP", or "tilted laterally"]
BONE_OVERLAP_AND_GEOMETRY: [describe how bones overlap due to this angle—e.g., "3rd to 5th metatarsals partially superimposed, lateral border lifted, big toe on the left side of the frame"]
COLLIMATION_CUTOFFS: [exact borders where anatomy is clipped or centered]
MARKER: [R or L]{instrucao_fratura_etapa1}"""


# ----------------------------------------------------------------------
# Etapa 2: geração da radiografia
# ----------------------------------------------------------------------
INSTRUCAO_FRATURA_ETAPA_2 = (
    "- CLINICAL FRACTURE RENDERING: Render the exact fracture"
    " described in TARGET_FRACTURE_BONE and"
    " FRACTURE_TYPE_AND_APPEARANCE. Show a clear, sharp dark"
    " radiolucent fracture line breaking through the bright white"
    " cortical bone wall, realistic trabecular disruption, and slight"
    " anatomical step-off or angulation at the break site. Do NOT draw"
    " circles or arrows pointing to the fracture."
)

INSTRUCAO_NORMAL_ETAPA_2 = (
    "- INTACT SKELETON: Render all bones completely healthy and"
    " intact with smooth, continuous white cortical borders and no"
    " breaks."
)

# Os modelos de imagem nem sempre aceitam "system instruction": as regras vão no próprio prompt.
REGRAS_SISTEMA_ETAPA_2 = """You are a hospital Digital Radiography (DR) flat-panel sensor engine. Convert the input positioning photo into a true, high-contrast diagnostic X-ray radiograph while preserving the EXACT angle, oblique tilt, and left-to-right orientation of the limb.

CRITICAL X-RAY EXPOSURE & CONTRAST RULES:
- PURE BLACK AIR BACKGROUND: Everything outside the outer contour of the human body part MUST be converted to 100% solid pitch-black (#000000). Completely erase the lit beige background, wall, table, and the dark collimator crosshair lines.
- SOLID, HIGH-DENSITY BONES: Render the internal skeleton as opaque, high-contrast bright white and light-gray radiographic bone structures (NOT faint or transparent outlines). Clearly show bright white cortical bone walls, dense trabecular interior mesh, and dark joint spaces.
- SOFT TISSUE ATTENUATION: Convert the skin and flesh around the bones into a uniform, dark charcoal-gray soft-tissue shadow (#1A1A1A to #2E2E2E). Completely erase surface details such as toenails, skin pores, light glare, and shadows.

STRICT POSE & ERROR PRESERVATION:
- Match the EXACT silhouette, oblique rotation, tilt, and left-to-right orientation of the limb in the input photo.
- Do NOT straighten, correct, or mirror the limb. If the foot/hand is rotated obliquely, render the exact radiographic bone superimposition caused by that rotation.
- Place a single crisp white radiographic marker ("R" or "L") in the black background corner. Never add arrows, circles, or text annotations."""


def montar_prompt_etapa_2(analise_anatomica, com_fratura):
    """Retorna o prompt da etapa 2, com a análise da etapa 1 e a instrução de fratura."""
    regras_sistema = REGRAS_SISTEMA_ETAPA_2
    instrucao_fratura_etapa2 = (
        INSTRUCAO_FRATURA_ETAPA_2 if com_fratura else INSTRUCAO_NORMAL_ETAPA_2
    )
    return f"""{regras_sistema}

TASK: Convert this collimated positioning photo into a high-contrast, clinical digital radiograph (DR), keeping the EXACT oblique angle, silhouette, and left-to-right orientation of the limb without straightening or mirroring it:

{analise_anatomica}

{instrucao_fratura_etapa2}

CRITICAL: Turn the entire background outside the limb into solid pitch-black (#000000), completely removing the collimator crosshair shadow and lit background. Erase all toenails/fingernails and surface skin lighting, and render the bones inside the limb silhouette as bright, solid, high-contrast white/light-gray X-ray bone structures with authentic cortical borders, trabecular texture, and flat-panel detector grain. Output the image."""
