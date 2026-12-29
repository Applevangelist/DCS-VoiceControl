# Third-party software in VoiceControl.exe

DCS-VoiceControl itself is under the GNU General Public License v3, see `LICENSE`. The Windows package also contains the software below,
each under its own license. The Python source does not contain any of it. The texts are in this folder.
In the Windows package, `python-packages` has the texts of all Python packages used for the build.

The versions belong to `av` 17.1.0 and `ctranslate2` 4.9.5. `collect.py` stops the build if they or the libraries change.

## FFmpeg and codecs (package `av`)

Unmodified files of the `av` package from PyPI. They were built by [pyav-ffmpeg 8.1.1-2](https://github.com/PyAV-Org/pyav-ffmpeg/tree/8.1.1-2),
that repository has the build scripts and patches. The source code is at the links.

| Component | License | Text | Source code |
|---|---|---|---|
| FFmpeg 8.1.1 | LGPL 3 or later, with x264 and x265 GPL 3 | `ffmpeg.txt`, `LGPL-3.0.txt`, `LICENSE` | https://ffmpeg.org/releases/ffmpeg-8.1.1.tar.xz |
| x264 b35605ac | GPL 2 or later | `x264.txt` | https://code.videolan.org/videolan/x264/-/commit/b35605ace3ddf7c1a5d67a2eb553f034aef41d55 , mirror: https://github.com/mirror/x264/tree/b35605ace3ddf7c1a5d67a2eb553f034aef41d55 |
| x265 4.2 | GPL 2 or later | `x265.txt` | https://github.com/Multicorewareinc/x265/releases/download/4.2/x265_4.2.tar.gz |
| LAME 3.100 | LGPL 2 or later | `lame.txt` | http://deb.debian.org/debian/pool/main/l/lame/lame_3.100.orig.tar.gz |
| Opus 1.6.1 | BSD | `opus.txt` | https://ftp.osuosl.org/pub/xiph/releases/opus/opus-1.6.1.tar.gz |
| dav1d 1.5.3 | BSD | `dav1d.txt` | https://code.videolan.org/videolan/dav1d/-/tree/1.5.3 |
| SVT-AV1 4.1.0 | BSD, patent license | `svt-av1.txt` | https://gitlab.com/AOMediaCodec/SVT-AV1/-/tree/v4.1.0 |
| libvpx 1.16.0 | BSD, patent grant | `libvpx.txt` | https://github.com/webmproject/libvpx/tree/v1.16.0 |
| libwebp 1.6.0 | BSD, patent grant | `libwebp.txt` | https://github.com/webmproject/libwebp/tree/v1.6.0 |
| opencore-amr 0.1.6 | Apache 2.0 | `opencore-amr.txt` | http://deb.debian.org/debian/pool/main/o/opencore-amr/opencore-amr_0.1.6.orig.tar.gz |
| Intel VPL 2.16.0 | MIT | `libvpl.txt` | https://github.com/intel/libvpl/tree/v2.16.0 |
| nv-codec-headers 13.0.19.0 | MIT | `nv-codec-headers.txt` | https://github.com/FFmpeg/nv-codec-headers/tree/n13.0.19.0 |
| AMF headers 1.5.0 | MIT | `amf-headers.txt` | https://github.com/GPUOpen-LibrariesAndSDKs/AMF/tree/v1.5.0 |
| GNU libiconv | LGPL 2.1 or later | `LGPL-2.1.txt` | https://ftp.gnu.org/gnu/libiconv/ |
| GCC runtime (libgcc, libstdc++) | GPL 3 with runtime exception | `LICENSE`, `gcc-runtime-exception.txt` | https://ftp.gnu.org/gnu/gcc/ |
| winpthreads | MIT and BSD | `winpthreads.txt` | https://github.com/mingw-w64/mingw-w64 |
| zlib | zlib | `zlib.txt` | https://github.com/madler/zlib |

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
Expat (MIT): `expat.txt`. SQLite is in the public domain. Source code: https://www.python.org/downloads/source/ and https://github.com/python/cpython-source-deps
