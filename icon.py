from PIL import Image,ImageDraw
im=Image.new('RGBA',(512,512))
d=ImageDraw.Draw(im)
for y in range(512):
    d.line((0,y,512,y),(73-y//10,60+y//4,241))
mask=Image.new('L',im.size)
ImageDraw.Draw(mask).rounded_rectangle((8,8,504,504),118,255)
im.putalpha(mask)
d.rounded_rectangle((99,120,413,409),80,'#88f4ed')
d.rectangle((99,105,413,225),'#88f4ed')
d.rounded_rectangle((153,56,359,353),54,'#2536ac')
d.rectangle((153,56,359,110),'#2536ac')
d.polygon([(228,106),(284,106),(284,220),(335,220),(256,303),(177,220),(228,220)],'white')
im.save('ultra.ico',sizes=[(i,i) for i in [16,24,32,48,64,128,256]])
