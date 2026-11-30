import time

from fastapi.testclient import TestClient
from app.main import app


def enqueue(client, name, data, **settings):
    return client.post("/api/v1/analyze",files={"file":(name,data)},data=settings)


def finish(client, initial):
    assert initial.status_code==202, initial.text
    for _ in range(160):
        job = client.get("/api/v1/jobs/"+initial.json()["id"]).json()
        if job["status"] in ("Completed","Failed","Cancelled"):
            return job
        time.sleep(.1)
    raise AssertionError("Timeout")


def test_endpoints():
    with TestClient(app) as client:
        assert client.get("/api/v1/health").json()["status"]=="ok"
        assert enqueue(client,"a.exe",b"").status_code==422
        assert enqueue(client,"a.txt",b"x").status_code==415
        assert enqueue(client,"a.exe",b"x"*(2*1024*1024+1)).status_code==413
        data=b"MZ\x01\x02\x03"
        job=finish(client,enqueue(client,"../../bad.exe",data,width=64))
        assert job["status"]=="Completed",job
        identifier=job["result"]["analysis_id"]
        url="/api/v1/analyses/"+identifier
        record=client.get(url).json()
        assert record["filename"]=="bad.exe"
        assert record["prediction"]["status"]=="untrained"
        assert client.get(url+"/pe").json()["valid"] is False
        assert client.get(url+"/features").status_code==200
        assert client.get(url+"/images").json()["grayscale"]
        assert client.get(url+"/regions").json()[0]["start"]==0
        assert client.get(url+"/pixel?x=1&y=0&rgb=true").json()[1]["hex"]=="03"
        assert client.get(url+"/pixel?x=5&y=0").status_code==404
        assert client.get(url+"/lab?size=5").json()["max_error"]==0
        assert finish(client,enqueue(client,"bad.exe",data,width=64))["result"]["cached"]
        assert client.post("/api/v1/compare",json={"left":identifier,"right":identifier}).json()["ssim"]==1
        assert client.get("/api/v1/reports/"+identifier+"?format=pdf").content.startswith(b"%PDF")
        assert client.get("/api/v1/reports/"+identifier).json()["schema"]=="malvision.analysis.v1"
        assert client.get("/api/v1/analyses").json()[0]["id"]==identifier
        assert client.delete(url).status_code==204
        assert client.get(url).status_code==404


def test_untrained_and_missing_dataset():
    with TestClient(app) as client:
        assert client.get("/api/v1/models/status").json()["status"]=="untrained"
        job=finish(client,client.post("/api/v1/models/train",json={}))
        assert job["status"]=="Failed"
        assert "veri seti" in job["error"]
