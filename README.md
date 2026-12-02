# Android 11 VM — PureAOSP base

## 📥 Downloads e versões

Toque em um dos links abaixo. Eles ficam visíveis como links de texto no aplicativo do GitHub:

- **[⬇️ BAIXAR O APK MAIS RECENTE](https://github.com/768ull/aosp-android/releases/latest/download/Android11-VM-arm64.apk)**
- **[📦 VER TODAS AS VERSÕES (incluindo versões anteriores)](https://github.com/768ull/aosp-android/releases)**
- [⚙️ Ver o andamento das compilações](https://github.com/768ull/aosp-android/actions/workflows/build-android11-vm-apk.yml)

**Atenção:** a página de versões só mostrará um APK depois que uma compilação terminar com sucesso e publicar a primeira Release. Antes disso, o link de download direto ainda não terá arquivo disponível.

Cada compilação bem-sucedida publica o APK ARM64 e o arquivo auxiliar de assinatura V4 (.idsig). As versões recebem números crescentes. Para atualizar o aplicativo sem desinstalar a versão anterior, a compilação precisa continuar usando a mesma chave de assinatura.

---

Este repositório mantém o manifesto AOSP Android 11 e os workflows para construir:

1. o APK Android nativo com motor QEMU ARM64;
2. a imagem de telefone Android 11 ARM64 com o produto Cuttlefish aosp_cf_arm64_phone-userdebug.

**Documentação do projeto e limitações:** [README-ANDROID11-VM.md](README-ANDROID11-VM.md).

A árvore de origem usa a tag AOSP android-11.0.0_r8. O manifesto preserva os componentes Cuttlefish necessários ao alvo de telefone ARM64.
