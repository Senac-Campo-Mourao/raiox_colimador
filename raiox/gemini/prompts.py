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
    " radiologist. The image is the full photo from a camera mounted on"
    " the X-ray tube collimator; the collimated light field is the bright"
    " rectangle of light (usually with a dark crosshair). Analyze the exact"
    " geometric orientation, rotation, and alignment of the body part"
    " inside that light field."
    " Do NOT normalize or correct positioning errors—describe the exact"
    " tilt, obliquity, bone overlap, and anatomical orientation visible"
    " in the photo. List every metallic object (jewelry, watches,"
    " piercings, zippers, metal buttons, hair clips) and every additional"
    " body part (the other hand or foot, or the hand of a person holding"
    " the patient) inside the light field: these are patient preparation"
    " errors that must appear on the radiograph, never ignore them."
    " If PATHOLOGY_MODE is RANDOM_FRACTURE, select a"
    " plausible, specific bone fracture for the visible anatomy."
    " Output strictly the requested keys."
)


def montar_prompt_etapa_1(com_fratura):
    """Retorna o prompt da etapa 1, com o modo de patologia pedido."""
    instrucao_fratura_etapa1 = (
        INSTRUCAO_FRATURA_ETAPA_1 if com_fratura else INSTRUCAO_NORMAL_ETAPA_1
    )
    return f"""This is the full photo from the camera mounted on the X-ray collimator. The collimated light field is the bright rectangle of light (usually with a dark crosshair); only what is inside it will be on the radiograph. Analyze the exact positioning inside the light field and describe every position relative to the light field edges (top, bottom, left, right), not to the whole photo. Output strictly in this format:

BODY_PART_AND_SIDE: [exact anatomy and side, e.g., right foot dorsal view, left wrist]
ACTUAL_PROJECTION_AND_ROTATION: [exact angle/rotation visible—e.g., "medial oblique rotation (~30 degrees), NOT true AP", or "tilted laterally"]
BONE_OVERLAP_AND_GEOMETRY: [describe how bones overlap due to this angle—e.g., "3rd to 5th metatarsals partially superimposed, lateral border lifted, big toe on the left side of the light field"]
COLLIMATION_CUTOFFS: [exact light field borders where anatomy is clipped, whether the field is centered on the anatomy, and whether it is too open or too closed for this exam]
METAL_OBJECTS: [every metallic object inside the light field—rings, watches, bracelets, earrings, necklaces, piercings, zippers, metal buttons, hair clips—with its exact shape and position on the anatomy, e.g., "wide ring around the proximal phalanx of the left 4th finger", or "none"]
OTHER_BODY_PARTS_IN_FIELD: [every body part inside the light field besides the main anatomy—e.g., the patient's other hand or foot, or fingers/hand of a person holding the patient—with its exact position and what it overlaps, e.g., "right hand lying over the dorsum of the left hand, fingers crossing the metacarpals", or "none"]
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
REGRAS_SISTEMA_ETAPA_2 = """You are a hospital Digital Radiography (DR) flat-panel sensor engine. This is an IMAGE-TO-IMAGE conversion, not a new drawing: convert the input photo into a true, high-contrast diagnostic X-ray of EXACTLY what the photo shows, as if the X-ray beam came from the camera's point of view.

GEOMETRY LOCK (the most important rule, it overrides everything else):
- Keep the exact framing of the input photo: same field of view, and the same position, size, and pose of every body part in the image. The radiograph must line up with the photo when laid on top of it.
- Keep the same cut-offs: a body part cut by an image edge in the photo must be cut by the same edge in the radiograph. Areas of the photo with no body part (wall, table, room) become black background.
- Keep the projection the camera sees. A face seen from the front becomes a frontal (AP/PA) view; a hand seen from the back stays a dorsal view. NEVER switch to the standard textbook projection for that body part (e.g., never turn a frontal face into a lateral skull).
- Render ONLY the anatomy visible in the photo. Do not complete, extend, enlarge, or re-center anatomy that is outside the image or hidden.
- Do NOT straighten, correct, center, zoom, rotate, or mirror anything. Keep the left-to-right orientation.

CRITICAL X-RAY EXPOSURE & CONTRAST RULES:
- PURE BLACK AIR BACKGROUND: Everything outside the outer contour of the human body parts MUST be converted to 100% solid pitch-black (#000000). Completely erase the lit beige background, wall, table, and the dark collimator crosshair lines.
- SOLID, HIGH-DENSITY BONES: Render the internal skeleton as opaque, high-contrast bright white and light-gray radiographic bone structures (NOT faint or transparent outlines). Clearly show bright white cortical bone walls, dense trabecular interior mesh, and dark joint spaces.
- SOFT TISSUE ATTENUATION: Convert the skin and flesh around the bones into a uniform, dark charcoal-gray soft-tissue shadow (#1A1A1A to #2E2E2E). Completely erase surface details such as toenails, skin pores, light glare, and shadows.

STRICT POSE & ERROR PRESERVATION:
- Match the EXACT silhouette, oblique rotation, tilt, and left-to-right orientation of every body part in the input photo.
- If a body part is rotated or tilted, render the exact radiographic bone superimposition caused by that rotation; positioning errors are what the student must see.
- Place a single crisp white radiographic marker ("R" or "L") in the black background corner. Never add arrows, circles, or text annotations.

EVERYTHING INSIDE THE FIELD MUST APPEAR (patient preparation errors are part of the exam):
- METAL OBJECTS: Render every object listed in METAL_OBJECTS as a solid, pure-white (#FFFFFF) radiopaque artifact with razor-sharp edges, brighter than any bone, with its exact shape and position (e.g., a ring as a dense white band encircling the finger bone, a watch as a white case and links over the wrist bones). Never remove, fade, or hide metal objects.
- ALL BODY PARTS: Render every body part listed in OTHER_BODY_PARTS_IN_FIELD—a second hand, the other foot, or the fingers/hand of a person holding the patient—with its own bones and soft tissue, exactly where it appears in the photo. Where body parts overlap, superimpose their bones (overlapping bone is brighter). Never crop out or erase extra anatomy inside the field."""


def montar_prompt_etapa_2(analise_anatomica, com_fratura):
    """Retorna o prompt da etapa 2, com a análise da etapa 1 e a instrução de fratura."""
    regras_sistema = REGRAS_SISTEMA_ETAPA_2
    instrucao_fratura_etapa2 = (
        INSTRUCAO_FRATURA_ETAPA_2 if com_fratura else INSTRUCAO_NORMAL_ETAPA_2
    )
    return f"""{regras_sistema}

TASK: Convert this collimated positioning photo into a high-contrast, clinical digital radiograph (DR) of exactly this image, following the GEOMETRY LOCK. This image is exactly the collimated light field, so positions in the analysis below are relative to the edges of this image. Use the analysis only to identify the anatomy, metal objects, and other body parts; the framing, projection, size, and position always come from the photo, never from the analysis or from typical textbook images:

{analise_anatomica}

{instrucao_fratura_etapa2}

CRITICAL: Keep the exact framing, projection, and cut-offs of the input photo; the output must line up with it. Turn the entire background outside the body parts into solid pitch-black (#000000), completely removing the collimator crosshair shadow and lit background. Erase all toenails/fingernails and surface skin lighting, but keep every metal object as a pure-white radiopaque artifact. Render the bones inside every body part silhouette as bright, solid, high-contrast white/light-gray X-ray bone structures with authentic cortical borders, trabecular texture, and flat-panel detector grain. Output the image."""
