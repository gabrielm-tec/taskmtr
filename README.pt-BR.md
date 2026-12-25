![Task Meter](docs/banner.png)

# Task Meter • versão 0.1.1 para Linux

Gerenciador de tarefas para Linux, com widgets nativos GTK 3, tema do sistema e lançador no menu Sistema. Projeto independente sem vínculo com o XFCE ou a Microsoft. A referência visual é a [organização do Gerenciador de Tarefas do Windows 11](https://blogs.windows.com/windows-insider/2022/02/16/announcing-windows-11-insider-preview-build-22557/). O programa usa os ícones instalados pelo sistema.

[English](README.md) · [Guia de testes](TESTES-VM.md) · [Traduções](TRANSLATING.md)

## Por que criei o Task Meter

Senti falta de um gerenciador de tarefas completo e leve o suficiente para usar até em um notebook antigo. Queria identificar um processo que estivesse consumindo muita CPU, conferir o gráfico e ajustar a prioridade sem sair da janela. Para quem está chegando ao Linux vindo do Windows, a disposição das abas e o atalho opcional Ctrl+Shift+Esc ajudam a encontrar essas funções logo de cara.

## Conheça o Task Meter

Na aba **Processos**, clique no cabeçalho de CPU ou Memória para ordenar a lista. Expanda um grupo para identificar qual processo está consumindo recursos.

![Processos agrupados e consumo de CPU e memória no tema claro](docs/processes-pt_BR.png)

<details>
<summary>Desempenho · comparar CPU, memória, disco e rede</summary>

Selecione um recurso para ver as últimas 60 amostras. Os minigráficos laterais são opcionais e vêm desativados para economizar CPU.

![Gráfico de CPU e minigráficos laterais no tema escuro](docs/performance-pt_BR.png)

</details>

<details>
<summary>Serviços · localizar uma unidade do systemd</summary>

Pesquise por `network` para ver serviços relacionados à rede. Confira o estado e o escopo antes de iniciar, parar ou reiniciar uma unidade. O sistema pode pedir autorização pelo Polkit.

![Serviços de usuário e do sistema filtrados pela palavra network](docs/services-pt_BR.png)

</details>

*Capturas da versão 0.1.1 no Kubuntu com KDE Plasma e Wayland.*

## Ambientes gráficos e próximos passos

O Task Meter é pensado para o ambiente gráfico **XFCE**. O XFCE em X11 continua sendo a referência para a interface e o consumo de recursos. A meta é que o aplicativo rode em qualquer distribuição Linux, independentemente do ambiente gráfico.

- **Ambientes testados** — Mint 27 XFCE (X11), Kubuntu 26.10 Plasma e Fedora 45 GNOME (Wayland). O XFCE continua como referência.
- **Wayland** — Com painel compatível com StatusNotifier e a opção de ocultar ativada, use o botão de minimizar da janela ou o ícone da bandeja. Atalhos do ambiente podem minimizar normalmente. No GNOME, o ícone depende de uma extensão compatível. Se o painel desaparecer, a janela oculta volta a aparecer.
- **Próximos testes** — Escala fracionária, temas e outros compositores Wayland.
- **Acompanhamento**: Comparar o uso de CPU e memória com o XFCE e documentar particularidades e limitações de cada distribuição.

## Licença

O código original do Task Meter é software livre. Você pode redistribuí-lo e modificá-lo sob os termos da GNU General Public License publicada pela Free Software Foundation, versão 3 ou, a seu critério, qualquer versão posterior (SPDX `GPL-3.0-or-later`). O programa é distribuído sem garantia. Consulte [LICENSE](LICENSE). Componentes externos mantêm suas licenças. Os avisos da biblioteca padrão do Rust estão em [RUST-NOTICES.txt](RUST-NOTICES.txt).

## Instalação

No Fedora 45 x86_64, execute `sudo dnf install ./taskmtr-0.1.1-1.fc45.x86_64.rpm` e abra `taskmtr` como usuário comum. Para remover, use `sudo dnf remove taskmtr`.

Os pacotes de desenvolvimento ficam em Actions → Linux checks → Artifacts. As versões estáveis ficam em Releases.

### Debian e derivados

No diretório do pacote, execute `sudo apt install ./taskmtr_0.1.1_amd64.deb`. Abra Task Meter pelo menu Sistema ou com `taskmtr`. O APT instala as dependências. Para remover, use `sudo apt remove taskmtr`. Se instalou uma cópia pessoal com install.sh, o atalho ~/.local/share/applications/taskmtr.desktop pode ter precedência. Use /usr/bin/taskmtr para abrir a edição do sistema.

Para gerar o pacote no Linux, execute `sh build-deb.sh` dentro da pasta taskmtr. Sem módulos nativos, o pacote usa os coletores e a renderização em Python. A faixa vermelha permanece visível em todas as páginas quando o UID efetivo é zero. Prefira iniciar como usuário comum.

## Integração com o ambiente

Em Configurações, Integração com o ambiente, selecione o lançador padrão e o atalho separadamente. No XFCE, o primeiro cria um arquivo pessoal em `$XDG_DATA_HOME/applications/xfce4-taskmanager.desktop` (normalmente `~/.local/share/applications`). Ele redireciona o ID do lançador do XFCE sem substituir o executável original. Comandos diretos e itens fixados por caminho podem continuar abrindo o gerenciador original. O atalho global é registrado no Xfconf com confirmação de conflitos. A configuração anterior fica em `~/.config/taskmtr/shortcut.json` se XDG_CONFIG_HOME não foi definido. Use Restaurar nas duas opções antes de desinstalar. Caso já tenha removido o aplicativo, reinstale-o para restaurar ou ajuste o atalho no painel Teclado do XFCE e remova apenas o lançador pessoal marcado com X-TaskMeter-Override=true.

A integração requer o comando taskmtr no PATH da sessão. No modo pessoal, inclua ~/.local/bin no PATH. Em outros ambientes, configure o comando no painel de atalhos do desktop. O aplicativo oferece um botão para abrir esse painel quando detectado. Não há alteração automática da sessão.

## Execução portátil sem instalação do auxiliar

Alvo inicial Debian 12 ou superior e Xubuntu 22.04 ou superior, com Python 3.10+ e kernel 5.3+. Em um terminal na pasta taskmtr extraída, execute

```sh
sudo apt update
sudo apt install python3 python3-gi python3-cairo python3-gi-cairo gir1.2-gtk-3.0 iproute2
/usr/bin/python3 taskmtr.py
```

Não execute a interface como root. Para adicionar ao menu do usuário, execute `sh install.sh`. Repita após atualizar o código. Para remover, exclua apenas a pasta ~/.local/share/taskmtr e o arquivo ~/.local/share/applications/taskmtr.desktop. A preferência fica em $XDG_CONFIG_HOME/taskmtr/gpu (por padrão ~/.config/taskmtr/gpu).

## Coletor Rust opcional

Em um XFCE já configurado, experimente primeiro `/usr/bin/python3 taskmtr.py`. A lista acima descreve dependências que podem já estar presentes. O iproute2 fornece a alternativa ss. O arquivo `_taskmtr.abi3.so` do pacote para Linux x86-64 foi compilado com rustc 1.93.1 e ABI estável do CPython 3.10+. Usa glibc (símbolos até GLIBC_2.33) e libgcc_s do sistema. Não precisa de Rust, Cargo, pip, acesso à internet ou serviço em segundo plano para funcionar. Nenhum pacote é baixado pelo Task Meter.

O coletor lê os campos de /proc/PID/stat, a identificação do usuário, o executável, /proc/PID/io e associa descritores a sockets TCP. O módulo tcp_linux.py continua consultando os contadores do kernel. Python conserva o histórico e calcula taxas com o mesmo relógio, inclusive quando o caminho de coleta muda. A integração em bridge.c libera a trava do Python durante a leitura em Rust. GTK, gráficos, sensores e controles permanecem no aplicativo. O coletor é carregado sob demanda em Processos, Detalhes ou Usuários.

Quando a extensão está ausente ou é incompatível, o Task Meter usa Python. Falhas na consulta nativa também acionam a leitura Python. Para comparar ou diagnosticar, use `TASKMTR_COLLECTOR=python /usr/bin/python3 taskmtr.py`. Execute `sh verificar.sh` para conferir a disponibilidade e os testes. Não execute código ou extensões de fontes desconhecidas.

### Compilação opcional para mantenedores

Para outras arquiteturas Linux, compile no destino com rustc (edição 2021, versão 1.65+), cc, cabeçalhos da libc e python3-dev. O script usa a biblioteca padrão de Rust e a API limitada do CPython. Não busca crates. Confira os avisos da distribuição do Rust em RUST-NOTICES.txt. Para redistribuir uma compilação própria, revise e atualize os avisos conforme a cadeia de ferramentas utilizada.

```sh
sh build-rust.sh
rustc --edition=2021 --test collector.rs -o test-collector
./test-collector
python3 -B -m unittest test_native
python3 -B benchmark_collector.py
```

O último comando emite 80 pares de leituras em JSON, com tempos de CPU da thread em milissegundos. A ordem se alterna e quatro pares de aquecimento são descartados. O teste de janela completa continua em benchmark_processes.py.

## Operações administrativas opcionais

Use o Task Meter com sua conta normal. A interface não coleta senhas. Um escudo indica que pode haver autenticação. Nenhuma consulta periódica pede autorização. Para processos, o aplicativo tenta a operação sem privilégios adicionais. Se o kernel negar a permissão, escolha Autorizar para repetir apenas a solicitação confirmada. Cancelar mantém a recusa. A autorização depende do agente gráfico da sua sessão XFCE. Em RDP inicie o aplicativo dentro da sessão. Definir DISPLAY em uma conexão SSH não transfere o agente de autenticação.

O pacote taskmtr instala a interface, /usr/libexec/taskmtr-task e a política org.taskmtr.process. O auxiliar roda isolado pelo pkexec apenas para a operação autorizada e não carrega módulos da interface. O agente de autenticação é fornecido pelo ambiente gráfico. A decisão depende das políticas locais. O install.sh instala apenas a versão pessoal.

No menu de Processos ou Detalhes, selecione um PID individual. Encerrar tarefa envia SIGTERM. Forçar encerramento usa SIGKILL, com risco de perda de dados. Encerrar árvore confirma a contagem e envia SIGTERM dos descendentes para o pai, com limite de 1024 alvos. A operação considera apenas os descendentes visíveis no momento da seleção. Um processo pode ignorar SIGTERM. Novos filhos não entram na seleção. Os alvos são conferidos novamente após a autorização. As mudanças em vários processos ou threads não são atômicas. O Task Meter informa alterações parciais sem repetir o lote automaticamente.

Serviços do sistema usam a autorização nativa do systemd, independente do pacote de processos. O Task Meter não altera as regras de autorização do systemd, que podem permitir reutilização temporária da autorização conforme a política local. Os serviços da conta usam systemctl --user. Para reduzir interrupções acidentais, o Task Meter bloqueia ações em processos e serviços essenciais conhecidos. A lista não cobre todos os serviços críticos de todas as distribuições.

O modo root é identificado no cabeçalho e não pede nova elevação. Uma interface executada como root também pode iniciar programas como root e carregar código, extensões ou preferências com esse privilégio. Evite iniciar a interface como administrador, especialmente de uma pasta gravável por usuários comuns. A visibilidade depende de /proc, namespaces e restrições do sistema. A sessão D-Bus e os serviços de usuário do root podem ser diferentes da sessão gráfica original.

## Sobre o Task Meter

A página **Sobre**, abaixo de Configurações, mostra o nome e modelo da máquina, sistema operacional, kernel, processador, memória, discos, GPU e interfaces identificadas. O painel do Task Meter vem primeiro, com nome, ícone, versão, descrição e licença. Expanda **Créditos e bibliotecas** para ver as atribuições na própria página. A versão atual é 0.1.1. O aplicativo é distribuído sob a GNU GPL versão 3 ou posterior. A seção de créditos identifica os projetos usados. A versão exibida é definida em taskmtr.py.

## Identificação de hardware

Em Desempenho, a lista e o subtítulo abaixo do modelo indicam o tipo de memória e a conexão dos discos e adaptadores de rede. A capacidade de RAM utilizável é informada pelo kernel e pode ser menor que a soma dos módulos físicos. O Task Meter lê sysfs e, quando disponível, consulta o banco do udev com udevadm. Nenhuma dessas consultas pede elevação de privilégios. O resultado fica em cache durante a execução. Ao reabrir Sobre, o aplicativo atualiza a lista de dispositivos.

A lista exibe nomes como Disco sda. O campo Dispositivo mantém o caminho completo, como /dev/sda. O Task Meter prioriza a rotação informada pelo disco ATA e, para discos ATA, SATA, SAS e NVMe locais, usa também o indicador de rotação do kernel. Um disco SATA ligado por um adaptador USB pode aparecer como HDD · USB / SATA. Em caso de dúvida, a interface aparece sem HDD ou SSD. O Task Meter só mostra M.2 se o formato for indicado explicitamente. Interfaces virtuais ou equipamentos sem informações suficientes ficam sem identificação complementar. A ausência da ferramenta udevadm não impede o monitoramento. Não são consultadas tabelas SMBIOS brutas.

## Renderização da tabela

Na aba Processos, a extensão opcional `_taskmtr_gtk.abi3.so` reaproveita até oito layouts do Pango por coluna de texto simples. A coluna Nome continua com o renderizador padrão, inclusive para elipses e ícones. O GTK também cuida dos estados de interação, textos que não cabem, seleção e temas. A extensão não altera os valores numéricos, a ordenação ou o intervalo de atualização. Se ela não carregar, o Task Meter continua com o renderizador padrão do GTK. O módulo é independente do coletor Rust.

O binário incluído destina-se a Linux x86-64 com CPython 3.10+ e GTK 3.24. Para recompilar, use `sh build-gtk.sh` com cc, pkg-config, python3-dev e libgtk-3-dev. Esses pacotes de desenvolvimento são opcionais. Para medir a pintura isolada em uma sessão gráfica, execute `python3 -B benchmark_paint.py . system`. O script usa uma tabela fixa, sem alterar preferências. Para testar outros temas, substitua system por light ou dark.

## Aparência e comportamento

Configurações → Aparência oferece Padrão do sistema, Claro e Escuro. O primeiro segue o tema GTK da sessão e consulta a preferência de cor do portal XDG quando disponível no Wayland. As opções manuais usam a variante Mint-Y, Mint-L ou Breeze correspondente quando disponível e recorrem a Adwaita nos demais casos. A mudança é imediata e afeta apenas o processo do Task Meter.

Em Geral, escolha a página inicial, a velocidade de coleta (alta a cada 0,5 s, normal a cada 1 s ou baixa a cada 4 s), Sempre no topo e Iniciar minimizado. A pausa na barra é temporária. O histórico guarda 60 amostras e o período real depende da velocidade e da duração das consultas. A atualização de serviços e sessões continua independente. Em Exibição, ative ou desative agrupamento e realce das células.

O Task Meter salva as preferências automaticamente em $XDG_CONFIG_HOME/taskmtr/preferences.json ou ~/.config/taskmtr/preferences.json. O botão Restaurar padrões de exibição também restaura a página inicial, a velocidade, as colunas e o comportamento da janela. As preferências de idioma e GPU são preservadas.

### Gráficos de desempenho

| Gráfico principal | Minigráficos nas abas | Resultado |
|---|---|---|
| Ativo | Desativados | Padrão com ícones à esquerda e gráfico grande |
| Ativo | Ativados | Gráfico grande e históricos em miniatura |
| Desativado | Desativados | Somente indicadores numéricos e ícones |

Ativar os gráficos pequenos demanda mais processamento. O Task Meter deixa de solicitar o redesenho de gráficos ocultos e conserva o histórico de medições.

### Bandeja

A bandeja tem uma opção independente, ligada por padrão. As barras azuis exibem o histórico de CPU e a linha laranja representa a RAM atual. Passe o mouse para consultar os percentuais ou clique com o botão direito para abrir, pausar, iniciar uma tarefa ou sair. Clique no ícone para alternar a janela. A opção de ocultar da barra ao minimizar fica desligada inicialmente e só funciona com a bandeja conectada. Fechar a janela encerra o aplicativo.

A integração usa Gtk.StatusIcon, API legada do GTK 3 para XEmbed na sessão X11. É preciso ter a área de notificação no painel. Fora do X11, a sessão de usuário tenta registrar um StatusNotifierItem via Gio/D-Bus. O suporte é experimental e depende do painel. Sem hospedeiro, use a janela normal. Em Wayland o compositor pode limitar a minimização, o foco e a posição dos menus.

### Controle de processos

Em Processos ou Detalhes, selecione um PID individual. Expanda os grupos para acessar cada tarefa. O menu de contexto aplica os ajustes às threads existentes. A identificação usa o PID, a conta e o instante de criação. O processo principal indica o estado de eficiência, o valor nice e a afinidade iniciais. As configurações podem diferir entre threads. As operações são individuais por thread, não atômicas, e podem ser parcialmente aplicadas se uma thread terminar durante a alteração. Os ajustes atuam no processo atual e não são reaplicados pelo Task Meter quando o programa é aberto de novo.

- **Modo de eficiência** usa [SCHED_BATCH](https://man7.org/linux/man-pages/man7/sched.7.html) para favorecer tarefas interativas em situações de disputa por CPU. Desativar restaura SCHED_OTHER. O modo não impõe uma cota nem garante redução no consumo de energia. Não altera o nice. O Task Meter evita alterar políticas especiais como tempo real.
- **Definir prioridade** usa [nice](https://man7.org/linux/man-pages/man2/setpriority.2.html) de −20 a 19. Valores maiores reduzem a prioridade. O Linux pode exigir privilégios para desfazer essa redução. Em caso de permissão negada, o Task Meter oferece a opção de tentar novamente com o Polkit.
- **Definir afinidade** seleciona um ou mais [processadores lógicos](https://man7.org/linux/man-pages/man2/sched_setaffinity.2.html). O kernel pode restringir as CPUs permitidas para a tarefa.
- **Executar nova tarefa** ou Ctrl+N inicia o programa na pasta pessoal, na conta atual, com argumentos separados por espaços. Use aspas para caminhos com espaços. O botão Procurar permite selecionar o executável. A entrada não é interpretada automaticamente por um shell. Para programas interativos de terminal, abra um emulador de terminal.

### Menus e atalhos

- Clique com o botão direito em uma linha para copiar as colunas visíveis. As opções adicionais dependem da página e das permissões. Processos e Detalhes permitem copiar PID e abrir a pasta do executável quando conhecida. Ações de encerramento, inicialização e serviços mantêm a confirmação.
- Clique com o botão direito no cabeçalho para escolher as colunas por página. A primeira coluna fica sempre visível. A escolha é lembrada ao reabrir.
- Em Desempenho, clique com o botão direito em um recurso ou no gráfico para copiar as medições, pausar, manter a janela no topo e personalizar gráficos. A CPU permite alternar a visualização por processador lógico.
- Ctrl+F foca a pesquisa quando disponível. F5 solicita atualização. A tecla Menu ou Shift+F10 abre o menu da seleção em tabelas com foco.

## Idioma

Em Configurações → Idioma, selecione Padrão do sistema, Português (Brasil) ou English (United States). Aplicar e reiniciar reabre apenas o Task Meter e zera o histórico. A preferência fica em ~/.config/taskmtr/language ou no diretório XDG equivalente. Sem uma tradução compatível ou se uma mensagem estiver ausente, o texto aparece em inglês americano. Nomes de aplicativos, descrições dos serviços e textos fornecidos pelo sistema podem seguir o idioma de origem. Consulte [o guia de tradução](TRANSLATING.md) para adicionar idiomas pelo GNU gettext.

## Páginas

- **Processos** agrupa por conta e executável. Interpretadores também usam o nome do processo. Quando o executável é inacessível, o nome serve como aproximação. Os ícones vêm do tema e dos aplicativos registrados pelo GIO. Há ícones genéricos de reserva. Expanda uma linha antes de encerrar uma tarefa. Ir para detalhes abre a seleção filtrada.
- **Inicializar** usa as entradas [XDG Autostart](https://specifications.freedesktop.org/autostart/latest/) aplicáveis à sessão indicada por XDG_CURRENT_DESKTOP. Habilitar ou desabilitar após confirmação grava uma cópia de usuário em ~/.config/autostart. A cópia tem precedência sobre a versão do sistema. A lista exclui serviços de inicialização e aplicativos restaurados pela sessão. Habilitar uma entrada permite executar o comando do arquivo no próximo login.
- **Usuários** inclui contas de serviço com processos visíveis. A coluna Sessões mostra IDs fornecidos pelo logind. Use Ir para detalhes para inspecionar uma conta.
- **Detalhes** lista PID, usuário, estado, CPU, memória RSS, PID pai, valor nice, threads, disco, rede e executável. Clique em Detalhes novamente para limpar o filtro de seleção.
- **Serviços** exibe unidades carregadas pelo systemd do sistema e da conta. As ações de iniciar, parar e reiniciar exigem confirmação. Nas unidades do sistema, o próprio systemd verifica a autorização pelo Polkit. Serviços e sessões são consultados a cada seis segundos na página correspondente. Atualizar permite nova consulta manual.

## Medição por processo

A coluna Disco mostra a variação de read_bytes e write_bytes de /proc/PID/io por segundo. A coluna Rede consulta os contadores do kernel Linux via [SOCK_DIAG](https://man7.org/linux/man-pages/man7/sock_diag.7.html) e associa os sockets aos descritores visíveis em /proc/PID/fd. Se a consulta falhar, usa [ss do iproute2](https://man7.org/linux/man-pages/man8/ss.8.html) como alternativa. O objetivo é estimar bytes TCP enviados e recebidos em sockets com um único PID visível. Conexões curtas, sockets compartilhados, pacotes UDP e tráfego sem permissão de leitura podem ficar de fora. A leitura exige duas amostras. O traço representa ausência de dados. Um grupo com uma leitura ausente também mostra o traço. Os totais de rede do painel Desempenho vêm das interfaces e podem diferir das somas por processo.

## Uso e interpretação

- Use o botão de menu para expandir a navegação. Em Desempenho, selecione um recurso à esquerda para ver o dispositivo. Em CPU, use Processadores lógicos para alternar entre o total e uma grade por thread de hardware. Velocidade é a média das frequências reportadas em /proc/cpuinfo. Em Configurações, desative Gráfico principal para exibir só os números. Histórico das últimas 60 amostras, normalmente uma por segundo. Pausar mantém o histórico e a primeira leitura após a pausa usa a média do intervalo. O traço indica ausência de dados ou espera pela segunda amostra.
- CPU global e por processo em relação à capacidade total. Espera por E/S entra como tempo ocioso. RAM em uso corresponde ao total menos MemAvailable. RSS pode incluir páginas compartilhadas e a soma nos grupos pode contar páginas compartilhadas mais de uma vez.
- Discos inteiros e dispositivos lógicos aparecem separadamente. O cartão soma leitura e gravação. A linha contínua representa leitura e a tracejada gravação. Tempo ativo é uma aproximação. Camadas como LVM podem refletir a mesma operação.
- Rede inclui interfaces virtuais e exclui loopback. O cartão soma recepção e envio em bytes por segundo. A linha contínua mostra recepção. Escala automática para discos e rede.
- A busca atua na página atual. Em Desempenho, ela abre Processos. A cor nas colunas de CPU e memória destaca o consumo. Os percentuais dos cabeçalhos são globais. A lista permite filtrar, ordenar pelos cabeçalhos e solicitar encerramento com SIGTERM após confirmação. O alvo é validado por UID, PID e instante de início, usando pidfd. Um processo pode ignorar o sinal. Restrições de /proc podem ocultar processos.
- GPU usa gpu_busy_percent e contadores de VRAM quando expostos pelo driver DRM, principalmente AMDGPU. Em Intel i915 com RC6 habilitado, quando falta o contador de utilização, o gráfico mostra o percentual de tempo fora do repouso RC6 de gt0, estimado pela variação de rc6_residency_ms. Isso inclui períodos sem trabalho e não mede a carga 3D. A frequência instantânea aparece quando disponível. Não há medição por processo. Sem dispositivos DRM e sem integração NVIDIA ativa, não há cartão de GPU.
- NVIDIA é opcional. Na primeira abertura ou em Configurações escolha se quer consultar /usr/bin/nvidia-smi já instalado. Sem o utilitário, a janela orienta a consultar a distribuição. O programa não instala drivers, não aceita termos e não redistribui binários proprietários. Verifique a licença aplicável ao pacote da sua distribuição. A consulta pode acordar uma GPU dedicada e aumentar o consumo. Em caso de demora, a coleta pode ultrapassar um segundo.

## Consumo do próprio Task Meter

O coletor usa uma única thread de amostragem. O histórico de CPU, memória, discos, rede e GPU continua ativo na bandeja. Fora de Processos, Usuários e Detalhes, ele conta os PIDs visíveis e dispensa a leitura de arquivos individuais e a execução de ss. Apenas a página Desempenho aberta consulta os detalhes adicionais de hardware. Os painéis das tabelas, os ícones dos aplicativos registrados e as configurações são carregados na primeira visita. A memória ocupada pode aumentar depois de visitar outras páginas.

Ao reabrir uma tabela após um intervalo sem coleta por PID, as primeiras taxas individuais podem aparecer como um traço. Elas precisam de duas leituras. O histórico agregado continua disponível. A janela minimizada mantém o intervalo escolhido, sem reduzir silenciosamente a cadência.

### Como comparar versões

Em uma sessão gráfica do XFCE com bandeja XEmbed, execute na pasta da versão nova, indicando o diretório de código a medir no primeiro argumento. Exemplo para a versão local, com 15 segundos de observação por estado de janela.

```sh
for mode in main off all tasks all off main; do
    python3 -B benchmark.py . after "$mode" 15
done
```

O teste usa configurações temporárias e imprime JSON. Cada execução mede primeiro a janela visível e depois a janela minimizada na bandeja. Os modos main, off e all abrem Desempenho com só o gráfico principal, sem gráficos e com todos, respectivamente. O modo tasks abre Processos. Não interaja com as janelas medidas. A soma de cpu e children corresponde à CPU do Task Meter e de filhos concluídos em percentual de um processador lógico. Os campos rss, pss e uss registram as medianas em MiB apenas do processo principal. O custo do medidor está incluído.

## Validação

```sh
/usr/bin/python3 -m unittest -v
/usr/bin/python3 taskmtr.py --smoke
/usr/bin/python3 verificar_interface.py
/usr/bin/python3 check_controls.py
/usr/bin/python3 check_tasks.py
```

Os quatro últimos comandos exigem uma sessão gráfica. O quinto executa um processo de teste descartável com duas threads, testa escalonamento, afinidade, nice, gráficos e a bandeja quando conectada. O quarto testa temas, preferências, colunas e menus com cliques simulados em uma configuração temporária. O terceiro testa seleção, gráficos, busca, ordenação, pausa e retomada. O segundo faz um teste rápido. Abre a janela, coleta duas amostras, muda para Desempenho e fecha. Retorno 2 indica tempo excedido. Em CI Linux, use xvfb-run -a antes do comando com o pacote xvfb e xauth instalados. Teste manualmente tema claro e escuro, redimensionamento, gráficos, pausa e seleção de processos. Para testar encerramento, inicie um processo descartável com `sleep 300 & echo $!` e pesquise o PID exibido. Compare CPU e memória com top e free, observando intervalos e normalização. Confira a GPU com ferramentas do fabricante.

Validação em Linux Mint 27 com XFCE 4.20, GTK 3.24 e Intel HD 5500 via X11/RDP. Coleta real e testes gráficos executados no XFCE, incluindo restauração pela bandeja. Ações de processo testadas com processos descartáveis. Interface testada também em Weston com backend Wayland do GTK. O teste de bandeja Wayland simula o painel em um barramento privado. O Plasma foi testado com painel real e o GNOME sem extensão de bandeja. Os drivers AMD e NVIDIA ainda precisam de validação real.

Em uma sessão Wayland com dbus-run-session, teste a conexão da bandeja e a recuperação da janela com

```sh
GDK_BACKEND=wayland TASKMTR_PRIVATE_TEST_BUS=1 GIO_USE_VFS=local dbus-run-session -- python3 -B check_indicator.py
```

## Créditos e dependências

O pacote Linux x86-64 contém o código-fonte, a documentação, catálogos de tradução e duas extensões compiladas do Task Meter. A edição sem extensões usa o mesmo código Python. As bibliotecas gráficas são fornecidas pelo sistema.

| Origem | Papel | Licença ou referência |
|---|---|---|
| [Python Software Foundation](https://docs.python.org/3/license.html) | Python e biblioteca padrão | PSF License e avisos incluídos pelo projeto |
| [GTK](https://www.gtk.org/) e [GLib](https://docs.gtk.org/glib/) | Widgets, eventos, tema | família LGPL |
| [Pango](https://docs.gtk.org/Pango/) | Composição e medição de texto | família LGPL |
| [Rust](https://www.rust-lang.org/) | Biblioteca padrão do coletor opcional | Consulte RUST-NOTICES.txt |
| [PyGObject](https://pypi.org/project/PyGObject/) | Integração Python com GTK e GLib | LGPL |
| [Cairo](https://www.cairographics.org/) e [Pycairo](https://pypi.org/project/pycairo/) | Gráficos vetoriais | alternativas LGPL ou MPL, conforme o componente |
| [Kernel Linux](https://docs.kernel.org/filesystems/proc.html) | procfs, [discos](https://docs.kernel.org/admin-guide/iostats.html), [AMDGPU](https://docs.kernel.org/gpu/amdgpu/thermal.html) | interfaces do sistema, sem código do kernel incorporado |
| [NVIDIA](https://docs.nvidia.com/deploy/nvidia-smi/) | Consulta externa opcional | termos do fabricante |

A interface usa ainda GIO, GNU gettext e os catálogos de ícones do tema XFCE. São ferramentas externas do sistema o ss (iproute2), o systemctl e o loginctl (systemd). Os binários desses projetos não acompanham a distribuição. O projeto inclui os catálogos de mensagens do Task Meter.

## Alternativas para evolução

- [psutil](https://github.com/giampaolo/psutil) (BSD-3-Clause) facilita portabilidade e gerenciamento de processos. A leitura direta mantém o conjunto de dependências pequeno para Linux. libgtop e libproc2 são alternativas nativas para uma futura versão em C.
- GTK 4 com PyGObject ou Rust/gtk-rs permite modernizar a lista de processos. Qt e PySide6 também são opções, com uma pilha gráfica adicional. libxfce4ui e Xfconf são candidatos para diálogos e preferências específicas do XFCE.
- [DRM fdinfo](https://docs.kernel.org/gpu/drm-usage-stats.html) permite investigar uso por cliente em drivers compatíveis. Requer deduplicar clientes e lidar com permissões. [NVTOP](https://github.com/Syllo/nvtop) é referência para múltiplos fabricantes. Avaliar também intel_gpu_top, libdrm, AMD SMI e NVML conforme hardware, permissões e termos. Nenhum deles foi incorporado.
- Cairo atende ao histórico curto sem Matplotlib ou uma aplicação web.

## Publicação

Licença do código próprio em [LICENSE](LICENSE), GPL-3.0-or-later. Antes de publicar, confirme a identificação do titular, o contato do mantenedor do pacote e os avisos das versões distribuídas. Publique o código-fonte correspondente junto dos binários, incluindo os scripts de compilação.

## Comparação na aba Processos

Em uma sessão XFCE com bandeja ativa, execute cada cópia separadamente, na mesma resolução e com carga semelhante. Passe a pasta com taskmtr.py, o rótulo e a velocidade. Use o mesmo script para as duas versões.

```sh
for speed in normal high low
do
    python3 -B benchmark_processes.py . atual "$speed"
done
```

A janela abre em Processos com agrupamento, realce e todas as colunas. O teste ignora as três primeiras atualizações, mede os intervalos seguintes e usa um processo independente para ler smaps_rollup. A saída JSON inclui CPU do aplicativo, auxiliares encerrados e total em porcentagem de um processador lógico. O tempo da thread gráfica já faz parte do tempo do aplicativo. RSS, PSS e USS são medianas em MiB apenas do processo principal. As preferências do usuário ficam intactas.
