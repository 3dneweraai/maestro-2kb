# The model, and how it was trained

**English** · [Português](README.pt-BR.md)

Everything the chip knows comes out of this folder. There is no framework in
it: the forward pass, the backward pass and the optimizer are numpy, in files
short enough to be read.

| File | What it does |
| --- | --- |
| [`prepare.py`](prepare.py) | Turns two open collections of melodies into `data/tunes.txt` |
| [`tunes.py`](tunes.py) | The melodies as numbers, and which of them the model never sees |
| [`net.py`](net.py) | The transformer in the whole numbers of the chip, and its gradient |
| [`train.py`](train.py) | Trains it, and writes `weights.npz` |
| [`export.py`](export.py) | Writes the weights at the end of `maestro.c` |
| [`maestro.py`](maestro.py) | The reference: composes in Python, note by note, what the chip has to play |
| [`score.py`](score.py), [`markov.py`](markov.py) | How well it knows what comes next, beside tables of counts |
| [`copied.py`](copied.py) | Whether it composes or copies |

## Train it on your own tunes

One command trains it from nothing, writes the weights into `maestro.c`, and
takes some minutes on a laptop:

```sh
make tools                      # the container with everything, once
make train TUNES=my-tunes.txt
make                            # maestro.hex
make prove                      # the chip plays what the reference composes
```

`my-tunes.txt` has a tune on each line, in six fields:

```
who | title | major or minor | meter | sixteenths of the bar before it starts | notes
me | The kettle | major | 4/4 | 0 | C4:4 E4:4 G4:8 A4:4 G4:4 E4:8
```

- A note is its name, its octave and how many sixteenths it lasts: `F#4:2`.
  `R:4` is a rest. Lengths are 1, 2, 3, 4, 6, 8, 12 or 16.
- Notes go from A3 to A5. Move each tune to C major or A minor: the few weights
  there are should not be spent on the same thing in twelve keys.
- The meter is 4/4, 3/4 or 6/8. A tune that starts with one quarter before the
  bar, in 4/4, starts at 12.
- A tenth of the tunes is kept out to choose by, and a tenth for the last word.
  Some hundreds of tunes are a good start: with fewer it learns them by heart.

## What it learned from

| Collection | Tunes used | License |
| --- | --- | --- |
| [Bach Chorales](https://archive.ics.uci.edu/dataset/25/bach+chorales), UCI Machine Learning Repository: the melodies of chorales by J. S. Bach | 97 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [Open Hymnal Project](https://openhymnal.org/), edition 2026.11: only the tunes the file marks "copyright: public domain" | 292 | public domain |

`prepare.py` reads both, checks that each file is the one it was written for by
its SHA-256, takes the melody, moves it to C major or A minor and counts time in
sixteenths. What does not fit, such as another meter or a triplet, is left out
whole, and the program says how many and why. `data/tunes.txt` is what comes
out: an adaptation of both collections, under CC BY 4.0. To make it again:

```sh
python3 model/prepare.py --fetch
```

Larger collections of folk tunes were looked at and left out, for their terms
do not allow this use.

## How it is trained

**In the arithmetic it runs in.** The chip has whole numbers of 8 and 16 bits.
Training runs that very arithmetic forward, with its rounding and its stops at
±127, and passes the gradient through as if the rounding were not there. So
nothing is converted at the end, and nothing gets worse on the way to the chip.

**One step for each note, and not two.** A note goes in as the sum of three
rows: its pitch, its length, and the place in the bar where the next one falls.
What comes out chooses the next pitch. Then the row of that pitch is added, and
the length is chosen knowing it.

**A softmax in base two.** Scores are in sixteenths of a halving: a choice whose
score is 16 lower weighs half. The chip needs a table of 16 numbers and a shift,
and no `exp`.

**No normalization.** Values stop at ±127, and a weight of 64 is 1.0. The model
learned to live inside that.
