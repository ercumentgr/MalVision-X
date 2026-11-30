"""Static image analysis and comparisons."""
import hashlib
from datetime import datetime, timezone
from time import perf_counter

import cv2
import numpy as np
from skimage.metrics import structural_similarity

from . import imaging as im
from .static_pe import inspect

MAX_BYTES = 2 * 1024 * 1024


def descriptors(values: np.ndarray, width: int) -> tuple[dict, np.ndarray]:
    """Extract consistent numeric groups for images and PE bytes."""
    image = im.model_image(values, width)
    texture, spectrum = im.features(image)
    histogram = im.hist(values)
    edge = {name: im.gradients(image, name)["density"] for name in (*im.KERNELS, "Canny")}
    frequency = {key: texture.pop(key) for key in ("low_frequency", "high_frequency", "frequency_peak",
                                                   "dct_ac", "wavelet_detail")}
    return dict(histogram=histogram.tolist(), edges=edge, texture=texture,
                frequency=frequency, entropy={"global": im.entropy(histogram)}), spectrum


def section_at(pe: dict, offset: int) -> dict | None:
    """Resolve a raw file offset with end-exclusive bounds."""
    if offset < pe["header_end"]:
        return dict(name="PE Header", start=0, end=pe["header_end"])
    return next((s for s in pe["sections"] if s["start"] <= offset < s["end"]), None)


def fingerprint(image: np.ndarray) -> dict:
    """Derive perceptual, average and difference hashes as bit strings."""
    small = cv2.resize(image, (8, 8), interpolation=cv2.INTER_AREA)
    adjacent = cv2.resize(image, (9, 8), interpolation=cv2.INTER_AREA)
    dct = cv2.dct(cv2.resize(image, (32,32)).astype(np.float32))[:8,:8]
    return {key: "".join(str(int(bit)) for bit in arr.flat) for key, arr in
            dict(average=small>small.mean(), difference=adjacent[:,1:]>adjacent[:,:-1],
                 perceptual=dct>np.median(dct.flat[1:])).items()}


def analyze(data: bytes, width: int, window: int) -> dict:
    """Create images and measurements without executing input bytes."""
    start = perf_counter()
    cv2.setNumThreads(1)
    values = np.frombuffer(data, np.uint8)
    pe = inspect(data)
    gray = im.plot(values, width)
    rgb = im.plot(values, width, 3)
    model = im.model_image(values, width)
    groups, spectrum = descriptors(values, width)
    groups["pe"] = dict(valid=int(pe["valid"]), sections=len(pe["sections"]), imports=len(pe.get("imports", {})),
                        exports=len(pe.get("exports", [])), overlay=pe.get("overlay_bytes", 0),
                        signature=int(pe.get("signature_present", False)))
    resolution_features = {}
    for w in (64, 128, 256):
        measurements = groups if w == width else descriptors(values, w)[0]
        resolution_features[str(w)] = {key: measurements[key] for key in ("edges","texture","frequency")}
    images = dict(grayscale=im.png(gray), rgb=im.png(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)),
                  model=im.png(model), spectrum=im.png(spectrum))
    bits = {}
    for bit in range(8):
        layer = (values >> bit) & 1
        probability = float(layer.mean())
        bits[str(bit)] = dict(fraction=probability, entropy=im.entropy(np.array([1-probability, probability])))
        images[f"bit{bit}"] = im.png(im.plot(layer*255, width))
    pairs = values[:-1].astype(np.int32)*256 + values[1:]
    transitions = np.bincount(pairs, minlength=65536).reshape(256,256)
    density = im.scale(np.log1p(transitions))
    images["transition"] = im.png(density)
    images["transition_heatmap"] = im.png(cv2.applyColorMap(density, cv2.COLORMAP_VIRIDIS))
    images.update({name: im.png(im.gradients(model, name)["image"]) for name in (*im.KERNELS, "Canny")})
    regional_keys = ("entropy", "mean", "std", "edge_density", "glcm_contrast", "lbp_uniform", "high_frequency")
    regions = []
    stride = max(1, window//2)
    entropy_pixels = np.zeros(values.size, dtype=np.uint8)
    for offset in range(0, values.size, stride):
        block = values[offset:offset+window]
        probability = im.hist(block)
        local = cv2.resize(im.model_image(block, min(width, 32)), (24, 24), interpolation=cv2.INTER_AREA)
        derivative = cv2.Sobel(local, cv2.CV_32F, 1, 0)
        edge_density = float(np.mean(abs(derivative) > 20))
        q = local.astype(np.int16) // 16
        glcm_contrast = float(np.mean((q[:, 1:] - q[:, :-1])**2))
        neighbors = np.stack([np.roll(local, (dy, dx), axis=(0, 1)) >= local
                              for dy, dx in ((-1,-1),(-1,0),(-1,1),(0,1),(1,1),(1,0),(1,-1),(0,-1))])
        lbp_uniform = float(np.mean((neighbors != np.roll(neighbors, 1, axis=0)).sum(axis=0)[1:-1,1:-1] <= 2))
        high = float(np.mean(np.diff(local.astype(np.float32), axis=1)**2)
                     / max(float(np.var(local))*4, 1.0))
        regions.append(dict(start=offset, end=offset+block.size, size=int(block.size),
                            entropy=im.entropy(probability), mean=float(block.mean()), std=float(block.std()),
                            edge_density=edge_density, glcm_contrast=glcm_contrast, lbp_uniform=lbp_uniform,
                            high_frequency=high, histogram=np.bincount(block // 16,minlength=16).tolist(),
                            section=(section_at(pe, offset) or {}).get("name")))
        entropy_pixels[offset:offset+stride] = round(regions[-1]["entropy"]*255/8)
        if offset+window >= values.size:
            entropy_pixels[offset+stride:] = entropy_pixels[offset]
            break
    summary = np.array([[r[key] for key in regional_keys] for r in regions])
    med = np.median(summary, axis=0)
    deviation = abs(summary-med)/np.maximum(np.median(abs(summary-med), axis=0)*1.4826, [.2, 6, 6, .04, 2, .05, .04])
    anomaly = np.zeros(values.size, dtype=np.uint8)
    for i, region in enumerate(regions):
        region["score"] = float(deviation[i].max())
        region["driver"] = regional_keys[int(deviation[i].argmax())]
        end = regions[i+1]["start"] if i+1 < len(regions) else values.size
        anomaly[region["start"]:end] = min(255, round(region["score"]*32))
    images["entropy"] = im.png(cv2.applyColorMap(im.plot(entropy_pixels,width),cv2.COLORMAP_INFERNO))
    images["anomaly"] = im.png(cv2.applyColorMap(im.plot(anomaly,width),cv2.COLORMAP_MAGMA))
    images["anomaly_mask"] = im.png(im.plot((anomaly >= 112).astype(np.uint8)*255,width))
    return dict(size=len(data), width=width, window=window, pe=pe, images=images,
                features=groups, resolution_features=resolution_features, regions=regions, bits=bits, fingerprint=fingerprint(model),
                rgb_histogram=[im.hist(values[i::3]).tolist() for i in range(3)],
                resolutions={w: metrics["edges"]["Sobel"] for w,metrics in resolution_features.items()},
                hashes={name: hashlib.new(name,data,usedforsecurity=False).hexdigest()
                        for name in ("md5","sha1","sha256")},
                analyzed_at=datetime.now(timezone.utc).isoformat(), ms=(perf_counter()-start)*1000)


def decode(encoded: str) -> np.ndarray:
    """Decode an internally generated PNG."""
    import base64
    return cv2.imdecode(np.frombuffer(base64.b64decode(encoded), np.uint8), cv2.IMREAD_GRAYSCALE)


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    """Compute bounded cosine with explicit zero-vector handling."""
    norm = float(np.linalg.norm(a)*np.linalg.norm(b))
    return float(np.clip(np.dot(a,b)/norm,-1,1)) if norm else float(np.array_equal(a,b))


def compare(a: dict, b: dict, include_image: bool = True) -> dict:
    """Measure visual, distribution and section agreement."""
    ah, bh = (np.array(item["features"]["histogram"]) for item in (a,b))
    xa, xb = (decode(item["images"]["model"]) for item in (a,b))
    sections = [{s["name"]: s["end"]-s["start"] for s in item["pe"]["sections"]} for item in (a,b)]
    ta, tb = (item["features"]["texture"] for item in (a,b))
    result = dict(sha_match=a["hashes"]["sha256"]==b["hashes"]["sha256"],
                  ssim=float(structural_similarity(xa, xb, data_range=255)),
                  histogram_intersection=float(np.minimum(ah,bh).sum()),
                  histogram_correlation=cosine(ah-ah.mean(),bh-bh.mean()),
                  chi_square=float(.5*np.sum((ah-bh)**2/np.maximum(ah+bh,1e-12))),
                  bhattacharyya=float(np.sqrt(max(0,1-np.sqrt(ah*bh).sum()))),
                  cosine=cosine(xa.astype(float).ravel(),xb.astype(float).ravel()),
                  euclidean=float(np.linalg.norm((xa.astype(float)-xb)/255)),
                  glcm_cosine=cosine(np.array([ta[k] for k in im.PROPS]),np.array([tb[k] for k in im.PROPS])),
                  lbp_cosine=cosine(np.array(ta["lbp"]),np.array(tb["lbp"])),
                  entropy_difference=abs(a["features"]["entropy"]["global"]-b["features"]["entropy"]["global"]),
                  section_differences={k:[sections[0].get(k),sections[1].get(k)]
                                       for k in sorted(sections[0].keys() | sections[1].keys())},
                  hash_similarity={k:sum(x==y for x,y in zip(v,b["fingerprint"][k]))/len(v)
                                   for k,v in a["fingerprint"].items()})
    if include_image:
        result["difference"] = im.png(cv2.applyColorMap(cv2.absdiff(xa,xb),cv2.COLORMAP_INFERNO))
    return result
