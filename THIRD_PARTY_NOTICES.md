# Third-party notices

Latvian-Dictationapp is licensed under Apache-2.0. It uses and, in the installers, redistributes:

| Component | Use | License |
|---|---|---|
| AiLab-IMCS-UL/whisper-large-v3-lv-late-cv19 (AI Lab, Institute of Mathematics and Computer Science, University of Latvia) | Latvian speech model (ggml q8_0 / q5_0 files) | Apache-2.0 |
| OpenAI Whisper large-v3 (base model of the above) | | MIT |
| whisper.cpp / ggml (ggml-org) v1.9.2 | Speech recognition engine (`whisper-server`) | MIT |
| NVIDIA CUDA runtime, cuBLAS, NVRTC (shipped inside the whisper.cpp Windows build) | GPU acceleration | NVIDIA CUDA Toolkit EULA, redistributable components |
| Microsoft Visual C++ 2015-2022 Redistributable | C++ runtime for whisper.cpp on Windows | Microsoft Software License Terms (redistributable). The installer runs `vc_redist.x64.exe`; the Store package (MSIX) carries the runtime DLLs app-locally, as the license allows |
| Qt for Python / PySide6 (The Qt Company) | User interface | LGPL-3.0 (used as unmodified, replaceable shared libraries) |
| pynput | Global hotkey, keyboard input | LGPL-3.0 |
| python-sounddevice, PortAudio | Microphone input | MIT |
| NumPy | Audio processing | BSD-3-Clause |
| psutil | Memory measurement in the self-test | BSD-3-Clause |
| CPython | Runtime | PSF License |

LGPL note: PySide6 and pynput are shipped as separate, unmodified library files in the installation folder.
You may replace them with your own builds of the same versions. Their source code is available from
https://code.qt.io/ and https://github.com/moses-palmer/pynput.

Model citation: if you publish results obtained with the model, please cite the AiLab paper
"LATE: Open Source Toolkit for Latvian and Latgalian Speech Transcription" (Interspeech 2025).
