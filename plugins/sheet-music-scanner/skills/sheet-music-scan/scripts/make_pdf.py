#!/usr/bin/env python3
"""Put cleaned pages on identical canvases of a target screen shape and write a lossless PDF.
Usage: make_pdf.py OUT.pdf page1.png page2.png ... [--aspect 1640:2360] [--dpi 200]
Default aspect = 11-inch iPad (A16), portrait."""
import cv2, numpy as np, img2pdf, argparse, tempfile, os
ap=argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('pages',nargs='+')
ap.add_argument('--aspect',default='1640:2360'); ap.add_argument('--dpi',type=int,default=200); a=ap.parse_args()
aw,ah=map(int,a.aspect.split(':'))
imgs=[cv2.imread(p,cv2.IMREAD_UNCHANGED) for p in a.pages]
Wc=max(i.shape[1] for i in imgs); Hc=max(int(round(Wc*ah/aw)),max(i.shape[0] for i in imgs))
Wc=max(Wc,int(round(Hc*aw/ah)))
tmp=tempfile.mkdtemp(); files=[]
for k,i in enumerate(imgs):
    h,w=i.shape[:2]; c=np.full((Hc,Wc)+i.shape[2:],255,np.uint8)
    y=(Hc-h)//2; x=(Wc-w)//2; c[y:y+h,x:x+w]=i
    f=os.path.join(tmp,f'{k:03d}.png'); cv2.imwrite(f,c); files.append(f)
lay=img2pdf.get_layout_fun((img2pdf.in_to_pt(Wc/a.dpi),img2pdf.in_to_pt(Hc/a.dpi)))
open(a.out,'wb').write(img2pdf.convert(files,layout_fun=lay)); print(a.out,len(files),'pages',Wc,'x',Hc)
