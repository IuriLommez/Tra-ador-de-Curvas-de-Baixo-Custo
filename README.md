# Traçador de Curvas I-V de Baixo Custo

Códigos-fonte do traçador de curvas I-V de baixo custo para fins didáticos, desenvolvido como Trabalho de Conclusão de Curso em Engenharia Elétrica no Instituto Federal de Educação, Ciência e Tecnologia do Norte de Minas Gerais (IFNMG), *Campus* Montes Claros.

- **Autor:** Iuri Matheus Alencar Lommez
- **Orientadora:** Prof. Me. Patrícia Teixeira Sampaio
- **Coorientador:** Eng. Me. Wesley Oliveira Maia

O sistema levanta a curva corrente-tensão (I-V) e a curva potência-tensão (P-V) de módulos fotovoltaicos de baixa potência. Ele é formado por um protótipo com carga resistiva chaveada por relés, controlado por um Arduino Mega 2560, e por um aplicativo em Python que recebe os dados, traça as curvas e permite compará-las com o modelo teórico do módulo.

## Arquivos

| Arquivo | Descrição |
|---|---|
| `Tracador_Arduino.ino` | Firmware do Arduino Mega 2560: menu no display LCD, chaveamento das cargas, leitura de tensão e corrente e envio dos pontos pela porta serial. |
| `APP_Tracador_de_Curvas.py` | Aplicativo de aquisição e análise: recebe os pontos do Arduino, traça as curvas I-V e P-V, gera a curva teórica e faz a correção entre condições de ensaio e condições padrão de teste (STC). |

## Hardware

- Arduino Mega 2560
- 13 relés para o chaveamento das cargas (pinos 23 a 47, ímpares) e 1 relé de força (pino 22)
- Resistores de cimento de 5 W como carga
- Sensor de corrente ACS712 de 20 A, na entrada analógica A0
- Divisor de tensão para até cerca de 50 V, na entrada analógica A1
- Display LCD 16x2 com módulo I2C (endereço 0x27)
- Botões de navegação nos pinos 8 (esquerda), 9 (direita), 10 (selecionar) e 11 (voltar)

**Limites de operação:** tensão de circuito aberto de até 28 V e corrente de curto-circuito de até 10 A. O firmware bloqueia o ensaio quando os valores configurados ou a tensão medida ultrapassam esses limites. Isso atende módulos de 36 células; módulos de 60 ou 72 células têm tensão de circuito aberto acima do limite.

## Firmware (Arduino)

1. Instale a [Arduino IDE](https://www.arduino.cc/en/software).
2. Instale a biblioteca **LiquidCrystal I2C** pelo Gerenciador de Bibliotecas. A biblioteca `Wire` já vem com a IDE.
3. Abra `Tracador_Arduino.ino`, selecione a placa **Arduino Mega 2560** e a porta correta, e carregue o código.

Funções disponíveis no menu do display:

- **Traçar curva:** executa a sequência de chaveamento e mede tensão e corrente em cada carga.
- **Mostrar dados:** exibe no display os pontos da última curva medida.
- **Alterar Voc / Alterar Isc:** configura os valores do módulo, usados na verificação de segurança antes do ensaio.
- **Velocidade:** define o tempo entre chaveamentos (0,2 s, 1 s ou 5 s).

**Calibração:** os fatores de conversão ficam nas funções `lerCorrente()` e `lerTensao()` (variáveis `sensitivity` e `offsetVoltage` para o sensor de corrente e o fator de escala do divisor de tensão). Ajuste esses valores comparando as leituras do traçador com as de um multímetro.

## Aplicativo (Python)

### Requisitos

- Python 3
- Tkinter (já incluído na maioria das instalações do Python)
- Bibliotecas `matplotlib` e `pyserial`:

```bash
pip install matplotlib pyserial
```

Sem o `pyserial`, o aplicativo abre normalmente, mas o modo de conexão serial fica indisponível.

### Execução

```bash
python APP_Tracador_de_Curvas.py
```

### Modos de operação

- **Conexão Serial (Arduino):** recebe os pontos do traçador em tempo real.
- **Inserção Manual de Pontos:** permite digitar pares de tensão e corrente medidos com outro instrumento, como um multímetro.
- **Curva STC (Modelo de Diodo Único):** gera a curva teórica do módulo a partir dos parâmetros do modelo (corrente fotogerada, corrente de saturação, fator de idealidade, temperatura e número de células em série).
- **Correção G/T:** translada a curva teórica para outras condições de irradiância e temperatura de célula.
- **Correção Medição para STC:** translada uma curva medida para as condições padrão de teste.

Em todos os modos, o aplicativo identifica o ponto de máxima potência. Também é possível salvar e carregar curvas em arquivos JSON, comparar duas curvas no mesmo gráfico e exportar os gráficos em PNG, PDF ou SVG.

### Protocolo serial

A comunicação usa 9600 baud. O Arduino envia `I` no início da varredura, uma linha `V=<tensão>,I=<corrente>` para cada ponto e `T` no final.

### Executável para Windows

Para usar o aplicativo em computadores sem Python, é possível gerar um executável com o PyInstaller:

```bash
pip install pyinstaller
pyinstaller --onefile --windowed APP_Tracador_de_Curvas.py
```

O arquivo `.exe` é criado na pasta `dist`.

## Como citar

LOMMEZ, I. M. A. **Traçador de curvas de baixo custo: códigos-fonte do firmware Arduino e do aplicativo Python**. 2026. Repositório GitHub. Disponível em: <https://github.com/IuriLommez/Tra-ador-de-Curvas-de-Baixo-Custo>.
