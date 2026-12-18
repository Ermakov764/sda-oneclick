"""Render the deck's supported native PPTX shapes to an embedded-font PDF.

This is deliberately scoped to this deck, not a general Office converter.
Text, cards, connectors and charts share their geometry with the PPTX.
"""
from __future__ import annotations
from pathlib import Path
from io import BytesIO
import json
import os
from datetime import datetime, timezone

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE, MSO_AUTO_SHAPE_TYPE
from pptx.enum.dml import MSO_FILL_TYPE
from pptx.enum.text import PP_ALIGN
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader

HERE=Path(__file__).resolve().parent
UNIT=914400/72

def color(value):
    return tuple(int(str(value)[i:i+2],16)/255 for i in [0,2,4])

def wrap(paragraph,font,size,width):
    words=paragraph.text.split()
    lines=['']
    for word in words:
        candidate=(lines[-1]+' '+word).strip()
        if lines[-1] and pdfmetrics.stringWidth(candidate,font,size)>width:
            lines.append(word)
        else:lines[-1]=candidate
    return lines

def render(source:Path,destination:Path):
    pdfmetrics.registerFont(TTFont('DeckSans','/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf'))
    pdfmetrics.registerFont(TTFont('DeckSansBold','/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'))
    prs=Presentation(source);W,H=prs.slide_width/UNIT,prs.slide_height/UNIT
    os.environ.setdefault('SOURCE_DATE_EPOCH',str(int(datetime(2026,12,18,tzinfo=timezone.utc).timestamp())))
    out=canvas.Canvas(str(destination),pagesize=(W,H),pageCompression=1,invariant=1)
    out.setTitle(prs.core_properties.title);out.setAuthor(prs.core_properties.author)
    out.setCreator('Материалы научно-исследовательской работы')
    out.setSubject('Презентация научно-исследовательской работы; 22 слайда')
    boxes=[]
    for page,slide in enumerate(prs.slides,1):
        out.setFillColorRGB(*color(slide.background.fill.fore_color.rgb))
        out.rect(0,0,W,H,fill=1,stroke=0)
        for shape in slide.shapes:
            x,y,w,h=[v/UNIT for v in [shape.left,shape.top,shape.width,shape.height]]
            if shape.shape_type==MSO_SHAPE_TYPE.PICTURE:
                out.drawImage(ImageReader(BytesIO(shape.image.blob)),x,H-y-h,w,h,mask='auto')
            elif shape.shape_type==MSO_SHAPE_TYPE.LINE:
                out.setStrokeColorRGB(*color(shape.line.color.rgb))
                out.setLineWidth((shape.line.width or 12700)/UNIT)
                out.line(x,H-y,x+w,H-y-h)
            elif shape.shape_type==MSO_SHAPE_TYPE.AUTO_SHAPE:
                fill=shape.fill.type==MSO_FILL_TYPE.SOLID
                stroke=shape.line.fill.type==MSO_FILL_TYPE.SOLID
                if fill:out.setFillColorRGB(*color(shape.fill.fore_color.rgb))
                if stroke:
                    out.setStrokeColorRGB(*color(shape.line.color.rgb))
                    out.setLineWidth((shape.line.width or 12700)/UNIT)
                kind=shape.auto_shape_type
                if kind==MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE:
                    out.roundRect(x,H-y-h,w,h,min(w,h)*.08,fill=int(fill),stroke=int(stroke))
                elif kind==MSO_AUTO_SHAPE_TYPE.CHEVRON:
                    p=out.beginPath();p.moveTo(x,H-y)
                    for xx,yy in [(x+w*.6,H-y),(x+w,H-y-h*.5),(x+w*.6,H-y-h),(x,H-y-h),(x+w*.4,H-y-h*.5)]:
                        p.lineTo(xx,yy)
                    p.close();out.drawPath(p,fill=int(fill),stroke=int(stroke))
                elif kind==MSO_AUTO_SHAPE_TYPE.RECTANGLE:
                    out.rect(x,H-y-h,w,h,fill=int(fill),stroke=int(stroke))
                else:raise ValueError(f'Unsupported autoshape: {kind}')
            elif shape.shape_type!=MSO_SHAPE_TYPE.TEXT_BOX:
                raise ValueError(f'Unsupported shape: {shape.shape_type}')
            if shape.has_text_frame and shape.text.strip():
                tf=shape.text_frame
                left=x+tf.margin_left/UNIT;top=y+tf.margin_top/UNIT
                width=w-(tf.margin_left+tf.margin_right)/UNIT
                height=h-(tf.margin_top+tf.margin_bottom)/UNIT
                cursor=0
                for paragraph in tf.paragraphs:
                    if not paragraph.runs:continue
                    fmt=paragraph.font
                    size=(fmt.size or paragraph.runs[0].font.size).pt
                    font='DeckSansBold' if fmt.bold else 'DeckSans'
                    out.setFont(font,size);out.setFillColorRGB(*color(fmt.color.rgb))
                    lines=wrap(paragraph,font,size,width)
                    for line in lines:
                        baseline=H-top-cursor-size*.90
                        if paragraph.alignment==PP_ALIGN.RIGHT:
                            out.drawRightString(left+width,baseline,line)
                        elif paragraph.alignment==PP_ALIGN.CENTER:
                            out.drawCentredString(left+width/2,baseline,line)
                        else:out.drawString(left,baseline,line)
                        cursor+=size*float(paragraph.line_spacing or 1.08)
                    cursor+=(paragraph.space_after or 0)/UNIT
                used=cursor-(paragraph.space_after or 0)/UNIT
                boxes.append(dict(page=page,text=shape.text,height_pt=height,used_height_pt=round(used,2)))
                if used>height+1.5:
                    raise ValueError(f'Text overflow on slide {page}: {used:.1f} > {height:.1f}: {shape.text[:100]}')
        out.showPage()
    out.save()
    (HERE/'pdf_text_layout.json').write_text(json.dumps(boxes,ensure_ascii=False,indent=2)+'\n')
    print('Rendered PDF from shared PPTX geometry:',destination)
