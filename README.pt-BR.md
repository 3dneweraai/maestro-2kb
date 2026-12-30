# Maestro 2KB

[English](README.md) · **Português**

**Um Arduino Uno que compõe música com um transformer, nota por nota, e toca enquanto pensa.**

[**▶ Rode no navegador**](https://paginas.leandroferreira.me/protobench/?open=3dneweraai/maestro-2kb), sem placa, sem conta e sem instalar nada.

[![CI](https://github.com/3dneweraai/maestro-2kb/actions/workflows/ci.yml/badge.svg)](https://github.com/3dneweraai/maestro-2kb/actions/workflows/ci.yml)
[![Código: MIT ou Apache-2.0](https://img.shields.io/badge/c%C3%B3digo-MIT%20ou%20Apache--2.0-blue)](#licenças)
[![Hardware: CERN-OHL-P-2.0](https://img.shields.io/badge/hardware-CERN--OHL--P--2.0-blue)](LICENSE-CERN-OHL-P)

O chip tem 2.048 bytes de memória e só multiplica um byte por outro. Nele roda, em tamanho pequeno, o que está por trás dos grandes modelos de linguagem: embeddings, duas camadas de autoatenção com cache de chaves e valores, neurônios, um softmax e um sorteio. Ele aprendeu com melodias de corais de Bach e de hinos antigos, e nenhuma música está gravada nele.

- **Veja para onde ele olha.** O display desenha a melodia e, embaixo de cada nota, quanta atenção ela recebeu. Uma fita de oito luzes mostra o mesmo para as últimas notas.
- **Toque com ele.** Toque uma frase no teclado e ele continua dali.
- **Gire o botão**, do comportado ao maluco.
- **Ensine.** Dois botões, *mais assim* e *menos assim*, dão cada um um passo de gradiente de verdade, dentro do chip. O que ele aprendeu fica guardado sem energia.
- **Digite um número** na porta serial para ouvir a música daquele número. Com o botão giratório no mesmo lugar, e sem nada ensinado, é a mesma música em qualquer máquina.

## Em números

| | |
| --- | --- |
| Pesos de 8 bits, na flash | <!--n:weights-->14.147<!--/n--> |
| O programa inteiro, com eles | <!--n:flash-->21.464<!--/n--> bytes, <!--n:flash_percent-->66<!--/n-->% da flash |
| Memória: variáveis | <!--n:variables-->1.361<!--/n--> bytes |
| Memória: a pilha, no ponto mais fundo | <!--n:stack-->203<!--/n--> bytes |
| Memória que nunca é usada | <!--n:free-->484<!--/n--> bytes |
| Tempo para pensar uma nota | <!--n:ms-->20,6<!--/n--> ms em média, <!--n:ms_most-->23,9<!--/n--> ms no máximo, a 16 MHz |
| Do que ele se lembra | 32 notas |

Ninguém digitou esses números. `make numbers` mede tudo no [simavr](https://github.com/buserror/simavr), que imita um ATmega328P instrução por instrução, e escreve aqui.

## Como um transformer cabe em 2 KB

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/model-dark-pt-BR.svg">
  <img alt="Uma nota é a soma da sua altura, da sua duração e do seu lugar no compasso. Ela passa duas vezes por atenção e neurônios. O que sai escolhe a próxima altura e, depois, a duração." src="docs/model-light-pt-BR.svg">
</picture>

**Uma nota é um passo só, e não dois.** A altura, a duração e o lugar no compasso entram juntos, em uma linha de 32 números. Assim, lembrar 32 notas custa 32 linhas, e o modelo pensa uma vez para cada nota que você ouve.

**Os pesos ficam na flash.** Na memória fica só o que muda, e a maior parte disso é o que a atenção guarda: para cada uma das 32 notas, em cada camada, uma etiqueta pela qual ela é encontrada e o que ela tem a dizer.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/memory-dark-pt-BR.svg">
  <img alt="Um mapa dos 2.048 bytes do chip, um quadrado para cada: metade é a memória da atenção, e quase um quarto nunca é usado." src="docs/memory-light-pt-BR.svg">
</picture>

**Ele foi treinado na aritmética em que roda.** Nenhum número com vírgula chega ao chip, e nada é convertido no fim: o treino já usa os números inteiros do chip, com seus arredondamentos e limites.

**O softmax é na base dois.** Uma opção com 16 pontos a menos pesa a metade. Então o `exp` vira uma tabela de 16 números e um deslocamento de bits.

Esta é a atenção trabalhando. Para escolher a nota laranja, cada cabeça olhou para trás na frase, e não para as mesmas notas:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/attention-dark-pt-BR.svg">
  <img alt="Uma frase que ele compôs e, embaixo de cada nota, quanto cada uma das duas cabeças olhou para ela." src="docs/attention-light-pt-BR.svg">
</picture>

Está tudo em [`maestro.c`](maestro.c), em C comum, com um laço em assembly. Comece por `think`; `attend` é a atenção, em cerca de 30 linhas.

## A atenção vale a pena?

Quanta certeza cada um tem da próxima nota, em <!--n:tunes_last-->43<!--/n--> músicas que não foram usadas para aprender nem para escolher nada. Em bits por nota, altura e duração juntas. Menos é melhor.

| | Bits por nota |
| --- | --- |
| **Maestro, como está no chip** | **<!--n:bits-->3,47<!--/n-->** |
| O mesmo modelo, treinado com uma atenção que só vê a última nota | <!--n:bits_without-->3,69<!--/n--> |
| A melhor cadeia de Markov entre as 12 testadas, sem limite de memória | <!--n:bits_markov-->3,96<!--/n--> |
| Maestro com a atenção desligada depois do treino | <!--n:bits_shut-->4,66<!--/n--> |

**Ele copia?** O maior trecho que uma música dele tem em comum com alguma das que estudou é, no caso do meio, de <!--n:copied_median-->6<!--/n--> notas, e de no máximo <!--n:copied_most-->9<!--/n--> em 100 músicas. Em músicas reais que ele nunca viu, é de <!--n:copied_real_median-->6<!--/n-->, e de no máximo <!--n:copied_real_most-->8<!--/n-->.

**A música é boa?** Ele mantém o tempo, fica no tom e quase sempre soa como um hino simples. Não tem um plano para a música inteira e, de vez em quando, divaga. A música de abertura, a número 1531, foi escolhida por nós entre as 3.000 primeiras. As seguintes vêm como vierem.

## A prova

Um programa quase certo também toca notas. Por isso existe uma [referência](model/maestro.py), escrita a partir da descrição e não do C, e cada nota do chip é comparada com ela: a altura, a duração e a chance que cada uma tinha.

```sh
git clone https://github.com/3dneweraai/maestro-2kb
cd maestro-2kb
make tools    # um container com o compilador, o simavr e o numpy, uma vez só
make prove
```

No simavr, <!--n:notes_proved-->627<!--/n--> notas em <!--n:runs_proved-->10<!--/n--> execuções são todas iguais: o botão giratório de uma ponta à outra, botões apertados durante a música, frases no teclado, e o assembly contra o C comum.

`make taste` prova os dois botões. Três ouvintes que são programas, cada um com seu gosto, ensinam oito chips cada um, e a música tem que ir para o lado deles.

**O que ainda não está provado:** ninguém rodou em um Uno de verdade. Se você rodar, [conte](https://github.com/3dneweraai/maestro-2kb/issues) o que ouviu.

## Monte de verdade

Um Arduino Uno, um buzzer passivo, um display SSD1306 de 128×64 com I²C, uma fita de oito luzes WS2812, um teclado 4×4, um potenciômetro de 10 kΩ, três botões e dois resistores, de 100 Ω e de 470 Ω.

| Pino | Vai para |
| --- | --- |
| D9 | o buzzer, por 100 Ω |
| D6 | os dados da fita, por 470 Ω |
| A4, A5 | SDA e SCL do display |
| A0 | a perna do meio do potenciômetro |
| A1, A2, D12 | os botões *mais*, *menos* e *próxima*, ao GND |
| D2, D3, D4, D5 | as linhas do teclado, de cima para baixo |
| D7, D8, D10, D11 | as colunas, da esquerda para a direita |

O `maestro.hex` está pronto para ser gravado. Para compilar na IDE do Arduino, coloque `maestro.c` em uma pasta chamada `maestro`, com o nome `maestro.ino`.

## Ensine a sua música

```sh
make train TUNES=minhas-musicas.txt
```

Ele treina do zero em alguns minutos em um notebook, só com numpy, e escreve os pesos em `maestro.c`. Em [`model/`](model/README.md) (em inglês) está como escrever uma música e de onde vieram as que ele estudou.

## Trabalhos anteriores

O Maestro não é o primeiro transformer nesse chip. O [arduino-nano-lm](https://github.com/nejdetkadir/arduino-nano-lm) inventa nomes de lugares turcos em um Arduino Nano, conferido bit a bit com a referência na placa real. O [UnoLM](https://github.com/simply-ac3/UnoLM) põe um assistente com pesos de 3 bits em um Uno. Os dois vieram antes, os dois são abertos e vale a pena ler os dois.

## Licenças

- O código: [MIT](LICENSE-MIT) ou [Apache-2.0](LICENSE-APACHE), como preferir.
- O circuito: [CERN-OHL-P-2.0](LICENSE-CERN-OHL-P).
- As melodias em `model/data`: CC BY 4.0. [De onde vieram](model/README.md#what-it-learned-from).

A bancada foi feita com o [Protobench](https://github.com/3dneweraai/protobench), um simulador aberto de circuitos e firmware em 3D.
