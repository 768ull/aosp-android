#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="${GITHUB_WORKSPACE:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
QUBE_DIR="$ROOT_DIR/runtime/qubevm"
JNI_DIR="$QUBE_DIR/qube-android-lib/src/main/jni"
CACHE_DIR="$ROOT_DIR/.qemu-downloads"
mkdir -p "$CACHE_DIR"

SDK_ROOT="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Android/Sdk}}"
# GitHub-hosted runners may predefine ANDROID_NDK_HOME to an older NDK.
# This project requires r30, so pin the installed side-by-side SDK package.
ANDROID_NDK_HOME="$SDK_ROOT/ndk/30.0.16248370"
if [[ ! -x "$ANDROID_NDK_HOME/ndk-build" || ! -x "$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin/clang" ]]; then
  echo "Android NDK r30 não encontrado/incompleto em: $ANDROID_NDK_HOME" >&2
  ls -la "$SDK_ROOT/ndk" || true
  exit 1
fi

export NDK_ROOT="$ANDROID_NDK_HOME"
export USE_QEMU_VERSION=11.1.3
export BUILD_HOST=arm64-v8a
export BUILD_GUEST=aarch64-softmmu
export BUILD_THREADS="${BUILD_THREADS:-2}"
# Compile KVM support, but runtime must fall back to TCG when /dev/kvm is unavailable.
export USE_KVM=true
export USE_VENUS=false

download() {
  local url="$1" file="$2"
  if [[ ! -s "$file" ]]; then
    curl --fail --location --retry 4 --retry-all-errors --connect-timeout 30 "$url" -o "$file"
  fi
}

extract_tar() {
  local url="$1" archive="$2" target="$3"
  download "$url" "$CACHE_DIR/$archive"
  rm -rf "$target"
  mkdir -p "$target"
  tar -xf "$CACHE_DIR/$archive" -C "$target" --strip-components=1
}

extract_zip() {
  local url="$1" archive="$2" target="$3" expected_dir="$4"
  download "$url" "$CACHE_DIR/$archive"
  local tmp="$CACHE_DIR/unpack-$expected_dir"
  rm -rf "$tmp" "$target"
  mkdir -p "$tmp"
  unzip -q "$CACHE_DIR/$archive" -d "$tmp"
  if [[ ! -d "$tmp/$expected_dir" ]]; then
    echo "Estrutura inesperada no arquivo $archive" >&2
    exit 1
  fi
  mv "$tmp/$expected_dir" "$target"
  rm -rf "$tmp"
}

echo "==> Baixando QEMU e dependências fixadas pelo QubeVM"
extract_tar "https://download.qemu.org/qemu-11.1.3.tar.xz" "qemu-11.1.3.tar.xz" "$JNI_DIR/qemu"
extract_tar "https://download.gnome.org/sources/glib/2.90/glib-2.90.1.tar.xz" "glib-2.90.1.tar.xz" "$JNI_DIR/glib"
extract_tar "https://github.com/libffi/libffi/releases/download/v3.8.0/libffi-3.8.0.tar.gz" "libffi-3.8.0.tar.gz" "$JNI_DIR/libffi"
extract_tar "https://gitlab.freedesktop.org/pixman/pixman/-/archive/pixman-0.46.4/pixman-pixman-0.46.4.tar.gz" "pixman-0.46.4.tar.gz" "$JNI_DIR/pixman"
extract_zip "https://github.com/anholt/libepoxy/archive/refs/tags/1.5.10.zip" "libepoxy-1.5.10.zip" "$JNI_DIR/libepoxy" "libepoxy-1.5.10"
extract_tar "https://gitlab.freedesktop.org/virgl/virglrenderer/-/archive/virglrenderer-1.3.0/virglrenderer-virglrenderer-1.3.0.tar.gz" "virglrenderer-1.3.0.tar.gz" "$JNI_DIR/virglrenderer"
extract_zip "https://gitlab.freedesktop.org/slirp/libslirp/-/archive/v4.9.5/libslirp-v4.9.5.zip" "libslirp-v4.9.5.zip" "$JNI_DIR/qemu/subprojects/libslirp" "libslirp-v4.9.5"

echo "==> Aplicando patches Android do QubeVM"
(
  cd "$JNI_DIR/qemu"
  patch --batch --forward -p1 < "$JNI_DIR/patches/qemu-11.1.3.patch"
)
(
  cd "$JNI_DIR/glib"
  patch --batch --forward -p1 < "$JNI_DIR/patches/glib-2.90.1.patch"
)
(
  cd "$JNI_DIR/qemu/subprojects/libslirp"
  patch --batch --forward -p1 < "$JNI_DIR/patches/libslirp-4.9.5.patch"
)
(
  cd "$JNI_DIR/virglrenderer"
  patch --batch --forward -p1 < "$JNI_DIR/patches/virglrenderer-1.3.0-android-egl.patch"
)

echo "==> Integrando a placa ARM Ranchu e dispositivos Goldfish ao QEMU 11.1.3"
python3 "$ROOT_DIR/scripts/patch-qemu-ranchu.py" "$JNI_DIR/qemu"

# Pixman 0.46.4 source archive already ships meson.build.
# QubeVM's make targets configure Pixman directly with Meson; autogen.sh is absent.

echo "==> Compilando QEMU ARM64 e bibliotecas nativas para Android"
make -C "$JNI_DIR" qube

QEMU_LIB="$QUBE_DIR/qube-android-app/src/main/jniLibs/arm64-v8a/libqemu-system-aarch64.so"
if [[ ! -s "$QEMU_LIB" ]]; then
  echo "A compilação terminou sem produzir $QEMU_LIB" >&2
  exit 1
fi

echo "Motor QEMU ARM64 produzido: $QEMU_LIB"
