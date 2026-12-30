# Third-party software in VoiceControl.exe

DCS-VoiceControl itself is under the GNU General Public License v3, see `LICENSE`, with an additional permission for the closed Intel and
Microsoft libraries below, see the section "License" in `README.en.md`. The Windows package also contains the software below,
each under its own license. The Python source does not contain any of it. The texts are in this folder.
In the Windows package, `python-packages` has the texts of all Python packages used for the build.

The versions belong to `av` 17.1.0 and `ctranslate2` 4.9.5. `collect.py` stops the build if they or the libraries change.

## Opus

`opus.dll` decodes the audio from SRS. It is the unmodified Opus library of the `av` package from PyPI, built by
[pyav-ffmpeg 8.1.1-2](https://github.com/PyAV-Org/pyav-ffmpeg/tree/8.1.1-2). FFmpeg and the other libraries of that package are not included.

| Component | License | Text | Source code |
|---|---|---|---|
| Opus 1.6.1 | BSD | `opus.txt` | https://ftp.osuosl.org/pub/xiph/releases/opus/opus-1.6.1.tar.gz |
| GCC runtime (in `opus.dll`) | GPL 3 with runtime exception | `LICENSE`, `gcc-runtime-exception.txt` | https://ftp.gnu.org/gnu/gcc/ |
| Mingw-w64 runtime (in `opus.dll`) | several permissive licenses | `mingw-w64.txt` | https://github.com/mingw-w64/mingw-w64 |

## Speech recognition

| Component | License | Text | Source |
|---|---|---|---|
| Whisper model `small.en` (OpenAI, converted by Systran) | MIT | `whisper-model.txt` | https://huggingface.co/Systran/faster-whisper-small.en |
| Silero VAD | MIT | `silero-vad.txt` | https://github.com/snakers4/silero-vad |
| CTranslate2 4.9.5 | MIT | `ctranslate2.txt` | https://github.com/OpenNMT/CTranslate2/tree/v4.9.5 |
| oneDNN 3.5.3 (in CTranslate2) | Apache 2.0 | `onednn.txt` | https://github.com/uxlfoundation/oneDNN/tree/v3.5.3 |
| cpu_features, ruy (in CTranslate2) | Apache 2.0 | `cpu_features.txt`, `ruy.txt` | https://github.com/google/cpu_features , https://github.com/google/ruy |
| spdlog, BS::thread_pool (in CTranslate2) | MIT | `spdlog.txt`, `bs_thread_pool.txt` | https://github.com/gabime/spdlog , https://github.com/bshoshany/thread-pool |
| avx_mathfun (in CTranslate2) | MIT and zlib | `avx_mathfun.txt` | https://github.com/OpenNMT/CTranslate2/tree/v4.9.5/third_party |
| Intel oneMKL 2025.3 (in CTranslate2) | Intel Simplified Software License | `intel-onemkl.txt` | binary only |
| Intel OpenMP runtime 2025.3 (`libiomp5md.dll`) | Intel End User License Agreement for Developer Tools | `intel-openmp.txt` | binary only |
| tokenizers | Apache 2.0 | `tokenizers.txt` | https://github.com/huggingface/tokenizers |

The Intel libraries may only be passed on unmodified and as part of this program. Intel does not permit reverse engineering, decompiling or
disassembling them.

The NVIDIA library of the `ctranslate2` package is removed, the EXE only uses the CPU.

## Python

Python 3.12 with bzip2, libffi and the Microsoft Visual C++ runtime: `python-packages/Python.txt`. OpenSSL 3 (Apache 2.0): `openssl.txt`.
Expat (MIT): `expat.txt`. zlib: `zlib.txt`. SQLite is in the public domain. Source code: https://www.python.org/downloads/source/ and https://github.com/python/cpython-source-deps
