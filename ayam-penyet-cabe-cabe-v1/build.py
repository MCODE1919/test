import subprocess, sys, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter
SRC, OUT, D = sys.argv[1], sys.argv[2], sys.argv[3]
BLACK='/usr/share/fonts/opentype/inter/InterDisplay-Black.otf'
XB='/usr/share/fonts/opentype/inter/InterDisplay-ExtraBold.otf'
RED=(227,30,36); YEL=(255,210,0); WHITE=(255,255,255); INK=(20,20,20)

def label(name, lines, size, fg, bg, font=BLACK, pad=(44,26), radius=28, rot=0, shadow=True):
    f=ImageFont.truetype(font,size)
    boxes=[f.getbbox(l) for l in lines]
    lh=int(size*1.08); w=max(b[2]-b[0] for b in boxes)+2*pad[0]; h=lh*len(lines)+2*pad[1]
    m=40; im=Image.new('RGBA',(w+2*m,h+2*m),(0,0,0,0))
    if shadow:
        sh=Image.new('RGBA',im.size,(0,0,0,0)); ImageDraw.Draw(sh).rounded_rectangle([m+8,m+12,m+w+8,m+h+12],radius,fill=(0,0,0,150))
        im=Image.alpha_composite(im,sh.filter(ImageFilter.GaussianBlur(10)))
    d=ImageDraw.Draw(im); d.rounded_rectangle([m,m,m+w,m+h],radius,fill=bg+(255,))
    for i,l in enumerate(lines):
        b=f.getbbox(l); tw=b[2]-b[0]
        d.text((m+(w-tw)/2-b[0], m+pad[1]+i*lh-int(size*0.06)), l, font=f, fill=fg)
    if rot: im=im.rotate(rot,resample=Image.BICUBIC,expand=True)
    p=f'{D}/{name}.png'; im.save(p); return p

# (png, t_in, t_out, y_center)
B=[0.39+0.4296*i for i in range(40)]  # beat grid ~140bpm
T=[
 (label('hook1',['BILA GENG'],96,INK,YEL,rot=-3), 0.10, 2.96, 300),
 (label('hook2',['DAH LAPAR...'],110,WHITE,RED,rot=2), 0.82, 2.96, 450),
 (label('c1',['✓ AYAM PENYET'],86,INK,YEL,rot=-2), 2.97, 4.68, 1400),
 (label('c2',['✓ SAMBAL PEDAS'],86,WHITE,RED,rot=2), 4.69, 6.40, 1400),
 (label('c3',['✓ AIR SEJUK'],86,INK,YEL,rot=-2), 6.41, 8.11, 1400),
 (label('c4',['✓ GENG PALING KAMCING'],70,WHITE,RED,rot=2), 8.12, 9.93, 1400),
 (label('end1',['MISI KENYANG:'],84,INK,WHITE,rot=-2), 10.10, 13.95, 300),
 (label('end2',['BERJAYA ✓'],118,INK,YEL,rot=2), 10.69, 13.95, 445),
 (label('end3',['AYAM PENYET','CABE-CABE'],74,WHITE,RED,font=BLACK), 11.12, 13.95, 1520),
 (label('end4',['Tag geng makan korang!'],50,INK,WHITE,font=XB,pad=(34,18),radius=40), 11.98, 13.95, 1720),
]
DUR=13.95; CUT=9.94
inputs=['-i',SRC]
for p,_,_,_ in T: inputs+=['-loop','1','-framerate','30','-t',f'{DUR}','-i',p]
pulse=lambda t0,per: f"(1+0.055*exp(-9*mod(t-{t0},{per})))"
fc=[]
# A: eating footage, grade + beat pulse zoom (every 2 beats)
fc.append(f"[0:v]trim=0:{CUT},setpts=PTS-STARTPTS,fps=30,eq=saturation=1.22:contrast=1.07:brightness=0.015:gamma=0.98,colorbalance=rm=0.04:gm=0.01:bm=-0.04:rh=0.03:bh=-0.03,unsharp=5:5:0.5,"
          f"scale=w='trunc(1080*1.04*{pulse(0.39,0.8592)}/2)*2':h='trunc(1920*1.04*{pulse(0.39,0.8592)}/2)*2':eval=frame,crop=1080:1920:(iw-1080)/2:(ih-1920)/2,setsar=1[A]")
# B: group photo, blurred fill + framed foreground slow zoom
fc.append(f"[0:v]trim={CUT}:{DUR},setpts=PTS-STARTPTS,fps=30,crop=1080:808:0:556,eq=saturation=1.18:contrast=1.06:brightness=0.02,colorbalance=rm=0.03:bm=-0.03,split[b1][b2]")
fc.append("[b1]scale=2570:1920,crop=1080:1920,gblur=sigma=40,eq=brightness=-0.12[bg]")
fc.append("[b2]scale=w='trunc(1000*(1.0+0.02*t)/2)*2':h=-2:eval=frame,pad=iw+16:ih+16:8:8:white[fg]")
fc.append("[bg][fg]overlay=x=(W-w)/2:y=(H-h)/2-20:eval=frame,setsar=1[Bn]")
# punch-in on B start
fc.append("[Bn]scale=w='trunc(1080*(1+0.18*exp(-10*t))/2)*2':h='trunc(1920*(1+0.18*exp(-10*t))/2)*2':eval=frame,crop=1080:1920:(iw-1080)/2:(ih-1920)/2,setsar=1[B]")
fc.append("[A][B]concat=n=2:v=1:a=0,fade=t=in:st=0:d=0.12[v0]")
# white flash at cut
fc.append(f"color=white:s=1080x1920:r=30:d={DUR},format=rgba,colorchannelmixer=aa=0.85,fade=t=in:st={CUT-0.08}:d=0.08:alpha=1,fade=t=out:st={CUT}:d=0.18:alpha=1[fl]")
fc.append(f"[v0][fl]overlay=enable='between(t,{CUT-0.1},{CUT+0.2})'[v1]")
last='v1'
for i,(p,a,b,yc) in enumerate(T, start=1):
    s=f"(1-0.45*exp(-11*max(0,t-{a}))*cos(15*max(0,t-{a})))"
    fc.append(f"[{i}:v]format=rgba,setpts=PTS-STARTPTS,trim=0:{b},setpts=PTS-STARTPTS+0/TB,"
              f"fade=t=out:st={b-0.12}:d=0.12:alpha=1,"
              f"scale=w='max(2,trunc(iw*{s}/2)*2)':h='max(2,trunc(ih*{s}/2)*2)':eval=frame[t{i}]")
    nxt=f"v{i+1}"
    fc.append(f"[{last}][t{i}]overlay=x=(W-w)/2:y={yc}-h/2:eval=frame:enable='between(t,{a},{b})'[{nxt}]")
    last=nxt
fc.append(f"[0:a]atrim=0:{DUR},afade=t=in:d=0.05,afade=t=out:st={DUR-0.35}:d=0.35,loudnorm=I=-14:TP=-1:LRA=11[a]")
open(f'{D}/filter.txt','w').write(';\n'.join(fc))
cmd=['ffmpeg','-v','error','-y',*inputs,'-filter_complex_script',f'{D}/filter.txt','-map',f'[{last}]','-map','[a]',
     '-c:v','libx264','-preset','medium','-crf','18','-pix_fmt','yuv420p','-r','30','-c:a','aac','-b:a','192k','-ar','48000','-movflags','+faststart','-t',f'{DUR}',OUT]
subprocess.run(cmd,check=True)
