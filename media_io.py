"""Bounded, trusted local media decoding using installed FFmpeg/FFprobe."""
import array,sys,json,subprocess,shutil
from pathlib import Path

def local_file(path):
    p=Path(path).resolve(strict=True)
    if not p.is_file() or p.suffix.lower() not in {".mp4",".mov",".mkv",".webm",".wav",".flac",".mp3",".m4a",".png",".jpg",".jpeg",".pgm",".ppm"}:
        raise ValueError("expected supported local media file")
    if not 0<p.stat().st_size<=512*1024*1024: raise ValueError("media size outside bounds")
    return p

def execute(binary,args,timeout=45):
    exe=shutil.which(binary)
    if not exe: raise ValueError(binary+" not installed")
    p=subprocess.run([exe,*args],capture_output=True,timeout=timeout)
    if p.returncode: raise ValueError(binary+" decode failed")
    return p.stdout

def ffjson(args,path):
    return json.loads(execute("ffprobe",["-v","error","-protocol_whitelist","file,pipe",*args,"-of","json",str(local_file(path))]))

def probe(path):
    return ffjson(["-show_entries","stream=codec_type,width,height,avg_frame_rate,start_time"],path)

def decode_frames(path,w,h,fps=None,max_frames=1800):
    if not 1<=w<=256 or not 1<=h<=256 or not 1<=max_frames<=1800 or w*h*max_frames>2000000:
        raise ValueError("invalid decode bounds")
    filters=([f"fps={fps}"] if fps is not None else [])+[f"scale={w}:{h}:flags=area","format=gray"]
    args=["-nostdin","-v","error","-threads","1","-filter_threads","1","-protocol_whitelist","file,pipe","-i",str(local_file(path)),"-map","0:v:0","-an","-sn","-dn","-t","30","-vf",",".join(filters),"-vsync","0","-frames:v",str(max_frames),"-f","rawvideo","-pix_fmt","gray","pipe:1"]
    raw=execute("ffmpeg",args); n=w*h
    if not raw or len(raw)%n or len(raw)>n*max_frames: raise ValueError("invalid decoded frame stream")
    return [list(raw[i:i+n]) for i in range(0,len(raw),n)]

def decode_audio(path):
    raw=execute("ffmpeg",["-nostdin","-v","error","-threads","1","-protocol_whitelist","file,pipe","-i",str(local_file(path)),"-map","0:a:0","-vn","-sn","-dn","-t","30","-ac","1","-ar","8000","-f","s16le","pipe:1"])
    if not raw or len(raw)%2 or len(raw)>480000: raise ValueError("invalid decoded PCM")
    s=array.array("h");s.frombytes(raw)
    if sys.byteorder!="little":s.byteswap()
    return s.tolist()
