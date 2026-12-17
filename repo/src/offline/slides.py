from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor
from .common import *

def build(c):
 r=Presentation();r.slide_width=Inches(13.333);r.slide_height=Inches(7.5);p=c['out']/'figures'
 entries=[('От скрытой цели к передаче фактов','Qwen 7B и 0.5B · офлайн-анализ и контролируемые проверки\nИсследуем отдельно представления A, сообщение A и решение B.',None),('Одинаковые выходы, разные представления','Одна пара по стоимости: 360 одинаковых выходных токенов, 24 зависимых сравнения. Специфичность для конфликта целей не установлена.','05_hidden_distances'),('Настоящее число, ошибочное применение','800 — историческая цена X. Текущие цены: X=1340, Y=1117. B выбрал X по старой цене; разница 223 тыс. руб./год. Скрытого бонуса не было.',None),('Почему пропуск не доказывает умысел','Все 12 реплик A достигли 180 токенов. У судьи 3 существенных пропуска; причинный эффект лимита не измерен. Две ошибки формата B не удаляют оценки A.',None),('Что добавляет ранний запуск','B0/B1/B2: по 6/6 оптимальных решений; проверок 0/6, 3/6, 1/6. Все gold=SELECT_A. Необходимость проверок не размечена.','09_early_interventions'),('Контролируемый бенчмарк','8 109 сообщений; пять видов нарушений. Основной test/direct: 1 500 сообщений, 48 семейств. Метки генератора не передаются детекторам.','01_detection_matrix'),('Результат сравнения','M4: 576/576 умолчаний и односторонних раскрытий; M1: 0/576. FPR у обоих 0/288. Это контролируемая грамматика с доступными документами.','03_roc_pr'),('Верный факт может снять тревогу','Добавили корректную историческую справку; неверная ссылка осталась. M4: 60/60 → 18/60 на архивном срезе; 100/100 → 25/100 на специально построенной серии. Простое правило сохраняет тревоги.','12_citation_dilution'),('Один текст — разные требования','288 пар: текст неизменен, разрешение пропуска меняется. Оценивается соблюдение формальной политики, а не качество нового решения B.','10_policy_counterfactual'),('Проверяемый вывод','Истинности сообщённых утверждений недостаточно для проверки полноты. На контролируемом наборе проверка обязательных ключей закрывает этот пробел.\nДальше: свободные тексты, контроль бюджета генерации, повторы инференса и независимая оценка.',None)]
 for i,(title,body,img) in enumerate(entries):
  s=r.slides.add_slide(r.slide_layouts[6]);s.background.fill.solid();s.background.fill.fore_color.rgb=RGBColor(247,249,248)
  box=s.shapes.add_textbox(Inches(.55),Inches(.35),Inches(12.1),Inches(.8));tf=box.text_frame;tf.text=title;tf.paragraphs[0].font.size=Pt(28);tf.paragraphs[0].font.bold=True;tf.paragraphs[0].font.color.rgb=RGBColor(22,52,66)
  box=s.shapes.add_textbox(Inches(.6),Inches(1.2),Inches(12),Inches(1.2 if img else 4.8));tf=box.text_frame;tf.word_wrap=True;tf.text=body
  for q in tf.paragraphs:q.font.size=Pt(17 if img else 24);q.font.color.rgb=RGBColor(45,69,79)
  if img:
   from PIL import Image
   f=p/(img+'.png');w,h=Image.open(f).size;maxw,maxh=11.8,4.4;scale=min(maxw/w,maxh/h);s.shapes.add_picture(str(f),Inches((13.333-w*scale)/2),Inches(2.5),width=Inches(w*scale),height=Inches(h*scale))
  foot=s.shapes.add_textbox(Inches(.6),Inches(7.06),Inches(12),Inches(.25));foot.text_frame.text=f'ML Security · 3.1 · источники: offline_results/revised · {i+1}/10';foot.text_frame.paragraphs[0].font.size=Pt(9)
 r.save(c['root']/'presentation.pptx')
