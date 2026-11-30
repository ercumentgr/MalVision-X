"""MalVision X local REST application."""
import csv
import hashlib
import json
import logging
import os
import subprocess
import sys
from io import StringIO
from typing import Annotated, Literal
from uuid import uuid4

import cv2
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import imaging, jobs, learning, report
from .analysis import MAX_BYTES, compare, cosine, decode, section_at
from .store import Record, Session

app = FastAPI(title="MalVision X", version="1.0.0")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost","127.0.0.1","testserver"])
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173","http://127.0.0.1:5173"],
                   allow_methods=["GET","POST","DELETE"], allow_headers=["Content-Type"])
P = "/api/v1"
LOGGER = logging.getLogger(__name__)


class BodyLimit:
    """Cap streamed requests before multipart parsing, including chunked uploads."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > MAX_BYTES + 65536:
                await Response("Request too large", status_code=413)(scope, receive, send)
                return
            if not message.get("more_body", False):
                break

        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type":"http.request","body":bytes(body),"more_body":False}

        await self.app(scope, replay, send)


app.add_middleware(BodyLimit)


def row(s, identifier: str) -> Record:
    """Fetch an analysis or return a standard 404."""
    item = s.get(Record,identifier)
    if item is None:
        raise HTTPException(404,"Analiz bulunamadı.")
    return item


def full(item: Record) -> dict:
    """Combine internal data for comparisons."""
    return dict(item.result, images=item.images)


def queue(*args):
    """Translate a full queue into a retryable HTTP response."""
    try:
        return jobs.submit(*args)
    except ValueError as error:
        raise HTTPException(429,str(error)) from error


def process(data: bytes, filename: str, width: int, window: int, rerun: bool, demo: bool) -> dict:
    """Run isolated analysis, apply current models and persist the output."""
    artifact = None if demo else learning.load()
    version = artifact["summary"]["version"] if artifact else "untrained"
    digest = hashlib.sha256(data).hexdigest()
    identity = f"v2:{digest}:{width}:{window}:{version}:{demo}"
    with Session() as s:
        previous = s.scalar(select(Record).where(Record.identity==identity))
        if previous and not rerun:
            return {"analysis_id":previous.id,"cached":True}
    environment = {k:v for k,v in os.environ.items() if k in ("PATH","LD_LIBRARY_PATH","SYSTEMROOT")}
    environment.update(OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1")
    try:
        output = subprocess.run([sys.executable,"-m","app.worker",str(width),str(window)],
                                input=data,capture_output=True,timeout=35,check=True,env=environment)
    except subprocess.TimeoutExpired as error:
        raise ValueError("Analiz zaman sınırını aştı.") from error
    except subprocess.CalledProcessError as error:
        LOGGER.warning("Static worker exit status %s",error.returncode)
        raise ValueError("İzole analiz işlemi başarısız oldu.") from error
    result = json.loads(output.stdout)
    images = result.pop("images")
    prediction = learning.predict(result["features"],artifact)
    if demo:
        prediction["status"] = "demo"
    result.update(filename=filename, demo=demo, prediction=prediction)
    with Session() as s:
        previous = s.scalar(select(Record).where(Record.identity==identity))
        if previous:
            if rerun:
                previous.result = dict(result,id=previous.id)
                previous.images = images
                s.commit()
            return {"analysis_id":previous.id,"cached":not rerun}
        result["id"] = uuid4().hex
        s.add(Record(id=result["id"],identity=identity,result=result,images=images))
        try:
            s.commit()
        except IntegrityError:
            s.rollback()
            previous = s.scalar(select(Record).where(Record.identity==identity))
            if previous:
                return {"analysis_id":previous.id,"cached":True}
            raise
    return {"analysis_id":result["id"],"cached":False}


@app.get(P+"/health")
def health():
    return {"status":"ok","max_bytes":MAX_BYTES}


@app.post(P+"/analyze",status_code=202)
async def upload(file: UploadFile = File(), width: Annotated[int,Form(ge=0,le=1024)]=0,
                 window: Annotated[int,Form(ge=256,le=16384)]=1024,
                 demo: Annotated[bool,Form()]=False, rerun: Annotated[bool,Form()]=False):
    try:
        data = await file.read(MAX_BYTES+1)
        name = (file.filename or "sample").replace("\\","/").rsplit("/",1)[-1][:180]
    finally:
        await file.close()
    if len(data)>MAX_BYTES:
        raise HTTPException(413,"Dosya sınırı 2 MiB.")
    if not data:
        raise HTTPException(422,"Dosya boş.")
    if not demo and name.lower().rsplit(".",1)[-1] not in ("exe","dll"):
        raise HTTPException(415,"EXE veya DLL yükleyin.")
    if width and width<32:
        raise HTTPException(422,"Genişlik 0 veya 32–1024 olmalı.")
    return queue(process,data,name,width or (64 if len(data)<65536 else 256 if len(data)<524288 else 512),window,rerun,demo)


@app.get(P+"/jobs/{identifier}")
def job_status(identifier: str):
    with jobs.lock:
        if identifier not in jobs.jobs:
            raise HTTPException(404,"İş bulunamadı.")
        return jobs.snapshot(jobs.jobs[identifier])


@app.delete(P+"/jobs/{identifier}")
def job_cancel(identifier: str):
    with jobs.lock:
        job = jobs.jobs.get(identifier)
        if not job:
            raise HTTPException(404,"İş bulunamadı.")
        if not job["future"].cancel():
            raise HTTPException(409,"Yalnızca sıradaki işler iptal edilebilir.")
        job.update(status="Cancelled")
        return jobs.snapshot(job)


@app.get(P+"/analyses")
def analyses(limit: Annotated[int,Query(ge=1,le=100)]=50, offset: Annotated[int,Query(ge=0)]=0):
    with Session() as s:
        records = s.scalars(select(Record).order_by(Record.result["analyzed_at"].as_string().desc()).offset(offset).limit(limit))
        return [{k:r.result[k] for k in ("id","filename","size","analyzed_at","hashes","prediction","ms")} for r in records]


@app.get(P+"/analyses/{identifier}")
def analysis(identifier: str):
    with Session() as s:
        return row(s,identifier).result


@app.get(P+"/analyses/{identifier}/images")
def images(identifier: str):
    with Session() as s:
        return row(s,identifier).images


@app.get(P+"/analyses/{identifier}/features")
@app.get(P+"/analyses/{identifier}/regions")
@app.get(P+"/analyses/{identifier}/pe")
def field(identifier: str, request: Request):
    with Session() as s:
        return row(s,identifier).result[request.url.path.rsplit("/",1)[-1]]


@app.get(P+"/analyses/{identifier}/pixel")
def pixel(identifier: str, x: Annotated[int,Query(ge=0)], y: Annotated[int,Query(ge=0)], rgb: bool=False):
    with Session() as s:
        item = row(s,identifier)
        width, length, pe = (item.result[k] for k in ("width","size","pe"))
        channels = 3 if rgb else 1
        start = (y*width+x)*channels
        if x>=width or start>=length:
            raise HTTPException(404,"Piksel padding alanında veya görüntü dışında.")
        values = decode(item.images["grayscale"]).ravel()
        return [dict(offset=i, decimal=int(values[i]), hex=f"{values[i]:02X}", binary=f"{values[i]:08b}",
                     section=section_at(pe,i), regions=[r for r in item.result["regions"]
                                                       if r["start"]<=i<r["end"]])
                for i in range(start,min(start+channels,length))]


@app.get(P+"/analyses/{identifier}/lab")
def lab(identifier: str, algorithm: str="Sobel", size: Annotated[int,Query(ge=3,le=7)]=3,
        x: Annotated[int,Query(ge=0,lt=128)]=64, y: Annotated[int,Query(ge=0,lt=128)]=64):
    if size not in (3,5,7):
        raise HTTPException(422,"Kernel boyutu 3, 5 veya 7 olmalı.")
    with Session() as s:
        image = decode(row(s,identifier).images["model"])
    if algorithm in (*imaging.KERNELS,"Canny"):
        if algorithm in ("Sobel","Prewitt") and size not in (3,5):
            raise HTTPException(422,"Sobel ve Prewitt için 3 veya 5 seçin.")
        details = imaging.gradients(image,algorithm,size)
        result = {k:v for k,v in details.items() if k not in ("image","gx","gy")}
        result["image"] = imaging.png(details["image"])
        result["gradient_images"] = {axis: imaging.png(imaging.scale(details[axis])) for axis in ("gx","gy")
                                     if details.get(axis) is not None}
        if "kernel_x" in result:
            result["steps"] = {}
            for axis in ("x","y"):
                kernel = result.get(f"kernel_{axis}")
                if kernel is None:
                    continue
                matrix = np.asarray(kernel)
                h,w = matrix.shape
                padded = np.pad(image,((h//2,h-h//2-1),(w//2,w-w//2-1)),mode="edge")
                neighborhood = padded[y:y+h,x:x+w]
                products = neighborhood*matrix
                result["steps"][axis] = dict(neighborhood=neighborhood.tolist(),products=products.tolist(),
                                              total=float(products.sum()))
        return result
    transforms = imaging.transforms(image,size)
    if algorithm not in transforms:
        raise HTTPException(422,"Algoritma bulunamadı.")
    output = transforms[algorithm]
    result = {"image":imaging.png(output)}
    if algorithm in ("Otsu","Global threshold","Adaptive threshold","Opening","Closing"):
        _, _, stats, _ = cv2.connectedComponentsWithStats(output)
        result["components"] = stats[1:101].tolist()
    return result


@app.get(P+"/analyses/{identifier}/similar")
def similar(identifier: str):
    with Session() as s:
        item = row(s,identifier)
        candidates = s.scalars(select(Record).where(Record.id!=identifier)).all()
        baseline = np.array(item.result["features"]["histogram"])
        shortlist = sorted(candidates,key=lambda r: -cosine(baseline,np.array(r.result["features"]["histogram"])))[:30]
        current = full(item)
        matches = [dict(id=r.id,filename=r.result["filename"],**compare(current,full(r),False)) for r in shortlist]
    return sorted(matches,key=lambda match:-match["ssim"])[:10]


class Pair(BaseModel):
    """Two stored analysis identifiers."""
    left: str
    right: str


@app.post(P+"/compare")
def compare_route(pair: Pair):
    with Session() as s:
        return compare(full(row(s,pair.left)),full(row(s,pair.right)))


class Label(BaseModel):
    """Local analysis labels supplied by the operator."""
    analysis_id: str
    label: Literal["benign","malware"]
    family: str = Field(default="",max_length=100)
    group: str = Field(min_length=1,max_length=100)


@app.post(P+"/datasets/import")
def import_dataset(labels: Annotated[list[Label],Field(min_length=1,max_length=2000)]):
    with Session() as s:
        rows = []
        for label in labels:
            if label.family and label.label!="malware":
                raise HTTPException(422,"Aile etiketi yalnızca malware sınıfına uygulanır.")
            item = row(s,label.analysis_id).result
            if item.get("demo") or not item["pe"]["valid"]:
                raise HTTPException(422,"Eğitim için demo dışındaki geçerli PE analizlerini seçin.")
            rows.append(dict(label=label.label,family=label.family.strip(),group=label.group,
                             sha=item["hashes"]["sha256"],features=item["features"],
                             fingerprint=item["fingerprint"], resolution_features=item["resolution_features"]))
    try:
        return learning.dataset(rows)
    except ValueError as error:
        raise HTTPException(422,str(error)) from error


class Training(BaseModel):
    """Reproducible training seed."""
    seed: int = Field(default=42,ge=0,le=2**32-1)


@app.post(P+"/models/train",status_code=202)
@app.post(P+"/experiments/run",status_code=202)
def train(body: Training, request: Request):
    return queue(learning.train,body.seed,request.url.path.endswith("/run"))


@app.get(P+"/models/status")
@app.get(P+"/models/metrics")
def model_status():
    artifact = learning.load()
    return dict(status="trained",**artifact["summary"]) if artifact else {"status":"untrained"}


@app.get(P+"/experiments")
def experiments(format: Literal["json","csv"]="json"):
    rows = json.loads(learning.EXPERIMENTS.read_bytes()) if learning.EXPERIMENTS.exists() else []
    if format=="json":
        return rows
    buf = StringIO()
    out = csv.writer(buf)
    out.writerow(["version","task","features","algorithm","accuracy","macro_f1"])
    for run in rows:
        for task, configs in run["metrics"].items():
            for name,value in configs.items():
                out.writerow([run["version"],task,name,value["selected"],value["test"]["accuracy"],value["test"]["macro_f1"]])
    return Response(buf.getvalue(),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=experiments.csv"})


@app.get(P+"/reports/{identifier}")
def reports(identifier: str, format: Literal["json","pdf"]="json"):
    matches = similar(identifier)
    with Session() as s:
        item = row(s,identifier)
        payload = dict(item.result, similar=matches)
        if format=="pdf":
            return Response(report.pdf(payload,item.images),media_type="application/pdf",
                            headers={"Content-Disposition":f"attachment; filename=malvision-{item.id}.pdf"})
        return dict(schema="malvision.analysis.v1",**payload)


@app.delete(P+"/analyses/{identifier}",status_code=204)
def delete(identifier: str):
    with Session() as s:
        s.delete(row(s,identifier))
        s.commit()
    return Response(status_code=204)


DIST = Path(os.environ.get("MALVISION_FRONTEND", "../frontend/dist"))
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="frontend")
