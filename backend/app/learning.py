"""Local labeled datasets, grouped evaluation, and versioned inference."""
import hashlib
import json
from itertools import combinations
import threading
import tracemalloc
from time import perf_counter
from uuid import uuid4

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, confusion_matrix, precision_recall_fscore_support,
                             roc_auc_score)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from .store import ROOT

LOCK = threading.Lock()
PATH = ROOT / "models.joblib"
DATASET = ROOT / "dataset.json"
EXPERIMENTS = ROOT / "experiments.json"
GROUPS = ("histogram", "edges", "texture", "frequency", "entropy", "pe")


def atomic_json(path, value):
    """Atomically publish complete metadata."""
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    temporary.replace(path)


def vector(features: dict, groups: tuple) -> tuple[list, list]:
    """Flatten named feature groups in a deterministic order."""
    names, values = [], []
    for group in groups:
        items = features[group]
        for key, value in sorted(items.items()) if isinstance(items, dict) else [(group, items)]:
            sequence = value if isinstance(value, list) else [value]
            values.extend(sequence)
            names.extend(f"{group}.{key}.{i}" for i in range(len(sequence)))
    return names, values


def dataset(rows: list[dict]) -> dict:
    """Persist labeled records after checking exact duplicates."""
    seen = set()
    for row in rows:
        if row["sha"] in seen:
            raise ValueError("Veri setinde tekrarlı SHA-256 var.")
        seen.add(row["sha"])
    with LOCK:
        atomic_json(DATASET, rows)
    return {"samples": len(rows), "groups": len({r["group"] for r in rows})}


def estimators(seed: int, count: int) -> dict:
    """Build four comparable CPU estimators."""
    return {
        "Random Forest": RandomForestClassifier(n_estimators=100, random_state=seed, class_weight="balanced"),
        "SVM": make_pipeline(StandardScaler(), SVC(probability=True, random_state=seed)),
        "KNN": make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=min(count,5))),
        "Logistic Regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, random_state=seed)),
    }


def metrics(model, x, y) -> dict:
    """Calculate held-out metrics with explicit class ordering."""
    predicted = model.predict(x)
    labels = model.classes_
    precision, recall, f1, _ = precision_recall_fscore_support(
        y, predicted, labels=labels, average="macro", zero_division=0)
    matrix = confusion_matrix(y, predicted, labels=labels)
    result = dict(accuracy=float(accuracy_score(y,predicted)), precision=float(precision), recall=float(recall),
                  macro_f1=float(f1), labels=labels.tolist(), confusion_matrix=matrix.tolist())
    if len(labels) == 2:
        tn, fp, fn, tp = matrix.ravel()
        positive = "malware" if "malware" in labels else labels[1]
        scores = model.predict_proba(x)[:,list(labels).index(positive)]
        result.update(fpr=float(fp/max(fp+tn,1)), fnr=float(fn/max(fn+tp,1)),
                      roc_auc=float(roc_auc_score(y==positive,scores)),
                      pr_auc=float(average_precision_score(y==positive,scores)))
    return result


def variant_metrics(rows: list[dict]) -> dict:
    """Score perceptual-hash agreement against same-group labels."""
    scores, labels = [], []
    for a,b in combinations(rows[:300],2):
        if a["label"] != b["label"] or a["family"] != b["family"]:
            continue
        x, y = (r["fingerprint"]["perceptual"] for r in (a,b))
        scores.append(sum(i==j for i,j in zip(x,y))/len(x))
        labels.append(int(a["group"]==b["group"]))
    if len(set(labels)) < 2:
        return {"status":"insufficient_pairs", "pairs":len(labels)}
    return dict(pairs=len(labels),roc_auc=float(roc_auc_score(labels,scores)),
                pr_auc=float(average_precision_score(labels,scores)))


def unknown_family_metrics(rows: list[dict], seed: int) -> dict:
    """Measure abstention on a completely excluded family using an explicit confidence threshold."""
    families = sorted({r["family"] for r in rows if r["family"]})
    if len(families) < 3:
        return {"status":"at_least_three_families_required"}
    runs = {}
    for unseen in families:
        unknown = [r for r in rows if r["family"]==unseen]
        excluded = {r["group"] for r in unknown}
        known = [r for r in rows if r["family"] and r["family"] != unseen and r["group"] not in excluded]
        if len({r["family"] for r in known}) < 2:
            continue
        x = np.array([vector(r["features"],GROUPS)[1] for r in known])
        y = [r["family"] for r in known]
        model = RandomForestClassifier(n_estimators=70,random_state=seed,class_weight="balanced").fit(x,y)
        evaluation = [vector(r["features"],GROUPS)[1] for r in unknown]
        runs[unseen] = dict(samples=len(unknown),
                            abstention_rate=float(np.mean(model.predict_proba(evaluation).max(axis=1)<.75)))
    return runs or {"status":"insufficient_independent_groups"}


def train(seed: int, experiment: bool = False) -> dict:
    """Select by grouped validation and report on a separate grouped test."""
    with LOCK:
        if not DATASET.exists():
            raise ValueError("Önce yerel etiketli veri seti içe aktarılmalı.")
        rows = json.loads(DATASET.read_text())
        version = uuid4().hex
        trained, results = {}, {}
        for task in ("binary", "family"):
            subset = [r for r in rows if task=="binary" or r["label"]=="malware" and r["family"]]
            y = np.array([r["label" if task=="binary" else "family"] for r in subset])
            labels = set(y)
            if len(labels) < 2:
                continue
            group_ids = [r["group"] for r in subset]
            splitter = StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=seed)
            if min(len({r["group"] for r,label in zip(subset,y) if label==target}) for target in labels) < 3:
                raise ValueError(f"{task}: her sınıf için en az üç bağımsız grup gerekli.")
            folds = [evaluation for _, evaluation in splitter.split(np.zeros(len(y)),y,group_ids)]
            if any(set(y[fold]) != labels for fold in folds):
                raise ValueError(f"{task}: her sınıfı içeren üç ayrık grup kümesi oluşturulamadı.")
            fit, validation, test = folds
            configs = {"all": GROUPS}
            if experiment:
                configs.update({g:(g,) for g in GROUPS})
                configs.update({f"without_{g}":tuple(t for t in GROUPS if t != g) for g in GROUPS})
                configs["image_only"] = GROUPS[:-1]
                for width in (64,128,256):
                    configs[f"width_{width}"] = GROUPS[:-1]
            results[task] = {}
            for name, groups in configs.items():
                names = vector(subset[0]["features"],groups)[0]
                def feature_row(r):
                    values = r["features"]
                    if name.startswith("width_"):
                        values = dict(values, **r["resolution_features"][name.split("_")[1]])
                    return vector(values,groups)[1]
                x = np.array([feature_row(r) for r in subset])
                leaderboard = {}
                models = estimators(seed,len(fit))
                for algorithm, model in models.items():
                    start = perf_counter()
                    tracemalloc.start()
                    try:
                        model.fit(x[fit],y[fit])
                        memory = tracemalloc.get_traced_memory()[1]
                    finally:
                        tracemalloc.stop()
                    leaderboard[algorithm] = dict(validation=metrics(model,x[validation],y[validation]),
                                                  fit_seconds=perf_counter()-start, python_peak_bytes=memory)
                best = max(leaderboard, key=lambda k: leaderboard[k]["validation"]["macro_f1"])
                results[task][name] = dict(selected=best, candidates=leaderboard,
                                           test=metrics(models[best],x[test],y[test]),
                                           split=dict(train=len(fit), validation=len(validation), test=len(test)))
                if name == "all":
                    trained[task] = dict(model=models[best], groups=groups, names=names,
                                         baseline=np.median(x[fit],axis=0))
                    if task=="binary":
                        benign = x[fit][y[fit]=="benign"]
                        trained[task]["anomaly"] = make_pipeline(
                            StandardScaler(), IsolationForest(random_state=seed)).fit(benign)
        if not results:
            raise ValueError("Eğitim için en az iki etiketli sınıf gerekli.")
        summary = dict(version=version, seed=seed, metrics=results,
                       dataset_sha256=hashlib.sha256(DATASET.read_bytes()).hexdigest())
        if experiment:
            summary["variants"] = variant_metrics(rows)
            summary["unknown_family"] = unknown_family_metrics(rows,seed)
            history = json.loads(EXPERIMENTS.read_text()) if EXPERIMENTS.exists() else []
            atomic_json(EXPERIMENTS,[summary,*history][:30])
        else:
            temporary = PATH.with_suffix(".tmp")
            joblib.dump(dict(summary=summary,tasks=trained),temporary)
            temporary.replace(PATH)
        return summary


def load() -> dict | None:
    """Load an artifact generated by this installation only."""
    return joblib.load(PATH) if PATH.exists() else None


def predict(features: dict, artifact: dict | None) -> dict:
    """Apply conservative abstention and per-sample baseline perturbations."""
    if artifact is None:
        return dict(status="untrained", decision="unknown", version=None, tasks={})
    tasks = {}
    for task, item in artifact["tasks"].items():
        model = item["model"]
        x = np.array(vector(features,item["groups"])[1])
        probabilities = model.predict_proba(x[None,:])[0]
        index = int(probabilities.argmax())
        confidence = float(probabilities[index])
        top = np.argsort(np.abs(x-item["baseline"]))[-32:]
        modified = np.repeat(x[None,:],len(top),axis=0)
        modified[np.arange(len(top)),top] = item["baseline"][top]
        delta = confidence-model.predict_proba(modified)[:,index]
        impacts = sorted(zip(top,delta),key=lambda pair:abs(pair[1]),reverse=True)[:8]
        tasks[task] = dict(label=str(model.classes_[index]) if confidence >= .75 else "unknown",
                           confidence=confidence, contributions=[dict(feature=item["names"][i], delta=float(d))
                                                                  for i,d in impacts])
        if "anomaly" in item:
            tasks[task]["anomaly_score"] = float(item["anomaly"].decision_function(x[None,:])[0])
    binary = tasks.get("binary",{})
    decision = binary.get("label","unknown")
    if decision != "malware" and binary.get("anomaly_score",0) < 0:
        decision = "anomalous"
    return dict(status="trained", version=artifact["summary"]["version"], decision=decision, tasks=tasks)
