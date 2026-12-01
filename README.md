# Android 11 VM — PureAOSP base

Este repositório mantém o manifesto AOSP Android 11 e os workflows para construir:

1. o APK Android nativo com motor QEMU ARM64;
2. a imagem de telefone Android 11 ARM64 com o produto oficial Cuttlefish `aosp_cf_arm64_phone-userdebug`.

**Documentação do projeto e limitações:** [README-ANDROID11-VM.md](README-ANDROID11-VM.md).

A árvore de origem usa a tag AOSP `android-11.0.0_r8`. O manifesto preserva os componentes Cuttlefish necessários ao alvo de telefone ARM64.
