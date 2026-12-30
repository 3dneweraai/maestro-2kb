# Maestro 2KB

A transformer that composes music, note by note, inside an Arduino Uno, and plays it while it thinks.

[Run it in your browser](https://paginas.leandroferreira.me/protobench/?open=3dneweraai/maestro-2kb), with no hardware and nothing to install.

It is the thing itself, and small: embeddings, two layers of self-attention with a cache of keys and values, neurons, a softmax and a die, in whole numbers of 8 bits, in a chip with 2048 bytes of memory. It was trained from nothing on the melodies of Bach chorales and old hymn tunes. Every note the chip plays is compared with a reference on a computer, and they are the same.

- [`maestro.c`](maestro.c) is all of the program. Start at `think`.
- [`model/`](model/README.md) is how it was trained, on what, and how to train it on tunes of your own.
- `make tools && make prove` runs it in simavr and compares every note.

It has not been tried on a real Uno yet, only in two simulators.

## Licenses

The code is under [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE), as you like. The circuit is under [CERN-OHL-P-2.0](LICENSE-CERN-OHL-P). The melodies in `model/data` are under CC BY 4.0: [where they come from](model/README.md#what-it-learned-from).
