import numpy as np
from PIL import Image, ImageDraw, ImageFilter
def photo(w=768,h=1024,seed=1):
    rng=np.random.default_rng(seed)
    img=Image.new("RGB",(w,h),(200,190,165)); d=ImageDraw.Draw(img)
    d.ellipse((200,150,570,470),fill=(40,35,35))            # hair
    d.ellipse((215,260,545,690),fill=(200,150,120))          # face
    d.rectangle((0,700,w,h),fill=(25,30,55))                 # shirt
    d.rectangle((230,380,540,470),outline=(60,60,60),width=6) # glasses
    img=img.filter(ImageFilter.GaussianBlur(2.5))             # soft photo edges
    a=np.asarray(img).astype(float)+rng.normal(0,6,(h,w,1))   # wall/sensor texture
    return Image.fromarray(np.clip(a,0,255).astype("uint8"))
