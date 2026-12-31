#!/bin/bash
# The pictures of "Made with Protobench": this project, open in the real page.
#
#   tools/pictures.sh FOLDER [NAME...]
#
# FOLDER is a build of the page, the folder web of Protobench after its
# scripts/web.sh. Each picture is taken in light and dark, in English and in
# Portuguese, in a browser with no window, and cut to the part that it shows.
# `playing` is the animation, which has no words and is one for all.
# With GPU=1 the browser draws with the graphics card, and it takes two minutes.
set -euo pipefail
cd "$(dirname "$0")/.."
web=$1; shift
names=${*:-plotter scope playing}

# The bench alone, and near: no parts to pick, no names, no measurements.
alone="wait 2; click 67 32; click 1157 32; click 1407 32"
near="wheel 700 330 -120; wait 1"

declare -A does cut
does[plotter]="click 1287 32; wait 1; click 938 669; wait 1; click 866 33; wait 32; shot it"
cut[plotter]=760x715+350+175
# Three of its four points are taken away, and the one left goes to D9.
does[scope]="$near; key o; wait 1; click 382 866; wait 1; click 426 826; wait 1; click 382 845; wait 1;
  click 436 805; wait 1; click 382 824; wait 1; click 436 784; wait 1; click 382 803; wait 1;
  wheel 440 700 120; wait 1; click 388 627; move 720 480; wait 3; shot it"
cut[scope]=800x715+330+175

one() {
  local name=$1 theme=$2 tongue=$3 out="build/pictures/$1-$2$3" dark=()
  [ "$theme" = dark ] && dark=(--dark)
  node tools/page.mjs --serve "$web" --size 1440x900 --seconds 0 --out "$out" "${dark[@]}" \
    --language "$([ -z "$tongue" ] && echo en || echo pt)" --do "$alone; $(echo ${does[$name]})" > "$out.txt" 2>&1 \
    || { cat "$out.txt"; return 1; }
  convert "$out/it.png" -crop "${cut[$name]}" +repage -quality 88 "docs/$name-$theme$tongue.webp"
}
# Twelve seconds of the bench playing, near the display and the lights.
playing() {
  local out=build/pictures/playing
  node tools/page.mjs --serve "$web" --size 1440x900 --seconds 0 --dark --out "$out" \
    --do "$alone; wheel 700 420 -400; move 200 860; wait 6; film 12 f"
  ffmpeg -v error -y -f concat -i "$out/f.txt" -loop 0 -c:v libwebp_anim -quality 55 \
    -vf "fps=12,crop=1090:560:310:130,scale=860:-2:flags=lanczos" docs/playing.webp
}
mkdir -p build/pictures
for name in $names; do
  if [ "$name" = playing ]; then playing; continue; fi
  waits=()
  for theme in light dark; do
    for tongue in "" -pt-BR; do one "$name" $theme "$tongue" & waits+=($!); done
  done
  for w in "${waits[@]}"; do wait "$w"; done
done
ls -l docs/*.webp
