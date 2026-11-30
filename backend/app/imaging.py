"""Byteplots and classical image operations."""
import base64
from time import perf_counter

import cv2
import numpy as np
import pywt
from skimage.feature import graycomatrix, graycoprops, hog, local_binary_pattern

KERNELS = {
    "Roberts": [[1, 0], [0, -1]],
    "Prewitt": [[-1, 0, 1]] * 3,
    "Sobel": [[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]],
    "Scharr": [[-3, 0, 3], [-10, 0, 10], [-3, 0, 3]],
    "Laplacian": [[0, 1, 0], [1, -4, 1], [0, 1, 0]],
}
PROPS = ("contrast", "correlation", "energy", "homogeneity", "dissimilarity", "ASM")


def plot(values: np.ndarray, width: int, channels: int = 1) -> np.ndarray:
    """Group bytes into rows and pad only at the end."""
    stride = width * channels
    padded = np.pad(values, (0, -len(values) % stride))
    return padded.reshape((-1, width) if channels == 1 else (-1, width, channels))


def hist(values: np.ndarray) -> np.ndarray:
    """Return normalized byte counts."""
    return np.bincount(values.ravel(), minlength=256) / max(1, values.size)


def entropy(probabilities: np.ndarray) -> float:
    """Return Shannon entropy in bits."""
    positive = probabilities[probabilities > 0]
    return float(-np.sum(positive * np.log2(positive)))


def png(image: np.ndarray) -> str:
    """Encode a generated image for JSON transport."""
    ok, data = cv2.imencode(".png", image)
    if not ok:
        raise ValueError("PNG")
    return base64.b64encode(data).decode("ascii")


def scale(image: np.ndarray) -> np.ndarray:
    """Map the observed range to eight-bit intensities."""
    return cv2.normalize(image, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)


def manual(image: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    """Apply a kernel as cross-correlation, matching OpenCV filter2D."""
    height, width = kernel.shape
    y, x = height // 2, width // 2
    padded = np.pad(image, ((y, height-y-1), (x, width-x-1)), mode="edge")
    windows = np.lib.stride_tricks.sliding_window_view(padded, kernel.shape)
    return np.einsum("ijkl,kl->ij", windows, kernel, dtype=np.float64).astype(np.float32)


def kernels(name: str, size: int = 3) -> tuple[np.ndarray, np.ndarray | None]:
    """Return derivative stencils for both axes where applicable."""
    x = np.asarray(KERNELS[name], dtype=np.float32)
    if size == 5 and name in ("Sobel", "Prewitt"):
        if name == "Sobel":
            derivative, smoothing = cv2.getDerivKernels(1, 0, 5)
            x = smoothing @ derivative.T
        else:
            x = np.outer(np.ones(5), [-1, -1, 0, 1, 1]).astype(np.float32)
    y = x.T if name != "Laplacian" else None
    if name == "Roberts":
        y = np.fliplr(x).copy()
    return x, y


def gradients(image: np.ndarray, name: str, size: int = 3) -> dict:
    """Compute gradient responses, density, runtime and reference error."""
    if name == "Canny":
        start = perf_counter()
        result = cv2.Canny(image, 50, 150)
        return dict(image=result, density=float(np.mean(result > 0)), ms=(perf_counter()-start)*1000)
    x, y = kernels(name, size)
    start = perf_counter()
    gx = manual(image, x)
    gy = manual(image, y) if y is not None else None
    magnitude = np.hypot(gx, gy) if gy is not None else abs(gx)
    ms = (perf_counter()-start)*1000
    reference = cv2.filter2D(image, cv2.CV_32F, x, borderType=cv2.BORDER_REPLICATE)
    return dict(image=scale(magnitude), gx=gx, gy=gy, density=float(np.mean(magnitude > 20)),
                ms=ms, max_error=float(np.max(abs(reference-gx))), kernel_x=x.tolist(),
                kernel_y=y.tolist() if y is not None else None)


def features(image: np.ndarray) -> tuple[dict, np.ndarray]:
    """Compute texture and frequency descriptors on a real-pixel rectangle."""
    matrix = graycomatrix(image // 16, [1], [0, np.pi/2], levels=16, symmetric=True, normed=True)
    output = {key: float(graycoprops(matrix, key).mean()) for key in PROPS}
    lbp = local_binary_pattern(image, 8, 1, method="uniform").astype(np.uint8)
    output["lbp"] = (np.bincount(lbp.ravel(), minlength=10) / lbp.size).tolist()
    output["hog"] = hog(image, pixels_per_cell=(8, 8), cells_per_block=(1, 1)).reshape(-1, 9).mean(0).tolist()
    output["gabor"] = [float(np.std(cv2.filter2D(image, cv2.CV_32F,
                        cv2.getGaborKernel((9, 9), 2, angle, 4, 0.5))))
                       for angle in (0, np.pi/4, np.pi/2, 3*np.pi/4)]
    floating = image.astype(np.float32)
    local_mean = cv2.blur(floating, (5, 5))
    output["local_std"] = float(np.sqrt(np.maximum(cv2.blur(floating**2, (5, 5))-local_mean**2, 0)).mean())
    output["texture_entropy"] = entropy(hist(lbp))
    power = abs(np.fft.fftshift(np.fft.fft2(image - image.mean())))**2
    yy, xx = np.ogrid[:image.shape[0], :image.shape[1]]
    low = ((yy-image.shape[0]//2)/image.shape[0])**2 + ((xx-image.shape[1]//2)/image.shape[1])**2 < .1**2
    total = max(float(power.sum()), 1.)
    output["low_frequency"] = float(power[low].sum()/total)
    output["high_frequency"] = float(power[~low].sum()/total)
    output["frequency_peak"] = float(power.max()/total)
    coefficients = cv2.dct(floating)
    output["dct_ac"] = float(np.sum(coefficients.ravel()[1:]**2)/max(float(np.sum(coefficients**2)), 1.))
    _, details = pywt.dwt2(floating, "haar")
    output["wavelet_detail"] = float(sum(np.mean(band**2) for band in details))
    return output, scale(np.log1p(power))


def model_image(values: np.ndarray, width: int) -> np.ndarray:
    """Resample complete rows only, with a fallback for tiny inputs."""
    complete = len(values) // width * width
    image = values[:complete].reshape(-1, width) if complete else values.reshape(1, -1)
    return cv2.resize(image, (128, 128), interpolation=cv2.INTER_AREA)


def transforms(image: np.ndarray, size: int) -> dict[str, np.ndarray]:
    """Produce filters, thresholds and morphology for the lab."""
    blur = cv2.GaussianBlur(image, (size, size), 0)
    _, otsu = cv2.threshold(image, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    mask = np.ones((size, size), np.uint8)
    return {
        "Mean": cv2.blur(image, (size, size)), "Gaussian": blur,
        "Median": cv2.medianBlur(image, size), "Bilateral": cv2.bilateralFilter(image, size, 35, 35),
        "Sharpen": cv2.addWeighted(image, 1.5, blur, -.5, 0),
        "High pass": cv2.absdiff(image, blur), "Low pass": blur,
        "Equalization": cv2.equalizeHist(image), "CLAHE": cv2.createCLAHE(2, (8, 8)).apply(image),
        "Global threshold": cv2.threshold(image, 127, 255, cv2.THRESH_BINARY)[1],
        "Adaptive threshold": cv2.adaptiveThreshold(image, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                                   cv2.THRESH_BINARY, size, 2),
        "Otsu": otsu, "Erosion": cv2.erode(otsu, mask), "Dilation": cv2.dilate(otsu, mask),
        "Opening": cv2.morphologyEx(otsu, cv2.MORPH_OPEN, mask),
        "Closing": cv2.morphologyEx(otsu, cv2.MORPH_CLOSE, mask),
        "Morphological gradient": cv2.morphologyEx(otsu, cv2.MORPH_GRADIENT, mask),
    }
