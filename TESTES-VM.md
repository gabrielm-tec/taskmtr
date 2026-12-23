# Validação do Task Meter em VMs

Use sessões gráficas locais abertas pelo console da VM. RDP pode selecionar outra sessão, inclusive X11 no lugar de Wayland. Faça um checkpoint limpo e outro após instalar as dependências. As sugestões de memória e CPU são pontos de partida, com uma VM ativa por vez.

| VM | Recursos sugeridos | Cobertura prioritária |
|---|---|---|
| Debian 13 XFCE, X11 | 2 vCPU, 2 GiB | Pacote DEB, XEmbed, máquinas simples |
| Kubuntu 26.04 LTS Plasma, Wayland | 2 vCPU, 4 GiB | StatusNotifierItem, Breeze, escala fracionária |
| Fedora Workstation GNOME, Wayland | 2 vCPU, 4 GiB | Execução pelo código-fonte, ausência de bandeja, SELinux padrão |

## Preparação

Registre a versão do sistema e o ambiente efetivo em um terminal da sessão gráfica.

```sh
cat /etc/os-release
printf '%s / %s\n' "$XDG_CURRENT_DESKTOP" "$XDG_SESSION_TYPE"
python3 --version
```

Em Debian e Kubuntu amd64, teste o instalador em uma VM limpa com `sudo apt install ./taskmtr_0.1.0~beta1_amd64.deb` e abra `taskmtr` pelo menu ou terminal. No Fedora, instale `sudo dnf install python3-gobject python3-cairo gtk3 iproute` e execute `python3 taskmtr.py` na pasta extraída do ZIP de fontes. O modo fonte puro não instala o auxiliar de processos e não usa os módulos nativos. Registre essa diferença nos resultados. Não converta o DEB em RPM para validar a integração administrativa.

## Critérios de aceitação

- [ ] Abrir com usuário comum e visitar as oito páginas. Conferir atualizações da CPU, memória, disco e rede. A GPU pode não estar exposta pela VM.
- [ ] Alternar idioma, tema do sistema, claro e escuro. Verificar escala de 100% e, se disponível, 150%.
- [ ] Conferir Inicializar com uma entrada de teste que use OnlyShowIn e outra com NotShowIn. Não modificar entradas essenciais da sessão.
- [ ] Testar os três modos de gráficos, os menus, a busca e a pausa. Validar a ordenação na aba Processos.
- [ ] Em painéis compatíveis, verificar minigráfico, tooltip, menu, ocultar e restaurar. Sem painel, confirmar que a janela permanece acessível pela barra ou pelo alternador.
- [ ] No DEB, testar com um sleep descartável do próprio usuário. Reduzir a prioridade, cancelar a autorização ao restaurá-la, repetir e autorizar. Verificar que o aplicativo segue sem privilégios.
- [ ] Testar Serviços apenas com unidade temporária própria. Conferir o estado final com systemctl.
- [ ] Medir consumo com a mesma quantidade de vCPUs, RAM fixa, mesma frequência e tamanho da janela em cada comparação. Registrar CPU, RSS e PSS com a janela aberta e minimizada.
- [ ] Conferir remoção do pacote e ausência de uma segunda entrada de menu.

Para relatar falhas, indicar versão do pacote, desktop, sessão, arquitetura, passos, resultado esperado e observado. Remover dados pessoais das capturas e dos logs.

