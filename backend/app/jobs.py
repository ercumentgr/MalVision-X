"""Bounded local asynchronous jobs."""
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from uuid import uuid4

pool = ThreadPoolExecutor(max_workers=2)
jobs = {}
lock = Lock()


def submit(function, *args) -> dict:
    """Queue work with a bounded backlog."""
    with lock:
        if sum(j["status"] in ("Queued","Running") for j in jobs.values()) >= 6:
            raise ValueError("İş kuyruğu dolu.")
        for key in list(jobs)[:-99]:
            if jobs[key]["status"] not in ("Queued","Running"):
                del jobs[key]
        identifier = uuid4().hex
        job = dict(id=identifier,status="Queued",progress=0)
        jobs[identifier] = job

        def run():
            with lock:
                job.update(status="Running",progress=10)
            try:
                output = function(*args)
                with lock:
                    job.update(status="Completed",progress=100,result=output)
            except ValueError as error:
                with lock:
                    job.update(status="Failed",error=str(error))
            except Exception:
                with lock:
                    job.update(status="Failed",error="İş tamamlanamadı.")

        job["future"] = pool.submit(run)
        return snapshot(job)


def snapshot(job: dict) -> dict:
    """Expose serializable job state."""
    return {k:v for k,v in job.items() if k!="future"}
