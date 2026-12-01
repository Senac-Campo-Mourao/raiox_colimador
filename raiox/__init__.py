"""Simulador de radiografia a partir da foto do campo de luz do colimador."""

import os

__version__ = "1.0.0"

# No Windows, o Media Foundation do OpenCV pode levar dezenas de segundos para abrir a câmera
# por causa das transformações por hardware. Precisa ser definido antes de importar o cv2.
os.environ.setdefault("OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS", "0")
