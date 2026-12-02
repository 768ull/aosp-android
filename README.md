# Android 11 VM — AOSP ARM64

## Estado real do projeto

**O APK atualmente publicado ainda não inicia o Android 11.** A versão 0.1.25 contém o aplicativo hospedeiro e o motor QEMU ARM64; não inclui a imagem convidada do Android. Por isso, ao abrir, aparece a interface de configuração do QEMU.

O objetivo de lançamento é abrir o APK e entrar diretamente na interface do Android 11, sem criar ou escolher uma máquina manualmente.

## Downloads e versões

- [APK experimental atual — somente hospedeiro QEMU, ainda sem Android 11](https://github.com/768ull/aosp-android/releases/latest/download/Android11-VM-arm64.apk)
- [Ver versões publicadas](https://github.com/768ull/aosp-android/releases)
- [Acompanhar a compilação do APK](https://github.com/768ull/aosp-android/actions/workflows/build-android11-vm-apk.yml)
- [Preparar a imagem convidada Android 11 ARM64](https://github.com/768ull/aosp-android/actions/workflows/build-android11-guest.yml)

O APK experimental é assinado com a chave de release do projeto. A mesma chave deve ser mantida para permitir atualizações sem desinstalar a versão anterior.

## Estratégia de compilação

1. Usar o runner virtual padrão `ubuntu-24.04` dos servidores do GitHub.
2. Baixar a imagem pré-compilada AOSP/default Android 11 API 30 ARM64 pelo pacote `system-images;android-30;default;arm64-v8a`.
3. Validar versão, ABI e arquivos principais; publicar um artefato de imagem para integração.
4. Testar a inicialização dessa imagem com o QEMU ARM64 do aplicativo.
5. Integrar a imagem ao aplicativo, configurar o perfil da máquina automaticamente e iniciar o Android 11 assim que o usuário abrir o APK.
6. Publicar um novo APK somente depois de validar a inicialização.

O runner básico do GitHub tem recursos suficientes para baixar e empacotar a imagem pré-compilada, mas não para compilar toda a árvore AOSP Android 11 do zero. A imagem baixada ainda precisa passar pelo teste real de boot com o QEMU do aplicativo; baixar e validar os arquivos não equivale a provar compatibilidade de inicialização.

## Fonte AOSP

A base de referência do repositório usa a tag `android-11.0.0_r8` e a branch `android-11.0.0`. A imagem convidada de SDK é uma imagem pré-compilada Android 11 ARM64, sem o conjunto Google APIs/Play Store.
