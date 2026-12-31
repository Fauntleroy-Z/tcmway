#!/bin/sh
# Regenerate only the public web delivery sizes. The downloaded originals, OG,
# feed artwork and inline full-size comics continue to use their source files.
# Built with libwebp 1.6.0. This is a local maintenance command, not a CI dependency.
set -eu
cd "$(dirname "$0")/../images"
command -v cwebp >/dev/null
mkdir -p mobile
encode() {
    input=$1
    output=mobile/$2.webp
    width=$3
    quality=$4
    cwebp -quiet -mt -m 6 -q "$quality" -resize "$width" 0 -metadata none "$input" -o "$output"
}
encode comic-78-bw.webp snow-224 224 88
encode comic-78-bw.webp snow-336 336 88
encode comic-80-bw.webp dongzhi-224 224 88
encode comic-80-bw.webp dongzhi-336 336 88
encode comic-79-bw.webp fluids-448 448 89
encode comic-79-bw.webp fluids-560 560 89
encode brand/logo-east-inner-podcast.webp east-inner-310 310 91
encode ollie-corner/ollie-gold.png ollie-210 210 93
encode ollie-corner/wallpapers/dongzhi-2026-desktop.png winter-1024 1024 90
for name in dunhuang wudang chengdu lhasa anguo qingchengshan bozhou nanyang changan samarkand; do
    encode "brand/journeys/$name.jpg" "$name-800" 800 82
done
