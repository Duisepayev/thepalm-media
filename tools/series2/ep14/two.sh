# two.sh clip va vb out d0 gap
c=$1;a=$2;b=$3;o=$4;d0=$5;gap=$6;mn=$7
d1=$(ffprobe -v error -show_entries format=duration -of csv=p=0 $a); d2=$(ffprobe -v error -show_entries format=duration -of csv=p=0 $b)
s2=$(python3 -c "print(max($mn,$d0+$d1+$gap))")
T=$(python3 -c "print(max(5.04,$s2+$d2+0.4))"); P=$(python3 -c "print(max(0,$T-5.04))"); m1=$(python3 -c "print(int($d0*1000))"); m2=$(python3 -c "print(int($s2*1000))")
ffmpeg -loglevel error -y -i $c -i $a -i $b -filter_complex "[0:v]tpad=stop_mode=clone:stop_duration=$P[v];[0:a]volume=0,apad[a0];[1:a]adelay=$m1:all=1,apad[a1];[2:a]adelay=$m2:all=1,apad[a2];[a0][a1][a2]amix=inputs=3:normalize=0[a]" -map '[v]' -map '[a]' -t $T -c:v libx264 -pix_fmt yuv420p -crf 20 -c:a aac -b:a 160k $o; echo $o $T
