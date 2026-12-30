# Everything maestro is made and proved with, at the versions its numbers were
# measured with: avr-gcc 14.2, avr-libc 2.2.1, simavr 1.6, Python with numpy.
#
#     make tools
FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc-avr avr-libc binutils-avr \
    gcc libc6-dev make libsimavr-dev libelf-dev zlib1g-dev libzstd-dev \
    python3 python3-numpy libopenblas0-pthread
WORKDIR /work
