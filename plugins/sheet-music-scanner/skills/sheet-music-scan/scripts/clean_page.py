#!/usr/bin/env python3
"""Clean one photographed/scanned sheet-music page.
Steps: perspective-correct -> straighten curved staves (book spine) -> even out lighting
-> remove show-through, colored margin tabs and edge shadows -> tight crop.
Usage:
  clean_page.py IN.jpg OUT.png --corners "x,y x,y x,y x,y"   # TL TR BR BL, in source pixels
                [--spine right|left|none] [--color] [--keep-tabs] [--size 1800x2400]
Omit --corners for a flatbed scan (whole image is used)."""
import cv2, numpy as np, argparse

def line_mask(img):
    g=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
    bw=cv2.adaptiveThreshold(g,255,cv2.ADAPTIVE_THRESH_MEAN_C,cv2.THRESH_BINARY_INV,41,12)
    return cv2.morphologyEx(bw,cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_RECT,(15,1)))

def _runs(col):
    d=np.diff(np.r_[0,col.astype(np.int8),0]); s=np.nonzero(d==1)[0]; e=np.nonzero(d==-1)[0]
    return [((a+b-1)/2,b-a) for a,b in zip(s,e)]

def _track(mask,x0,y0,dirn,step=5,maxh=7):
    H,W=mask.shape; pts=[(x0,y0)]; x=x0; y=y0; slope=0.0; miss=0
    while True:
        x+=dirn*step
        if x<3 or x>=W-3: break
        yp=y+slope*dirn*step; lo=int(max(0,yp-4)); hi=int(min(H,yp+5))
        cand=[(c+lo,h) for c,h in _runs(mask[lo:hi,x-2:x+3].max(axis=1)>0) if h<=maxh]
        if cand:
            y=min(cand,key=lambda t:abs(t[0]-yp))[0]; pts.append((x,y)); miss=0
            if len(pts)>=6:
                P=np.array(pts[-12:]); slope=np.polyfit(P[:,0],P[:,1],1)[0]
        else:
            y=yp; miss+=1
            if miss*step>70: break
    return pts

def find_lines(mask):
    """Track staff lines (and other long rules) across the page, tolerating curvature."""
    H,W=mask.shape; found=[]
    for fx in (0.25,0.45,0.65):
        x0=int(W*fx)
        for c,h in _runs(mask[:,x0-2:x0+3].max(axis=1)>0):
            if h>6: continue
            if any(L[0,0]<=x0<=L[-1,0] and abs(np.interp(x0,L[:,0],L[:,1])-c)<3 for L in found): continue
            P=np.array(_track(mask,x0,c,-1)[::-1]+_track(mask,x0,c,1)[1:],float)
            if P[-1,0]-P[0,0]<0.45*W: continue
            r=np.abs(np.polyval(np.polyfit(P[:,0],P[:,1],4),P[:,0])-P[:,1])
            if np.percentile(r,90)>2.5: continue
            found.append(P)
    # de-duplicate: two tracks of the same line would fold the warp field and double the line
    found.sort(key=lambda L:-(L[-1,0]-L[0,0])); keep=[]
    for L in found:
        dup=False
        for K in keep:
            a=max(L[0,0],K[0,0]); b=min(L[-1,0],K[-1,0])
            if b-a<50: continue
            xs=np.linspace(a,b,40)
            if np.abs(np.interp(xs,L[:,0],L[:,1])-np.interp(xs,K[:,0],K[:,1])).mean()<6: dup=True; break
        if not dup: keep.append(L)
    return keep

def dewarp_maps(shape,lines,refx):
    """Vertical displacement field that makes every tracked line straight.
    refx = a column on the FLAT side of the page (away from the spine), where nothing moves."""
    H,W=shape; xs=np.arange(W,dtype=float); items=[]
    for L in lines:
        p=np.polyfit(L[:,0],L[:,1],4); x0,x1=L[0,0],L[-1,0]; dp=np.polyder(p)
        y=np.polyval(p,np.clip(xs,x0,x1))
        y=np.where(xs<x0,np.polyval(p,x0)+np.polyval(dp,x0)*(xs-x0),y)
        y=np.where(xs>x1,np.polyval(p,x1)+np.polyval(dp,x1)*(xs-x1),y)
        items.append((y[int(refx)],y))
    items.sort(key=lambda t:t[0]); clean=[]
    for t,y in items:   # drop lines that would cross a neighbour
        if clean and (np.min(y-clean[-1][1])<4 or t-clean[-1][0]<6): continue
        clean.append((t,y))
    mapx=np.tile(xs.astype(np.float32),(H,1))
    if len(clean)<2: return mapx,np.tile(np.arange(H,dtype=np.float32)[:,None],(1,W))
    tg=np.array([t for t,_ in clean]); ds=np.array([y-t for t,y in clean])
    yy=np.arange(H,dtype=float); mapy=np.empty((H,W),np.float32)
    for x in range(W): mapy[:,x]=yy+np.interp(yy,tg,ds[:,x])
    return mapx,mapy

def normalize(img):
    """Flatten lighting by dividing by the background brightness (max channel, so pastel
    colored boxes count as paper and keep their color), then white-balance on the paper."""
    V=img.max(axis=2)
    sm=cv2.resize(V,None,fx=0.25,fy=0.25,interpolation=cv2.INTER_AREA)
    bg=cv2.dilate(sm,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(21,21)))
    bg=cv2.GaussianBlur(cv2.medianBlur(bg,15),(0,0),4)
    bg=np.maximum(cv2.resize(bg,(img.shape[1],img.shape[0]),interpolation=cv2.INTER_CUBIC),60)
    out=cv2.divide(img,cv2.merge([bg,bg,bg]),scale=255)
    hsv=cv2.cvtColor(out,cv2.COLOR_BGR2HSV); paper=(hsv[:,:,2]>200)&(hsv[:,:,1]<40)
    if paper.sum()>1000:
        med=np.array([np.median(out[:,:,c][paper]) for c in range(3)])
        out=cv2.merge([cv2.multiply(out[:,:,c],255.0/med[c]) for c in range(3)])
    return out

def finish_gray(out):
    g=cv2.cvtColor(out,cv2.COLOR_BGR2GRAY)
    lut=(np.clip((np.arange(256)-50)/(205-50),0,1)**1.25*255).astype(np.uint8)  # >=205 -> white: kills show-through
    g=cv2.LUT(g,lut); b=cv2.GaussianBlur(g,(0,0),1.1)
    return cv2.addWeighted(g,1.5,b,-0.5,0)

def finish_color(out):
    lut=(np.clip((np.arange(256)-45)/(238-45),0,1)**1.1*255).astype(np.uint8)
    out=cv2.LUT(out,lut)
    hsv=cv2.cvtColor(out,cv2.COLOR_BGR2HSV); g=cv2.cvtColor(out,cv2.COLOR_BGR2GRAY)
    w=np.clip((g.astype(np.float32)-165)/40,0,1)*(hsv[:,:,1]<45)
    w=cv2.GaussianBlur(w,(0,0),1.0)[:,:,None]
    out=(out*(1-w)+255*w).astype(np.uint8); b=cv2.GaussianBlur(out,(0,0),1.2)
    return cv2.addWeighted(out,1.4,b,-0.4,0)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('inp'); ap.add_argument('out')
    ap.add_argument('--corners'); ap.add_argument('--spine',default='none',choices=['left','right','none'])
    ap.add_argument('--color',action='store_true'); ap.add_argument('--keep-tabs',action='store_true')
    ap.add_argument('--size',default='1800x2400'); a=ap.parse_args()
    W,H=map(int,a.size.split('x')); P=150
    img=cv2.imread(a.inp); h0,w0=img.shape[:2]
    pts=[tuple(map(float,p.split(','))) for p in a.corners.split()] if a.corners else [(0,0),(w0,0),(w0,h0),(0,h0)]
    M=cv2.getPerspectiveTransform(np.float32(pts),np.float32([(P,P),(P+W,P),(P+W,P+H),(P,P+H)]))
    wp=cv2.warpPerspective(img,M,(W+2*P,H+2*P),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
    refx=P+{'right':0.2,'left':0.8,'none':0.5}[a.spine]*W
    L=find_lines(line_mask(wp)); mx,my=dewarp_maps(wp.shape[:2],L,refx)
    dw=cv2.remap(wp,mx,my,cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
    nm=normalize(dw); hsv=cv2.cvtColor(nm,cv2.COLOR_BGR2HSV)
    pg=finish_color(nm) if a.color else finish_gray(nm)
    if not a.keep_tabs:   # yellow side tabs: blank the tab and the text inside it
        yel=((hsv[:,:,1]>90)&(hsv[:,:,0]>15)&(hsv[:,:,0]<40)&(hsv[:,:,2]>150)).astype(np.uint8)
        yel=cv2.morphologyEx(yel,cv2.MORPH_CLOSE,np.ones((15,15),np.uint8))
        n,_,st,_=cv2.connectedComponentsWithStats(yel)
        for i in range(1,n):
            x,y,w,h,ar=st[i]
            if ar>3000 and h>2.5*w: pg[max(0,y-6):y+h+6,max(0,x-6):x+w+6]=255   # tall & narrow = margin tab
    # keep a band above/below the page (curved content shifts there), page columns only
    reg=pg[P-60:P+H+40,P+8:P+W-8].copy()
    gray=reg if reg.ndim==2 else cv2.cvtColor(reg,cv2.COLOR_BGR2GRAY)
    # wide dark bands = page-edge/cloth shadows (never notation: chords are narrow)
    solid=(cv2.GaussianBlur(gray,(0,0),12)<140).astype(np.uint8)
    n,sl,ss,_=cv2.connectedComponentsWithStats(solid)
    for i in range(1,n):
        if ss[i,2]>350: reg[cv2.dilate((sl==i).astype(np.uint8),np.ones((41,41),np.uint8))>0]=255
    gray=reg if reg.ndim==2 else cv2.cvtColor(reg,cv2.COLOR_BGR2GRAY)
    ink=(cv2.morphologyEx(255-gray,cv2.MORPH_TOPHAT,cv2.getStructuringElement(cv2.MORPH_RECT,(31,31)))>60).astype(np.uint8)
    rim=14
    for m in [ink]: m[:rim]=0; m[-rim:]=0; m[:,:rim]=0; m[:,-rim:]=0
    dark=ink.copy()   # junk tests use dark ink only, so colored boxes are never mistaken for shadows
    if a.color:
        ink=ink|(cv2.cvtColor(reg,cv2.COLOR_BGR2HSV)[:,:,1]>50).astype(np.uint8)
        ink[:rim]=0; ink[-rim:]=0; ink[:,:rim]=0; ink[:,-rim:]=0
    blob=cv2.dilate(ink,np.ones((15,15),np.uint8)); n,lab,st,_=cv2.connectedComponentsWithStats(blob)
    RH,RW=gray.shape; boxes=[]
    for i in range(1,n):
        x,y,w,h,ar=st[i]
        touches=x<=rim+2 or y<=rim+2 or x+w>=RW-rim-2 or y+h>=RH-rim-2
        sel=lab[y:y+h,x:x+w]==i; dens=dark[y:y+h,x:x+w][sel].mean()
        if (touches and min(w,h)<120) or (w>0.5*RW and h<90) or (dens>0.45 and w>150):   # edge junk / shadow strips
            reg[lab==i]=255; continue
        if ar>=400: boxes.append((x,y,x+w,y+h))
    b=np.array(boxes); x0,y0,x1,y1=b[:,0].min(),b[:,1].min(),b[:,2].max(),b[:,3].max()
    out=cv2.copyMakeBorder(reg[y0:y1,x0:x1],30,30,30,30,cv2.BORDER_CONSTANT,value=(255,255,255) if reg.ndim==3 else 255)
    cv2.imwrite(a.out,out); print(a.out,out.shape[1],'x',out.shape[0],'| lines tracked:',len(L))
if __name__=='__main__': main()
