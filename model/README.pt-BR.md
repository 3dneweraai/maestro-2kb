# O modelo, e como ele foi treinado

[English](README.md) · **Português**

Tudo o que o chip sabe sai desta pasta. Não há framework nenhum: a ida, a volta e o otimizador são numpy, em arquivos curtos o bastante para serem lidos.

| Arquivo | O que faz |
| --- | --- |
| [`prepare.py`](prepare.py) | Transforma duas coleções abertas de melodias em `data/tunes.txt` |
| [`tunes.py`](tunes.py) | As melodias como números, e quais delas o modelo nunca vê |
| [`net.py`](net.py) | O transformer nos números inteiros do chip, e o seu gradiente |
| [`train.py`](train.py) | Treina e escreve `weights.npz` |
| [`export.py`](export.py) | Escreve os pesos no fim de `maestro.c` |
| [`maestro.py`](maestro.py) | A referência: compõe em Python, nota por nota, o que o chip tem que tocar |
| [`score.py`](score.py), [`markov.py`](markov.py) | O quanto ele sabe o que vem depois, ao lado de tabelas de contagens |
| [`copied.py`](copied.py) | Se ele compõe ou copia |

## Treine com as suas músicas

Um comando treina do zero e escreve os pesos em `maestro.c`. Leva alguns minutos em um notebook:

```sh
make tools                      # o container com tudo, uma vez só
make train TUNES=minhas-musicas.txt
make                            # maestro.hex
make prove                      # o chip toca o que a referência compõe
```

`minhas-musicas.txt` tem uma música em cada linha, em seis campos:

```
quem | título | major ou minor | compasso | semicolcheias do compasso antes de começar | notas
eu | A chaleira | major | 4/4 | 0 | C4:4 E4:4 G4:8 A4:4 G4:4 E4:8
```

- Uma nota é o nome dela, a oitava e quantas semicolcheias dura: `F#4:2`. Os nomes são letras: C é dó, D é ré, e assim por diante. `R:4` é uma pausa. As durações são 1, 2, 3, 4, 6, 8, 12 ou 16.
- As notas vão de A3 a A5. Passe cada música para dó maior (`major`) ou lá menor (`minor`): são poucos pesos, e eles não devem ser gastos com a mesma coisa em doze tons.
- O compasso é 4/4, 3/4 ou 6/8. Uma música que começa com uma semínima antes do compasso, em 4/4, começa em 12.
- Um décimo das músicas fica de fora para fazer escolhas, e um décimo para a palavra final. Algumas centenas de músicas são um bom começo: com menos, ele decora.

## Com o que ele aprendeu

| Coleção | Músicas usadas | Licença |
| --- | --- | --- |
| [Bach Chorales](https://archive.ics.uci.edu/dataset/25/bach+chorales), do UCI Machine Learning Repository: as melodias de corais de J. S. Bach | 97 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [Open Hymnal Project](https://openhymnal.org/), edição 2026.11: só as músicas que o arquivo marca como "copyright: public domain" | 292 | domínio público |

`prepare.py` lê as duas, confere pelo SHA-256 que cada arquivo é aquele para o qual foi escrito, tira a melodia, passa para dó maior ou lá menor e conta o tempo em semicolcheias. O que não cabe, como outro compasso ou uma tercina, fica de fora inteiro, e o programa diz quantas ficaram e por quê. `data/tunes.txt` é o que sai: uma adaptação das duas coleções, sob CC BY 4.0. Para fazer de novo:

```sh
python3 model/prepare.py --fetch
```

Coleções maiores de música popular foram examinadas e ficaram de fora, porque as condições delas não permitem este uso.

## Como ele é treinado

**Na aritmética em que roda.** O chip tem números inteiros de 8 e 16 bits. O treino usa essa mesma aritmética na ida, com os arredondamentos e as paradas em ±127, e na volta passa o gradiente como se não houvesse arredondamento. Assim nada é convertido no fim, e nada piora no caminho até o chip.

**Um passo para cada nota, e não dois.** Uma nota entra como a soma de três linhas: a altura, a duração e o lugar no compasso em que a próxima cai. O que sai escolhe a próxima altura. Depois a linha dessa altura é somada, e a duração é escolhida sabendo dela.

**Um softmax na base dois.** Os pontos são em dezesseis avos de uma metade: uma opção com 16 pontos a menos pesa a metade. O chip precisa de uma tabela de 16 números e um deslocamento de bits, e de nenhum `exp`.

**Sem normalização.** Os valores param em ±127, e um peso de 64 é 1,0. O modelo aprendeu a viver dentro disso.
