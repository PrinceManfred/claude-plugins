#!/usr/bin/env python3
"""Draw a labelled pixel grid (and zoomed corners) on photos so page corners can be read off.
Usage: grid.py IMG [IMG...]  -> writes IMG_grid.jpg and IMG_corners.jpg next to each input."""
import cv2, numpy as np, sys, os
for f in sys.argv[1:]:
    img=cv2.imread(f); h,w=img.shape[:2]; base=os.path.splitext(f)[0]; g=img.copy()
    for x in range(0,w,100):
        cv2.line(g,(x,0),(x,h),(0,0,255) if x%500==0 else (0,180,255),2); cv2.putText(g,str(x),(x+3,40),0,1,(0,0,255),2)
    for y in range(0,h,100):
        cv2.line(g,(0,y),(w,y),(255,0,0) if y%500==0 else (255,180,0),2); cv2.putText(g,str(y),(5,y-5),0,1,(255,0,0),2)
    cv2.imwrite(base+'_grid.jpg',cv2.resize(g,(w*2//3,h*2//3)))
    S=300; tiles=[]
    for k,(x,y) in {'TL':(0,0),'TR':(w-S,0),'BL':(0,h-S),'BR':(w-S,h-S)}.items():
        t=img[y:y+S,x:x+S].copy()
        for i in range(0,S,50): cv2.line(t,(i,0),(i,S),(0,0,255),1); cv2.line(t,(0,i),(S,i),(255,0,0),1)
        cv2.putText(t,f"{k} x0={x} y0={y} (lines every 50px)",(5,20),0,0.45,(0,0,255),2); tiles.append(t)
    cv2.imwrite(base+'_corners.jpg',cv2.resize(np.vstack([np.hstack(tiles[:2]),np.hstack(tiles[2:])]),None,fx=1.5,fy=1.5))
