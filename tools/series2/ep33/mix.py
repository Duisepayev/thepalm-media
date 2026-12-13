import sys,subprocess
def dur(f): return float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f]))
def mix(clip,voices,out,d0=0.15,gap=0.2,tail=0.3):
    t=d0; starts=[]
    for v in voices: starts.append(t); t+=dur(v)+gap
    import os; T=max(t-gap+tail, float(os.environ.get("MINT","5.0"))); cd=dur(clip); k=max(1.0,T/cd)
    ins=['-i',clip]; fl=f"[0:v]setpts={k:.4f}*PTS[v];[0:a]volume=0,atempo={1/k if k>1 else 1:.4f},apad[a0];"
    mixin='[a0]'
    for i,(v,s) in enumerate(zip(voices,starts)):
        ins+=['-i',v]; fl+=f"[{i+1}:a]adelay={int(s*1000)}:all=1,apad[a{i+1}];"; mixin+=f'[a{i+1}]'
    fl+=f"{mixin}amix=inputs={len(voices)+1}:normalize=0[a]"
    subprocess.run(['ffmpeg','-loglevel','error','-y',*ins,'-filter_complex',fl,'-map','[v]','-map','[a]','-t',f'{T:.3f}','-c:v','libx264','-pix_fmt','yuv420p','-crf','20','-c:a','aac','-b:a','160k','-r','30',out],check=True)
    print(out,round(T,2),'slow',round(k,2))
a=sys.argv[1:]; mix(a[0],a[2:],a[1])
