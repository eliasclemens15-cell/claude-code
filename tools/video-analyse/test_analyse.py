"""Prüft Zählung und Personenwahl ohne Video und ohne Modell:  python test_analyse.py"""
import numpy as np
from analyse import find_reps, pick, smooth

t = np.arange(0, 20, .1)
v = 105 + 70 * np.cos(2 * np.pi * t / 4)          # 5 Wiederholungen, Tiefpunkt bei 2, 6, 10, 14, 18 s
noisy = v + np.random.default_rng(1).normal(0, 4, len(t)); noisy[[33, 80, 121]] = 20; noisy[50:52] = np.nan
reps = find_reps(t, smooth(noisy))
assert len(reps) == 5, reps
assert all(abs(t[b] - x) < .4 for (b, _), x in zip(reps, (2, 6, 10, 14, 18))), [t[b] for b, _ in reps]
assert find_reps(t, 150 + np.random.default_rng(2).normal(0, 3, len(t))) == []   # Stillstand: nichts erfinden
assert find_reps(t, np.full(len(t), np.nan)) == []


def person(sh, hip):
    p = np.ones((26, 3)); p[[5, 6], :2] = sh; p[[11, 12], :2] = hip; p[15, :2] = (hip[0], hip[1] + 300); return p


lifter, spotter = person((100, 500), (400, 520)), person((250, 100), (250, 500))
assert pick([spotter, lifter], "bank", None) is lifter
assert pick([spotter], "bank", None) is None
print("alles ok")
