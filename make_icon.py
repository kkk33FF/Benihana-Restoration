from math import cos, sin, tau
from PIL import Image, ImageDraw

icon = Image.new("RGBA", (512, 512))
pen = ImageDraw.Draw(icon)
pen.rounded_rectangle((4, 4, 507, 507), radius=124, fill="#87283e")
for i in range(6):
    a = tau * i / 6
    petal = [(10, 40), (69, 84), (81, 151), (41, 201), (-21, 169), (-54, 111)]
    pen.polygon([(256+x*cos(a)-y*sin(a),256+x*sin(a)+y*cos(a)) for x,y in petal],fill="#fff3de")
pen.ellipse((229,229,283,283), fill="#edbd75")
icon.save("flower.ico", sizes=[(n,n) for n in (16,24,32,48,64,128,256)])
