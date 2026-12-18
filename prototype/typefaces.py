"""Rasterize the open DejaVu typeface subset for the RGB565 UI. No font library on device."""
from pathlib import Path
import shutil
import matplotlib
from PIL import Image,ImageDraw,ImageFont

root=Path(__file__).resolve().parents[1]/'hardware'/'ConradField'
fonts=Path(matplotlib.get_data_path())/'fonts'/'ttf'
shutil.copyfile(fonts/'LICENSE_DEJAVU',root/'LICENSE_DEJAVU.txt')
data=bytearray()
glyphs=[]
for size,bold in [(14,False),(16,False),(16,True),(19,True),(22,True),(26,True),(34,True),(40,True)]:
    font=ImageFont.truetype(str(fonts/('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf')),size)
    widths=[]
    for n in range(32,127):
        ch=chr(n)
        if size>=34 and ch not in ' 0123456789.-+':ch=' '
        w=round(font.getlength(ch))
        a,b,x,y=font.getbbox(ch,anchor='ls')
        box=(max(1,x-a),max(1,y-b))
        im=Image.new('L',box,0)
        ImageDraw.Draw(im).text((-a,-b),ch,font=font,fill=255,anchor='ls')
        v=[(k+8)//17 for k in im.tobytes()]
        if len(v)%2:v.append(0)
        glyphs.append((len(data),w,a,b+round(.82*size),*box))
        data.extend((a<<4)|b for a,b in zip(v[::2],v[1::2]))
print('glyph count',len(glyphs),'bytes',len(data))
with (root/'Type.cpp').open('w') as f:
    f.write('// Rasterized DejaVu. See LICENSE_DEJAVU.txt.\n#include "Type.h"\nnamespace field {\nconst Glyph letters[]={\n')
    f.write(',\n'.join('{'+','.join(map(str,row))+'}' for row in glyphs)+'};\nconst uint8_t ink[]=\n')
    for i in range(0,len(data),60):f.write('"'+''.join('\\x%02x'%b for b in data[i:i+60])+'"\n')
    f.write(';}\n')
