# Android 11 VM — PureAOSP base

Este repositório contém o manifesto AOSP Android 11 e os workflows para construir:

1. o APK Android nativo com motor QEMU ARM64;
2. a imagem convidada AOSP Android 11 para QEMU ARM64.

**Documentação do projeto, arquitetura, limitações e instruções:** [README-ANDROID11-VM.md](README-ANDROID11-VM.md).

A árvore AOSP é sincronizada a partir da tag `android-11.0.0_r8`. O manifesto preserva os projetos genéricos de QEMU/ARM64 usados pelo alvo `qemu_arm64`.

