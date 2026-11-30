"""Verify model plumbing with artificial scalars, without publishing efficacy."""
from app import learning


def test_grouped_training_and_inference(monkeypatch,tmp_path):
    monkeypatch.setattr(learning,"DATASET",tmp_path/"dataset.json")
    monkeypatch.setattr(learning,"PATH",tmp_path/"models.joblib")
    rows=[]
    for label,base in (("benign",0),("malware",10)):
        for i in range(9):
            groups={key:{"value":base+i/10} for key in learning.GROUPS}
            rows.append(dict(sha=f"{label}{i}",label=label,group=f"{label}{i}",family="",features=groups))
    learning.dataset(rows)
    run=learning.train(42)
    assert run["metrics"]["binary"]["all"]["split"]==dict(train=6,validation=6,test=6)
    prediction=learning.predict(rows[0]["features"],learning.load())
    assert prediction["version"]==run["version"]
    assert prediction["status"]=="trained"
    assert prediction["tasks"]["binary"]["contributions"]
