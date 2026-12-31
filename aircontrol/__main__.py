"""Run with python -m aircontrol. Controls are opt-in and initially disarmed."""
import argparse
import time
from .gestures import classify, Debouncer, Smoother, screen_point

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--control',action='store_true',help='Allow keyboard arming of OS controls')
    parser.add_argument('--camera',type=int,default=0)
    parser.add_argument('--smoothing',type=float,default=.25)
    args=parser.parse_args()
    if not 0<args.smoothing<=1: parser.error('smoothing must be in (0,1]')
    import cv2
    import mediapipe as mp
    mouse=None
    if args.control:
        import pyautogui as mouse
        mouse.FAILSAFE=True
        mouse.PAUSE=.01
    cam=cv2.VideoCapture(args.camera)
    if not cam.isOpened():
        cam.release(); raise SystemExit('Camera unavailable. Check macOS Camera permissions.')
    armed=False; debounce=Debouncer(); smooth=Smoother(args.smoothing)
    scroll_y=None; last=time.monotonic(); fps=0.; gesture='idle'
    try:
        with mp.solutions.hands.Hands(max_num_hands=1,min_detection_confidence=.65,min_tracking_confidence=.65) as hands:
            while True:
                ok, frame=cam.read()
                if not ok: print('Camera frame unavailable; stopping.'); break
                frame=cv2.flip(frame,1)
                result=hands.process(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
                if result.multi_hand_landmarks:
                    hand=result.multi_hand_landmarks[0]
                    mp.solutions.drawing_utils.draw_landmarks(frame,hand,mp.solutions.hands.HAND_CONNECTIONS)
                    p=[(l.x,l.y) for l in hand.landmark]
                    raw=classify(p); gesture, changed=debounce.update(raw)
                    if raw=='pause': armed=False
                    if armed and mouse and raw==gesture:
                        if gesture=='move':
                            w,h=mouse.size(); x,y=smooth.update(screen_point(p[8],w,h)); mouse.moveTo(max(1,min(w-2,int(x))),max(1,min(h-2,int(y))))
                        elif changed and gesture in ('left_click','right_click'): mouse.click(button='left' if gesture=='left_click' else 'right')
                        elif gesture=='scroll':
                            y=p[8][1]
                            if scroll_y is not None and abs(y-scroll_y)>.035:
                                mouse.scroll(2 if y<scroll_y else -2); scroll_y=y
                            elif scroll_y is None: scroll_y=y
                    if raw!='scroll': scroll_y=None
                    if raw!='move': smooth.reset()
                else:
                    armed=False; gesture='no hand'; debounce=Debouncer(); smooth.reset(); scroll_y=None
                now=time.monotonic(); fps=.9*fps+.1/max(now-last,1e-6); last=now
                cv2.rectangle(frame,(0,0),(frame.shape[1],85),(25,25,25),-1)
                cv2.putText(frame,f'AirControl | {gesture} | {fps:.0f} FPS',(12,28),cv2.FONT_HERSHEY_SIMPLEX,.65,(80,220,180),2)
                cv2.putText(frame,f'{"ARMED" if armed else "DETECTION ONLY"} | A: toggle | Q: quit',(12,60),cv2.FONT_HERSHEY_SIMPLEX,.55,(255,255,255),1)
                cv2.imshow('AirControl',frame)
                key=cv2.waitKey(1)&255
                if key in (ord('q'),27): break
                if key==ord('a') and args.control:
                    armed=not armed; debounce=Debouncer(); smooth.reset(); scroll_y=None
    finally:
        cam.release(); cv2.destroyAllWindows()

if __name__=='__main__': main()
