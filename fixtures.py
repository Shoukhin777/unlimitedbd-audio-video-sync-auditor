"""Generate original synthetic fixtures; no downloaded or third-party assets."""
import math,struct,wave,subprocess,shutil,random
from pathlib import Path

def make_fixture(root,kind):
    root=Path(root)
    def audio(path,kind):
        rate=8000; samples=[]
        for i in range(rate*3):
            t=i/rate
            on=(t<.8 or t>=1.6) if kind=="audio" else any(a<=t<a+.12 for a in (.48,1.48,2.48))
            samples.append(int(9000*math.sin(2*math.pi*440*t)) if on else 0)
        with wave.open(str(path),"wb") as f:
            f.setparams((1,2,rate,0,"NONE","not compressed"))
            f.writeframes(struct.pack("<"+"h"*len(samples),*samples))
    if kind=="audio":
        p=root/"synthetic.wav";audio(p,kind);return p
    if kind=="thumbnail":
        p=root/"synthetic.pgm"
        p.write_bytes(b"P5\n1280 720\n255\n"+bytes(20 if (x//40+y//40)%2 else 235 for y in range(720) for x in range(1280)))
        return p
    w=h=64; fps=25; count=75
    rng=random.Random(42); base=[rng.randrange(15,240) for _ in range(w*h)]
    frames=[]
    for i in range(count):
        if kind=="flicker": frame=bytes([45 if i%2==0 else 155])*(w*h)
        elif kind=="sync": frame=bytes([235 if any(a<=i<a+3 for a in (10,35,60)) else 25])*(w*h)
        elif kind=="cuts": frame=bytes([20 if i<25 or i>=50 else 230])*(w*h)
        else: frame=bytes(base[y*w+(x-i//10)%w] for y in range(h) for x in range(w))
        frames.append(frame)
    args=[shutil.which("ffmpeg"),"-nostdin","-v","error","-threads","1","-f","rawvideo","-pix_fmt","gray","-s","64x64","-r",str(fps),"-i","pipe:0"]
    if kind=="sync":
        a=root/"beeps.wav";audio(a,kind);args+=["-i",str(a),"-c:a","pcm_s16le"]
    out=root/"synthetic.mkv"
    args+=["-c:v","ffv1","-threads","1",str(out)]
    subprocess.run(args,input=b"".join(frames),check=True,capture_output=True,timeout=30)
    return out
