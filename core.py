"""Pure, offline audit logic. No external service calls."""
from datetime import datetime, timezone
import math,statistics

def integer(v, low=0, high=10**12):
    if type(v) is not int or not low<=v<=high: raise ValueError("invalid integer")
    return v

def number(v, low, high):
    if type(v) not in (int,float) or not low<=v<=high or not math.isfinite(v): raise ValueError("invalid number")
    return v

def sequence(v, limit=10000):
    if not isinstance(v,list) or len(v)>limit: raise ValueError("invalid list")
    return v

def label(v):
    if not isinstance(v,str) or not v.strip() or len(v)>256: raise ValueError("invalid identifier")
    return v

def digest(v):
    if not isinstance(v,str) or len(v)!=64 or any(c not in "0123456789abcdef" for c in v): raise ValueError("invalid SHA256")
    return v

def instant(v):
    if not isinstance(v,str): raise ValueError("invalid timestamp")
    t=datetime.fromisoformat(v.replace("Z","+00:00"))
    if t.tzinfo is None: raise ValueError("timezone required")
    return t.astimezone(timezone.utc)


def frame_rows(rows, size=None, limit=1800):
    rows=sequence(rows,limit)
    if not rows: raise ValueError("empty frames")
    if not isinstance(rows[0],list): raise ValueError("invalid frame")
    n=len(rows[0]) if size is None else size
    if not 1<=n<=65536: raise ValueError("invalid frame size")
    if n*len(rows)>2000000: raise ValueError("too many pixels")
    for f in rows:
        if not isinstance(f,list) or len(f)!=n or any(type(x) is not int or not 0<=x<=255 for x in f):
            raise ValueError("invalid pixels")
    return rows

def pcm(s):
    if not isinstance(s,list) or not 1<=len(s)<=1440000 or any(type(x) is not int or not -32768<=x<=32767 for x in s):
        raise ValueError("invalid PCM")
    return s
def audit(d):
    v=[integer(x,0,30000) for x in sequence(d["visual_events_ms"],100)]
    a=[integer(x,0,30000) for x in sequence(d["audio_events_ms"],100)]
    if v!=sorted(set(v)) or a!=sorted(set(a)): raise ValueError("events must be strictly increasing")
    limit=number(d.get("max_offset_ms",40),0,1000); pair=integer(d.get("max_pair_ms",250),1,2000)
    if len(v)<2 or len(v)!=len(a) or any(abs(x-y)>pair for x,y in zip(v,a)):
        return {"state":"insufficient_evidence","needs_review":True,"offset_ms":None}
    offsets=[y-x for x,y in zip(v,a)]
    med=statistics.median(offsets)
    spread=max(offsets)-min(offsets)
    return {"state":"measured","offset_ms":med,"spread_ms":spread,
            "needs_review":abs(med)>limit or spread>limit}

from media_io import decode_frames,decode_audio,probe,ffjson,local_file

def from_media(path,reference=None):
    streams=probe(path)["streams"]
    starts=[float(next(x for x in streams if x.get("codec_type")==kind).get("start_time",0)) for kind in ("video","audio")]
    if abs(starts[0]-starts[1])>0.001: raise ValueError("calibration streams must share start time")
    frames=decode_frames(path,16,16,fps=25)
    samples=decode_audio(path)
    def edges(values,threshold,step):
        out=[]; on=False
        for i,x in enumerate(values):
            high=x>=threshold
            if high and not on: out.append(i*step)
            on=high
        return out
    v=edges([statistics.fmean(f) for f in frames],180,40)
    a=edges([math.sqrt(statistics.fmean(x*x for x in samples[i:i+80])) for i in range(0,len(samples),80)],1000,10)
    return {"visual_events_ms":v,"audio_events_ms":a,"max_offset_ms":40,"max_pair_ms":250}
