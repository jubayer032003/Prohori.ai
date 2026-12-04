"""Fixed local acceptance projects for the Phase 7.1 and 8.1 demonstrations."""

import os
from pathlib import Path

phase = os.getenv("PROHORI_REMEDIATION_DEMO", "phase71")
ports = {"phase71": (18000, 14318), "phase81": (18200, 14518)}
if phase not in ports:
    raise ValueError("Select the phase71 or phase81 isolated demonstration")
api_port, otlp_port = ports[phase]
project = f"prohori-{phase}"
root = Path("tmp") / phase
api_origin = f"http://127.0.0.1:{api_port}"
collector = f"http://127.0.0.1:{otlp_port}/v1"
