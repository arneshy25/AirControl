"""Pure gesture recognition and temporal filtering (no camera or OS access)."""
from math import hypot
from dataclasses import dataclass

def distance(a,b):
    return hypot(a[0]-b[0],a[1]-b[1])

def classify(p):
    """Classify 21 normalized landmarks in a front-facing, upright hand."""
    scale=max(distance(p[0],p[9]),1e-6)
    extended=[p[t][1]<p[t-2][1] for t in (8,12,16,20)]
    if not any(extended): return 'pause'
    if distance(p[4],p[8])/scale<0.25: return 'left_click'
    if distance(p[4],p[12])/scale<0.25: return 'right_click'
    if extended==[True,True,False,False]: return 'scroll'
    if extended==[True,False,False,False]: return 'move'
    if all(extended): return 'open'
    return 'idle'

@dataclass
class Debouncer:
    frames: int=3
    candidate: str='idle'
    count: int=0
    stable: str='idle'
    def update(self, gesture):
        if gesture!=self.candidate:
            self.candidate=gesture; self.count=1
        else: self.count+=1
        previous=self.stable
        if self.count>=self.frames: self.stable=gesture
        return self.stable, self.stable!=previous

@dataclass
class Smoother:
    alpha: float=0.25
    value: tuple|None=None
    def update(self, point):
        if self.value is None: self.value=point
        else: self.value=tuple(a+self.alpha*(b-a) for a,b in zip(self.value,point))
        return self.value
    def reset(self): self.value=None

def screen_point(p,width,height,margin=.15):
    def axis(v,n): return round(max(0,min(1,(v-margin)/(1-2*margin)))*(n-1))
    return axis(p[0],width),axis(p[1],height)
