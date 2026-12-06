# Third-party notices and credits

Thank you to everyone whose work makes this possible. Above all to the **AI Lab of the Institute of
Mathematics and Computer Science, University of Latvia ([AiLab.lv](https://ailab.lv))**, who trained and
openly published the Latvian Whisper model; to **OpenAI** for Whisper; to **Georgi Gerganov and the ggml-org
contributors** for whisper.cpp; and to the **Mozilla Common Voice** contributors who donated their voices.
None of them is affiliated with or has endorsed this project.

Latvian-Dictationapp is licensed under Apache-2.0. It uses and, in the installers, redistributes:

| Component | Use | License |
|---|---|---|
| AiLab-IMCS-UL/whisper-large-v3-lv-late-cv19 (AI Lab, Institute of Mathematics and Computer Science, University of Latvia) | Latvian speech model (ggml q8_0 / q5_0 files) | Apache-2.0 |
| OpenAI Whisper large-v3 (base model of the above) | Model architecture and pre-trained weights | MIT |
| Mozilla Common Voice (Latvian), among the training data of the AiLab model; see the [model card](https://huggingface.co/AiLab-IMCS-UL/whisper-large-v3-lv-late-cv19) for all datasets | Training data (not redistributed) | CC0-1.0 |
| whisper.cpp / ggml (ggml-org) v1.9.2 | Speech recognition engine (`whisper-server`) | MIT |
| NVIDIA CUDA runtime, cuBLAS, NVRTC (shipped inside the whisper.cpp Windows build) | GPU acceleration | NVIDIA CUDA Toolkit EULA, redistributable components |
| Microsoft Visual C++ 2015-2022 Redistributable | C++ runtime for whisper.cpp on Windows | Microsoft Software License Terms (redistributable). The installer runs `vc_redist.x64.exe`; the Store package (MSIX) carries the runtime DLLs app-locally, as the license allows |
| Qt for Python / PySide6 (The Qt Company) | User interface | LGPL-3.0 (used as unmodified, replaceable shared libraries) |
| pynput | Global hotkey, keyboard input | LGPL-3.0 |
| python-sounddevice, PortAudio | Microphone input | MIT |
| NumPy | Audio processing | BSD-3-Clause |
| psutil | Memory measurement in the self-test | BSD-3-Clause |
| CPython | Runtime | PSF License |
| PyInstaller bootloader | Starts the bundled program (`Latvian-Dictationapp.exe`) | GPL-2.0 with the PyInstaller bootloader exception, which allows distribution under any licence |
| Inno Setup (Jordan Russell, Martijn Laan) | Builds `setup.exe` | Inno Setup License |

LGPL note: PySide6 and pynput are shipped as separate, unmodified library files in the installation folder.
You may replace them with your own builds of the same versions. Their source code is available from
https://code.qt.io/ and https://github.com/moses-palmer/pynput.

Model citation: if you publish results obtained with the model, please cite the AiLab paper
"LATE: Open Source Toolkit for Latvian and Latgalian Speech Transcription" (Interspeech 2025).
