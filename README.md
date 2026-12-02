# Android 11 VM — PureAOSP base

[![Baixar APK mais recente](https://img.shields.io/badge/⬇️_Baixar_APK-Última_versão-2ea44f?style=for-the-badge)](https://github.com/768ull/aosp-android/releases/latest/download/Android11-VM-arm64.apk)
[![Todas as versões](https://img.shields.io/badge/Versões-Todas_as_builds-0969da?style=for-the-badge)](https://github.com/768ull/aosp-android/releases)
[![Compilações](https://img.shields.io/badge/GitHub_Actions-Compilações-555?style=for-the-badge)](https://github.com/768ull/aosp-android/actions/workflows/build-android11-vm-apk.yml)

**Para baixar:** toque em **Baixar APK mais recente**. Para escolher uma versão anterior, abra **Todas as versões** e selecione o APK nos arquivos da versão.

Cada compilação concluída com sucesso publica automaticamente uma versão em Releases, com o APK e o arquivo auxiliar da assinatura V4. As versões recebem números crescentes para permitir atualizações mantendo a mesma chave de assinatura.

Este repositório mantém o manifesto AOSP Android 11 e os workflows para construir:

1. o APK Android nativo com motor QEMU ARM64;
2. a imagem de telefone Android 11 ARM64 com o produto oficial Cuttlefish `aosp_cf_arm64_phone-userdebug`.

**Documentação do projeto e limitações:** [README-ANDROID11-VM.md](README-ANDROID11-VM.md).

A árvore de origem usa a tag AOSP `android-11.0.0_r8`. O manifesto preserva os componentes Cuttlefish necessários ao alvo de telefone ARM64.
