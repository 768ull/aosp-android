# Google Chrome — instaladores oficiais offline

Este repositório disponibiliza uma ação separada para baixar os instaladores oficiais do Google Chrome Stable, sem compilar ou modificar o navegador.

## Como baixar

1. Abra a aba **Actions** do repositório.
2. Selecione **Download official Google Chrome installers**.
3. Clique em **Run workflow** e escolha o branch `android-11.0.0`.
4. Quando a ação terminar, abra a Release criada por ela.
5. Baixe o instalador correspondente ao seu sistema.

## Arquivos publicados

- **Windows 64-bit:** instalador EXE standalone/offline completo do Chrome Stable (ChromeStandaloneSetup64.exe), obtido pelo endpoint oficial de instalação do Google, publicado diretamente pelo Google.
- **Linux Debian/Ubuntu 64-bit:** pacote DEB oficial.
- **Linux Fedora/openSUSE 64-bit:** pacote RPM oficial.
- **SHA256SUMS.txt:** hashes SHA-256 dos arquivos publicados.
- **INSTALLER-INFO.txt:** canal, versões e arquiteturas verificadas durante o download.

O EXE é o instalador autônomo oficial para Windows 64-bit. Não é o pequeno instalador web que precisa baixar o navegador durante a instalação. O pacote DEB/RPM também é o pacote oficial de instalação do Chrome para Linux.

## Origem e integridade

Os arquivos são baixados dos servidores oficiais do Google (`dl.google.com`). A ação valida a assinatura Authenticode do EXE e valida nome, versão e arquitetura dos pacotes Linux. Os hashes SHA-256 são gerados depois do download.

Os instaladores são publicados como ativos de uma **GitHub Release**, separados do código-fonte. Isso evita colocar arquivos binários grandes no histórico Git. Cada execução cria uma nova Release com os instaladores Stable disponíveis naquele momento.

## Compatibilidade

Os instaladores Linux incluídos nesta ação são para arquitetura x86-64 (AMD64). Para Linux ARM64, use a opção ARM64 na página oficial de download do Chrome até que o workflow seja ampliado para essa arquitetura.

Página oficial: https://www.google.com/chrome/\nDownload offline oficial: https://dl.google.com/chrome/install/ChromeStandaloneSetup64.exe
Ajuda oficial de instalação: https://support.google.com/chrome/answer/95346
