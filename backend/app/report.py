"""Local PDF rendering from stored analysis outputs."""
import base64
import json
from io import BytesIO
from textwrap import wrap

from PIL import Image, ImageDraw, ImageFont


def pdf(result: dict, images: dict) -> bytes:
    """Generate paginated PDF findings and selected plots."""
    pages = []
    font = ImageFont.load_default(size=17)
    sections = {
        "Summary": {k:result[k] for k in ("filename","size","analyzed_at","ms","hashes","prediction")},
        "PE": result["pe"], "Image measurements": result["features"],
        "Regional findings": sorted(result["regions"],key=lambda row:-row["score"])[:10],
        "Similar records": [{k:r[k] for k in ("filename","ssim","histogram_intersection","entropy_difference")}
                            for r in result.get("similar", [])],
        "Limitations": ["High entropy can occur in legitimate compressed or encrypted files.",
                        "Visual comparison is insufficient to establish family membership.",
                        "Model probabilities and perturbation contributions are estimates.",
                        "Confirm regional flags with PE context and independent evidence."],
    }
    for title, content in sections.items():
        lines = [line for row in json.dumps(content,indent=1,ensure_ascii=True).splitlines()
                 for line in wrap(row,85,replace_whitespace=False) or [""]]
        for start in range(0,len(lines),44):
            page = Image.new("RGB",(1000,1150),"white")
            draw = ImageDraw.Draw(page)
            draw.text((50,35),f"MalVision X / {title}",fill="#17273d",font=ImageFont.load_default(size=29))
            for i,line in enumerate(lines[start:start+44]):
                draw.text((50,95+i*23),line,fill="#1e293b",font=font)
            pages.append(page)
    page = Image.new("RGB",(1000,1150),"white")
    draw = ImageDraw.Draw(page)
    for i,key in enumerate(("grayscale","rgb","entropy","Sobel","spectrum","anomaly")):
        image = Image.open(BytesIO(base64.b64decode(images[key]))).convert("RGB")
        image.thumbnail((450,310))
        x,y = 25+(i%2)*490,40+(i//2)*365
        draw.text((x,y),key,fill="#17273d",font=font)
        page.paste(image,(x,y+28))
    pages.append(page)
    buffer = BytesIO()
    pages[0].save(buffer,"PDF",save_all=True,append_images=pages[1:])
    return buffer.getvalue()
