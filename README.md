# Android 11 VM — AOSP ARM64

## Estado real do projeto

**O APK atualmente publicado ainda não inicia o Android 11.** A versão 0.1.25 contém o aplicativo hospedeiro e o motor QEMU ARM64; não inclui a imagem convidada do Android. Por isso, ao abrir, aparece a interface de configuração do QEMU.

O objetivo de lançamento é diferente: abrir o APK e entrar diretamente na interface do Android 11, sem criar ou escolher uma máquina manualmente.

## Downloads e versões

- [APK experimental atual — somente hospedeiro QEMU, ainda sem Android 11](https://github.com/768ull/aosp-android/releases/latest/download/Android11-VM-arm64.apk)
- [Ver versões publicadas](https://github.com/768ull/aosp-android/releases)
- [Acompanhar a compilação do APK](https://github.com/768ull/aosp-android/actions/workflows/build-android11-vm-apk.yml)
- [Compilar a imagem convidada Android 11 ARM64](https://github.com/768ull/aosp-android/actions/workflows/build-android11-guest.yml)

O APK experimental é assinado com a chave de release do projeto. A mesma chave deve ser mantida para permitir atualizações sem desinstalar a versão anterior.

## Plano técnico

1. Compilar a imagem AOSP Android 11 ARM64 para o alvo de emulador `aosp_arm64-userdebug`, com kernel, ramdisk e partições.
2. Validar que a imagem realmente inicializa no QEMU ARM64.
3. Integrar a imagem ao aplicativo, criar o perfil de máquina automaticamente e iniciar o Android 11 assim que o usuário abrir o APK.
4. Publicar um novo APK somente depois de validar essa inicialização.

A compilação da imagem convidada usa um runner Linux x86_64 self-hosted com pelo menos 64 GiB de RAM e cerca de 400 GiB livres. A execução atual do workflow está na fila enquanto não houver um runner com o rótulo `aosp-builder` conectado.

## Fonte AOSP

A árvore de origem usa a tag `android-11.0.0_r8` e a branch `android-11.0.0` deste repositório.
