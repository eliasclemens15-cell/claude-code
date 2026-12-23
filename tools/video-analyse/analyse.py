#!/usr/bin/env python3
"""Trainingsvideo auswerten: Skelett je Bild, Wiederholungen, Winkel, Tempo, Übersichtsbild.

Aufruf:  python analyse.py VIDEO --art bank|beuge|heben --aus ORDNER [--von 6 --bis 31]
Ausgabe: ergebnis.json, winkel.csv, uebersicht.jpg, punkte.npz (Zwischenspeicher)
Erkennung: RTMPose über rtmlib (dasselbe Modell wie in Sports2D), läuft lokal ohne Grafikkarte.
Winkel stammen aus einem 2D-Bild und sind nur bei freier Sicht brauchbar.
"""
import argparse, csv, json, os
import cv2
import numpy as np

SIDES = {"links": dict(sh=5, el=7, wr=9, hip=11, kn=13, an=15),
         "rechts": dict(sh=6, el=8, wr=10, hip=12, kn=14, an=16)}
BONES = [("sh", "el"), ("el", "wr"), ("sh", "hip"), ("hip", "kn"), ("kn", "an")]
JOINTS = {"ellbogen": ("sh", "el", "wr"), "huefte": ("sh", "hip", "kn"), "knie": ("hip", "kn", "an")}
MAIN = {"bank": "ellbogen", "beuge": "knie", "heben": "huefte"}
MIN_VIS = 0.5


def angle(a, b, c):
    u, v = a - b, c - b
    n = np.linalg.norm(u) * np.linalg.norm(v)
    return float(np.degrees(np.arccos(np.clip(u @ v / n, -1, 1)))) if n else float("nan")


def trunk_lean(p):
    """0 = aufrecht, 90 = liegend."""
    mid_sh, mid_hip = (p[5] + p[6]) / 2, (p[11] + p[12]) / 2
    d = mid_sh - mid_hip
    return float(np.degrees(np.arctan2(abs(d[0]), abs(d[1]))))


def pick(poses, art, last):
    """Trainierende Person wählen, nicht den Spotter: bei Bank die liegende, sonst die größte; dann dranbleiben."""
    def size(p): return float(np.ptp(p[:, 0]) * np.ptp(p[:, 1]))
    if art == "bank":
        poses = [p for p in poses if trunk_lean(p[:, :2]) > 45]
    if not poses:
        return None
    if last is not None:
        near = min(poses, key=lambda p: np.linalg.norm(p[[11, 12], :2].mean(0) - last))
        return near
    return max(poses, key=size)


def detect(a, cap, src):
    """Alle Personen in jedem n-ten Bild erkennen. Ergebnis wird gespeichert, damit Wiederholen schnell geht."""
    cache = os.path.join(a.aus, "punkte.npz")
    key = json.dumps([os.path.abspath(a.video), os.path.getsize(a.video), a.fps, a.von, a.bis])
    if os.path.exists(cache):
        z = np.load(cache)
        if str(z["key"]) == key:
            return list(z["t"]), [z["p"][z["idx"] == i] for i in range(len(z["t"]))]
    from rtmlib import BodyWithFeet
    model = BodyWithFeet(mode="balanced", backend="onnxruntime", device="cpu")
    every = max(1, round(src / a.fps)); T, people, n = [], [], -1
    while cap.grab():
        n += 1; t = n / src
        if t > a.bis:
            break
        if n % every or t < a.von:
            continue
        img = cap.retrieve()[1]
        f = min(1.0, 1280 / max(img.shape[:2]))
        k, s = model(cv2.resize(img, None, fx=f, fy=f) if f < 1 else img)
        T.append(t); people.append(np.dstack([np.asarray(k) / f, np.asarray(s)]) if len(k) else np.zeros((0, 26, 3)))
    idx = np.concatenate([np.full(len(p), i) for i, p in enumerate(people)]) if people else np.zeros(0)
    np.savez_compressed(cache, key=key, t=np.array(T), p=np.concatenate(people) if people else np.zeros((0, 26, 3)), idx=idx)
    return T, people


def smooth(v, k=5):
    out = np.full(len(v), np.nan)
    for i in range(len(v)):
        w = v[max(0, i - k // 2): i + k // 2 + 1]
        if np.isfinite(w).sum() >= 2:
            out[i] = np.nanmedian(w)
    return out


def find_reps(t, v, min_range=35):
    ok = np.isfinite(v)
    if ok.sum() < 10:
        return []
    lo, hi = np.nanpercentile(v, [5, 95])
    if hi - lo < min_range:
        return []
    enter, leave = lo + .35 * (hi - lo), lo + .7 * (hi - lo)
    reps, start = [], None
    for i in np.where(ok)[0]:
        if start is None and v[i] < enter:
            start = i
        elif start is not None and v[i] > leave:
            seg = v[start:i + 1]
            b = start + int(np.nanargmin(seg))
            top = lo + .9 * (hi - lo)  # Hochphase endet fast gestreckt, nicht schon bei der Zählschwelle
            end = next((j for j in range(i, len(v)) if t[j] - t[i] < 2.5 and np.isfinite(v[j]) and v[j] >= top), i)
            reps.append((b, end)); start = None
    return reps


def draw(img, p, side, text):
    img = img.copy()
    for name, col in (("links", (235, 140, 50)), ("rechts", (40, 120, 240))):
        j = SIDES[name]
        for a, b in BONES:
            if min(p[j[a], 2], p[j[b], 2]) >= MIN_VIS:
                cv2.line(img, tuple(p[j[a], :2].astype(int)), tuple(p[j[b], :2].astype(int)), col, 5 if name == side else 2)
    cv2.rectangle(img, (0, 0), (img.shape[1], 46), (0, 0, 0), -1)
    cv2.putText(img, text, (10, 32), cv2.FONT_HERSHEY_SIMPLEX, .8, (255, 255, 255), 2)
    return img


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("video"); ap.add_argument("--art", choices=MAIN, required=True)
    ap.add_argument("--aus", required=True)
    ap.add_argument("--fps", type=float, default=10); ap.add_argument("--von", type=float, default=0)
    ap.add_argument("--bis", type=float, default=1e9)
    a = ap.parse_args(); os.makedirs(a.aus, exist_ok=True)

    cap = cv2.VideoCapture(a.video)
    if not cap.isOpened():
        raise SystemExit("Video nicht lesbar")
    src = cap.get(cv2.CAP_PROP_FPS) or 30
    T, people = detect(a, cap, src)
    P, last = [], None
    for ppl in people:
        p = pick(list(ppl), a.art, last)
        if p is not None:
            last = p[[11, 12], :2].mean(0)
        P.append(p)
    T = np.array(T); joint = MAIN[a.art]

    # eine Seite fürs ganze Video, sonst springen die Winkel
    def series(side, name):
        ids = [SIDES[side][k] for k in JOINTS[name]]
        return np.array([angle(*(p[i, :2] for i in ids)) if p is not None and min(p[i, 2] for i in ids) >= MIN_VIS else np.nan for p in P])
    side = max(SIDES, key=lambda s: np.isfinite(series(s, joint)).sum())
    ang = {k: smooth(series(side, k)) for k in JOINTS}
    ang["neigung"] = smooth(np.array([trunk_lean(p[:, :2]) if p is not None else np.nan for p in P]))
    reps = find_reps(T, ang[joint])
    rnd = lambda x: None if not np.isfinite(x) else round(float(x), 1)
    out = dict(video=os.path.basename(a.video), art=a.art, seite=side, gelenk=joint, bilder=len(T),
               gelenk_sichtbar_prozent=round(100 * float(np.isfinite(series(side, joint)).mean()), 1) if len(T) else 0,
               wiederholungen=[dict(nr=i + 1, tiefpunkt_s=rnd(T[b]), hoch_s=rnd(T[e] - T[b]), **{k: rnd(v[b]) for k, v in ang.items()})
                               for i, (b, e) in enumerate(reps)])
    json.dump(out, open(os.path.join(a.aus, "ergebnis.json"), "w"), indent=1, ensure_ascii=False)
    with open(os.path.join(a.aus, "winkel.csv"), "w", newline="") as f:
        c = csv.writer(f); c.writerow(["t", *ang])
        for i, t in enumerate(T): c.writerow([round(t, 2), *(rnd(v[i]) for v in ang.values())])

    tiles = []
    for i, (b, _) in enumerate(reps[:12]):
        cap.set(cv2.CAP_PROP_POS_FRAMES, round(T[b] * src)); ok, img = cap.read()
        if ok and P[b] is not None:
            im = draw(img, P[b], side, f"Wdh {i + 1}  {T[b]:.1f}s  {joint} {ang[joint][b]:.0f}")
            tiles.append(cv2.resize(im, (480, round(480 * im.shape[0] / im.shape[1]))))
    if tiles:
        while len(tiles) % 3: tiles.append(np.zeros_like(tiles[0]))
        cv2.imwrite(os.path.join(a.aus, "uebersicht.jpg"), np.vstack([np.hstack(tiles[i:i + 3]) for i in range(0, len(tiles), 3)]))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
