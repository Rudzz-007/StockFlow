"""Use up to eight complete weeks. Today's partial sales are excluded."""

from datetime import timedelta
import numpy as np
from sklearn.cluster import KMeans
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from xgboost import XGBRegressor


def features(history, weekday):
    return [weekday, history[-1], history[-7], np.mean(history[-7:])]


def forecast(history, today):
    x = [
        features(history[:i], (today.weekday() + i - len(history)) % 7)
        for i in range(7, len(history))
    ]
    model = XGBRegressor(n_estimators=35, max_depth=3, random_state=42, n_jobs=1)
    model.fit(x, history[7:])
    values = history.copy()
    for i in range(7):
        row = features(values, (today.weekday() + i) % 7)
        values.append(max(0, float(model.predict([row])[0])))
    return round(sum(values[-7:]))


def analyze(items, records, today):
    counts = {(r.product, r.day): r.units for r in records}
    results, vectors, eligible = [], [], []
    with threadpool_limits(limits=1):
        for item in items:
            days = min(56, (today - item.created).days)
            series = [
                counts.get((item.id, today - timedelta(days=i)), 0)
                for i in range(days, 0, -1)
            ]
            result = dict(
                sku=item.sku, days=days, forecast=None, unusual=None, segment=None
            )
            results.append(result)
            if days < 28 or not sum(series):
                continue
            result["forecast"] = forecast(series, today)
            detector = IsolationForest(
                random_state=42, n_estimators=80, contamination=0.05
            )
            # Score yesterday within the window so a new extreme can be isolated.
            detector.fit(np.array(series).reshape(-1, 1))
            result["unusual"] = bool(detector.predict([[series[-1]]])[0] == -1)
            eligible.append(result)
            vectors.append([np.mean(series), np.std(series)])
        if len(set(map(tuple, vectors))) >= 3:
            labels = KMeans(n_clusters=3, n_init=10, random_state=42).fit_predict(
                StandardScaler().fit_transform(vectors)
            )
            means = np.array(vectors)[:, 0]
            order = sorted(set(labels), key=lambda k: means[labels == k].mean())
            for result, label in zip(eligible, labels):
                result["segment"] = ["Slower", "Moderate", "Faster"][order.index(label)]
    return results
