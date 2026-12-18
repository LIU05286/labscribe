from __future__ import annotations
import shutil
import sys
from pathlib import Path
from labscribe.runtime import ROOT, configure_runtime

configure_runtime()
import cv2
import numpy
import PIL
import torch
import whisper
import labscribe

assert shutil.which("ffmpeg"), "ffmpeg.exe not found"
assert shutil.which("ssh"), "ssh.exe not found"
assert shutil.which("scp"), "scp.exe not found"
model = ROOT / "data" / "models" / "whisper" / "small.pt"
assert model.stat().st_size > 400_000_000, "Whisper model is missing"
print("LabScribe portable verification passed")
print("Python:", sys.version)
print("OpenCV:", cv2.__version__)
print("NumPy:", numpy.__version__)
print("Pillow:", PIL.__version__)
print("Torch:", torch.__version__)
print("Whisper:", getattr(whisper, "__version__", "installed"))
print("ffmpeg:", shutil.which("ffmpeg"))
print("ssh:", shutil.which("ssh"))
