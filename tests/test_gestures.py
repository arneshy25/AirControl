from aircontrol.gestures import Debouncer,Smoother,screen_point,classify

def test_debounce():
    d=Debouncer(3)
    assert d.update('move')==('idle',False)
    assert d.update('move')==('idle',False)
    assert d.update('move')==('move',True)
    assert d.update('move')==('move',False)

def test_smoothing():
    s=Smoother(.25)
    assert s.update((0,0))==(0,0)
    assert s.update((100,40))==(25,10)
    s.reset(); assert s.update((5,5))==(5,5)

def test_mapping():
    assert screen_point((0,0),100,200)==(0,0)
    assert screen_point((1,1),100,200)==(99,199)

def test_fist():
    assert classify([(0,0)]*21)=='pause'

def test_move():
    p=[(.5,.8)]*21; p[9]=(.5,.5); p[8]=(.4,.2); p[6]=(.4,.5); p[4]=(.8,.7)
    assert classify(p)=='move'
