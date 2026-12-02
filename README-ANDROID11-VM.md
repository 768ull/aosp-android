# Android 11 VM — AOSP ARM64

Este projeto prepara um aplicativo Android ARM64 que deverá iniciar um **Android 11 convidado** diretamente, sem exibir uma tela de configuração de máquina.

## Componentes

- **Aplicativo hospedeiro:** APK Android ARM64.
- **Motor atual:** QEMU 11.1.3 compilado para Android ARM64, incorporado a partir do projeto [QubeVM](https://github.com/rhn-1k/QubeVM).
- **Imagem convidada de referência:** imagem pré-compilada Android 11 API 30 `system-images;android-30;default;arm64-v8a` (AOSP/default, sem Google APIs/Play Store).
- **Runner de CI:** `ubuntu-24.04` hospedado pelo GitHub. O workflow baixa e valida a imagem pré-compilada; não tenta compilar todo o AOSP no runner básico.

## Workflow da imagem convidada

Abra **Actions → Prepare Android 11 ARM64 guest image**.

O workflow usa o SDK Manager para baixar o pacote Android 11 ARM64, verificar:
- Android 11 / API 30;
- ABI `arm64-v8a`;
- imagem `system.img`;
- kernel Ranchu/QEMU.

O resultado é enviado como artefato `android11-aosp-arm64-sdk-image`, com retenção de 30 dias.

**Importante:** esse artefato é uma imagem de sistema convidado. Ainda não é um APK com Android 11 integrado. A imagem do Android Emulator pode depender de dispositivos virtuais e argumentos de inicialização específicos do emulador Android. O QEMU upstream usado pelo APK precisa ser testado com essa imagem antes de considerá-la inicializável.

## Próximas etapas técnicas obrigatórias

1. Testar a inicialização real da imagem ARM64 com o QEMU incluído no aplicativo.
2. Ajustar máquina, kernel, ramdisk, linha de comando, dispositivos de partição e display conforme necessário.
3. Integrar a imagem ao armazenamento privado do aplicativo (preferencialmente com download/instalação inicial controlada para não produzir um APK gigante).
4. Criar automaticamente o perfil da máquina; remover o painel de configuração da experiência normal.
5. Abrir diretamente a tela do Android 11 e validar toque, teclado, rotação, áudio e rede.
6. Publicar um novo APK com a mesma chave de assinatura apenas depois do teste de boot.

O APK atualmente publicado ainda é apenas o hospedeiro QEMU e não inicia um Android 11 completo.

## Limitações

Sem acesso real a `/dev/kvm`, o QEMU usa TCG por software e pode ser lento. Um APK comum não habilita privilégios de virtualização do Android hospedeiro. Recursos como câmera, microfone, sensores e GPS também exigem integração explícita.

## Assinatura e atualizações

Manter os quatro GitHub Actions Secrets já configurados:
- `ANDROID_KEYSTORE_BASE64`
- `ANDROID_KEYSTORE_PASSWORD`
- `ANDROID_KEY_ALIAS`
- `ANDROID_KEY_PASSWORD`

A chave precisa permanecer a mesma para permitir atualizações compatíveis sem desinstalar a versão anterior.

## Fonte

A árvore de referência AOSP usa a tag `android-11.0.0_r8` deste repositório. A imagem de SDK baixada pelo workflow é pré-compilada e independente da compilação AOSP completa.
