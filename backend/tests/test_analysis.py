import struct

import numpy as np
import pytest

from app.analysis import analyze, compare, decode, section_at
from app.imaging import entropy, gradients, hist, manual, plot
from app.static_pe import inspect


def inert_pe():
    """A PE-shaped data fixture with a non-executable section and no entry point."""
    data = bytearray(1024)
    data[:2] = b"MZ"
    struct.pack_into("<I",data,60,128)
    data[128:132] = b"PE\0\0"
    struct.pack_into("<HHIIIHH",data,132,0x14c,1,0,0,0,224,0x2102)
    o = 152
    for offset,value in {0:0x10b,28:0x400000,32:4096,36:512,56:8192,60:512,68:3,92:16}.items():
        struct.pack_into("<I",data,o+offset,value)
    section = o+224
    struct.pack_into("<8sIIIIIIHHI",data,section,b".data",512,4096,512,512,0,0,0,0,0x40000040)
    data[512:] = bytes(range(256))*2
    return bytes(data)


def test_byteplots_and_histogram():
    values = np.array([1,2,3,4,255],np.uint8)
    assert plot(values,3).tolist()==[[1,2,3],[4,255,0]]
    assert plot(values,2,3).tolist()==[[[1,2,3],[4,255,0]]]
    assert hist(values)[0]==0
    assert hist(values)[255]==.2
    assert entropy(hist(np.arange(256,dtype=np.uint8)))==8
    analysis = analyze(values.tobytes(),32,256)
    assert decode(analysis["images"]["bit0"]).ravel()[:6].tolist()==[255,0,255,0,255,0]
    assert analysis["bits"]["0"]["fraction"]==.6
    assert analysis["rgb_histogram"][2][3]==1


@pytest.mark.parametrize("name",["Roberts","Prewitt","Sobel","Scharr","Laplacian"])
def test_manual_convolution(name):
    image = np.tile(np.arange(8,dtype=np.uint8),(8,1))
    assert gradients(image,name)["max_error"]==0
    assert manual(image,np.array([[0,0,0],[-1,0,1],[0,0,0]]))[3,3]==2


def test_pe_and_similarity():
    data = inert_pe()
    pe = inspect(data)
    assert pe["valid"] and pe["type"]=="DLL"
    assert section_at(pe,511)["name"]=="PE Header"
    assert section_at(pe,512)["name"]==".data"
    assert section_at(pe,1024) is None
    assert pe["signature_verified"] is None
    assert inspect(b"MZ")["valid"] is False
    original = analyze(data,64,256)
    altered = analyze(data[:-5]+b"12345",64,256)
    assert compare(original,original)["ssim"]==1
    assert compare(original,altered)["sha_match"] is False
