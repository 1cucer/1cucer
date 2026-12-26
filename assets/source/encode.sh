# enc.sh NAME-FORM THEME CRF : turns a film into a looping picture
set -e; f=$1; th=$2; crf=$3; read w h < t/$f.size || true
if [ $th = dark ]; then L="lutrgb=r='val*231/255':g='val*20/255':b='val*25/255'"; else L="lutrgb=r='(255-val)*231/255':g='(255-val)*20/255':b='(255-val)*25/255'"; fi
enc(){ ffmpeg -y -loglevel error -f rawvideo -pix_fmt gray -s ${w}x$h -r 20 -i t/$f.gray -vf "${1}format=gbrp,$L,scale=out_color_matrix=bt709:out_range=pc,format=yuv444p" -color_range pc -colorspace bt709 -color_primaries bt709 -color_trc iec61966-2-1 -c:v libaom-av1 -crf $crf -b:v 0 -cpu-used 6 -row-mt 1 -tiles 2x2 -g 240 -threads 4 -loop 0 -f avif out/$2-$th.avif; }
if [ ${f%%-*} = time ]; then for k in 0 1 2 3; do enc "crop=iw/4:ih:$k*iw/4:0," time$((k+1))-${f#*-}; done; else enc "" $f; fi
