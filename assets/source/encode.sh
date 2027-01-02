# encode.sh NAME-FORM THEME CRF : turns a film into a looping picture
# Kept easy to decode, so several films can play at once; a full picture every 40 frames lets a scene resume quickly.
EASY="-enable-cdef 0 -enable-restoration 0 -auto-alt-ref 0 -aom-params enable-masked-comp=0:enable-diff-wtd-comp=0:enable-interinter-wedge=0:enable-dist-wtd-comp=0:enable-ref-frame-mvs=0:enable-warped-motion=0:enable-obmc=0:enable-interintra-comp=0:enable-global-motion=0:max-reference-frames=3:enable-onesided-comp=0:reduced-reference-set=1"
set -e; f=$1; th=$2; crf=$3; read w h < t/$f.size || true
if [ $th = dark ]; then L="lutrgb=r='val*224/255':g=0:b=0"; else L="lutrgb=r='(255-val)*224/255':g=0:b=0"; fi
# enc CROP NAME: colours the grey film, black and red or red and black, and packs it as AVIF.
enc(){ ffmpeg -y -loglevel error -f rawvideo -pix_fmt gray -s ${w}x$h -r 30 -i t/$f.gray -vf "${1}format=gbrp,$L,scale=out_color_matrix=bt709:out_range=pc,format=yuv444p" -color_range pc -colorspace bt709 -color_primaries bt709 -color_trc iec61966-2-1 -c:v libaom-av1 -crf $crf -b:v 0 -cpu-used 6 -row-mt 1 -tiles 1x1 -g 40 -threads 4 $EASY -loop 0 -f avif out/$2-$th.avif; }
# The line of time is cut into four pictures, one for each company.
if [ ${f%%-*} = time ]; then for k in 0 1 2 3; do enc "crop=iw/4:ih:$k*iw/4:0," time$((k+1))-${f#*-}; done; else enc "" $f; fi
