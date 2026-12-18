"""HELACR WSN simulator (prototype). Run: pip install networkx && python helacr_sim.py
All link quality is MODELLED (distance + random noise), not measured."""
import json, math, random, statistics as st
from pathlib import Path
import networkx as nx

CFG = dict(n=100, field=100, bs=(50, 125), e0=0.5, rng=50, bits=4000, ctrl=200,
           elec=50e-9, fs=10e-12, mp=0.0013e-12, da=5e-9, retries=3, max_rounds=3000,
           seeds=20, min_pdr=0.5)
W_CH = (0.4, 0.2, 0.25, 0.15)   # energy, distance, link, load
W_RT = (0.35, 0.3, 0.25, 0.1)   # tx energy, ETX penalty, next-hop depletion, load
D0 = math.sqrt(CFG["fs"] / CFG["mp"])
BS = CFG["n"]                   # index of the Base Station

def tx_e(bits, d):
    amp = CFG["fs"] * d**2 if d < D0 else CFG["mp"] * d**4
    return bits * (CFG["elec"] + amp)

class Net:
    def __init__(self, seed):
        r = random.Random(seed)
        n = CFG["n"]
        self.pos = [(r.uniform(0, CFG["field"]), r.uniform(0, CFG["field"])) for _ in range(n)] + [CFG["bs"]]
        self.d = [[math.dist(a, b) for b in self.pos] for a in self.pos]
        self.p = [[min(0.98, max(0.1, 1 - 0.6 * (d / 100)**2 + r.gauss(0, 0.08))) for d in row] for row in self.d]
        self.e = [CFG["e0"]] * n
        self.rand = random.Random(seed + 1000)
        self.load = [0] * n
        self.ctrl_bits = 0

    def alive(self, i):
        return i == BS or self.e[i] > 0

    def spend(self, i, j):
        if i == BS: return True
        ok = self.e[i] >= j
        self.e[i] = max(0.0, self.e[i] - j)
        return ok

    def send(self, i, j, bits=None):
        """Data transmission with retries. Returns True if delivered."""
        bits = bits or CFG["bits"]
        for _ in range(CFG["retries"]):
            if not (self.alive(i) and self.alive(j)): return False
            if not self.spend(i, tx_e(bits, self.d[i][j])): return False
            if self.rand.random() < self.p[i][j]:
                return self.spend(j, bits * CFG["elec"])
        return False

    def control(self, heads, members):
        """CH adverts and member join messages."""
        c = CFG["ctrl"]
        for h in heads:
            self.spend(h, tx_e(c, CFG["rng"])); self.ctrl_bits += c
        for i, h in members.items():
            self.spend(i, len(heads) * c * CFG["elec"])
            self.spend(i, tx_e(c, self.d[i][h])); self.spend(h, c * CFG["elec"]); self.ctrl_bits += c

def clustered_round(net, members, routes, alive):
    """Members -> CH (aggregate) -> route to BS. Returns readings delivered."""
    held = {h: (1 if net.alive(h) else 0) for h in routes}
    for i, h in members.items():
        if net.alive(i) and net.send(i, h): held[h] += 1
    got = 0
    for h, path in routes.items():
        if not held[h] or not path or not net.spend(h, held[h] * CFG["bits"] * CFG["da"]): continue
        ok = True
        for a, b in zip(path, path[1:]):
            if not net.send(a, b): ok = False; break
            if b != BS: net.load[b] += 1
        if ok: got += held[h]
    return got

class Direct:
    def __init__(self, net): self.net = net
    def round(self, r, alive):
        return sum(self.net.send(i, BS) for i in alive)

class Leach:
    P = 0.05
    def __init__(self, net): self.net, self.last = net, {}
    def round(self, r, alive):
        net, period = self.net, int(1 / self.P)
        t = self.P / (1 - self.P * (r % period))
        heads = [i for i in alive if r - self.last.get(i, -period) >= period and net.rand.random() < t]
        if not heads: return sum(net.send(i, BS) for i in alive)
        for h in heads: self.last[h] = r
        members = {i: min(heads, key=lambda h: net.d[i][h]) for i in alive if i not in heads}
        net.control(heads, members)
        return clustered_round(net, members, {h: [h, BS] for h in heads}, alive)

class Helacr:
    def __init__(self, net, use_link=True):
        self.net, self.use_link, self.heads = net, use_link, []
        self.members, self.routes, self.ref, self.age = {}, {}, {}, 0

    def needs_update(self, alive):
        net = self.net
        used = set(self.heads) | {v for p in self.routes.values() for v in p[:-1]}
        return (not self.heads or self.age >= 20 or len(alive) != self.n_alive
                or any(not net.alive(v) for v in used)
                or any(net.e[h] < 0.8 * self.ref[h] for h in self.heads))

    def elect(self, alive):
        net, R = self.net, CFG["rng"]
        nb = {i: [j for j in alive if j != i and net.d[i][j] <= R] for i in alive}
        avg_e = st.mean(net.e[i] for i in alive)
        elig = [i for i in alive if net.e[i] >= 0.8 * avg_e]
        cost = {i: (st.mean(net.d[i][j] for j in nb[i]) if nb[i] else R) + net.d[i][BS] for i in elig}
        qual = {i: st.mean(net.p[i][j] for j in nb[i]) if nb[i] else 0 for i in elig}
        def norm(v, i):
            lo, hi = min(v.values()), max(v.values())
            return 1.0 if hi == lo else (v[i] - lo) / (hi - lo)
        top = max(net.load) or 1
        we, wd, wq, wl = W_CH
        if not self.use_link: wq = 0
        score = {i: we * net.e[i] / CFG["e0"] + wd * (1 - norm(cost, i)) + wq * norm(qual, i)
                    + wl * (1 - net.load[i] / top) for i in elig}
        k, heads = max(1, round(0.08 * len(alive))), []
        for i in sorted(elig, key=score.get, reverse=True):
            if len(heads) < k and all(net.d[i][h] > 25 for h in heads): heads.append(i)
        return heads

    def route(self, alive):
        net, R = self.net, CFG["rng"]
        a, b, c, d = W_RT
        if not self.use_link: b = 0
        G, top = nx.DiGraph(), max(net.load) or 1
        G.add_node(BS)
        for i in alive:
            for j in alive + [BS]:
                if i == j or net.d[i][j] > R or (self.use_link and net.p[i][j] < CFG["min_pdr"]): continue
                w = a * tx_e(1, net.d[i][j]) / tx_e(1, R) + b * min(1, 1 / net.p[i][j] - 1)
                if j != BS:
                    w += c * (1 - net.e[j] / CFG["e0"]) + d * net.load[j] / top
                G.add_edge(j, i, weight=w)          # reversed: one Dijkstra from BS
        return {i: p[::-1] for i, p in nx.single_source_dijkstra_path(G, BS).items()}

    def round(self, r, alive):
        net = self.net
        if self.needs_update(alive):
            self.heads = self.elect(alive)
            paths = self.route(alive)
            size = {h: 0 for h in self.heads}
            cap = 2 * len(alive) / max(1, len(self.heads))
            self.members, loners = {}, []
            for i in alive:
                if i in size: continue
                near = [h for h in size if net.d[i][h] <= CFG["rng"] and size[h] < cap]
                if not near: loners.append(i); continue
                h = min(near, key=lambda h: 0.4 * net.d[i][h] / CFG["rng"]
                        + (0.4 * min(1, 1 / net.p[i][h] - 1) if self.use_link else 0) + 0.2 * size[h] / cap)
                self.members[i] = h; size[h] += 1
            net.control(self.heads, self.members)
            self.routes = {h: paths.get(h) or [h, BS] for h in self.heads + loners}  # no short path: go direct
            self.ref, self.age, self.n_alive = {h: net.e[h] for h in self.heads}, 0, len(alive)
        self.age += 1
        return clustered_round(net, self.members, self.routes, alive)

PROTOCOLS = {"Direct": Direct, "LEACH": Leach, "HELACR": Helacr,
             "HELACR-noLink": lambda net: Helacr(net, use_link=False)}

def run(name, seed, record=False):
    net, n = Net(seed), CFG["n"]
    proto = PROTOCOLS[name](net)
    fnd = hnd = lnd = None
    sent = got = 0
    series, snaps = [], []
    for r in range(CFG["max_rounds"]):
        alive = [i for i in range(n) if net.alive(i)]
        ok = proto.round(r, alive)
        sent += len(alive); got += ok
        left = sum(net.alive(i) for i in range(n))
        if fnd is None and left < n: fnd = r + 1
        if hnd is None and left <= n / 2: hnd = r + 1
        if record and r % 10 == 0:
            series.append(dict(round=r, alive=left, energy=round(sum(net.e), 3), pdr=round(ok / len(alive), 3)))
        if record and name.startswith("HELACR") and r % 50 == 0:
            snaps.append(dict(round=r, e=[round(x, 3) for x in net.e], heads=proto.heads[:],
                              members=dict(proto.members), routes=dict(proto.routes)))
        if left == 0: lnd = r + 1; break
    cap = CFG["max_rounds"]
    summary = dict(FND=fnd or cap, HND=hnd or cap, LND=lnd or cap, PDR=got / sent,
                   delivered=got, ctrl_bits_per_reading=net.ctrl_bits / max(1, got))
    return summary, series, snaps

if __name__ == "__main__":
    out = dict(config=CFG, summary={}, series={}, snapshots=[], nodes=Net(0).pos)
    for name in PROTOCOLS:
        rows = []
        for s in range(CFG["seeds"]):
            summ, series, snaps = run(name, s, record=(s == 0))
            rows.append(summ)
            if s == 0:
                out["series"][name] = series
                if name == "HELACR": out["snapshots"] = snaps
        out["summary"][name] = {k: dict(mean=round(st.mean(x[k] for x in rows), 3),
                                        sd=round(st.stdev([x[k] for x in rows]), 3) if len(rows) > 1 else 0)
                                for k in rows[0]}
        print(name, {k: v["mean"] for k, v in out["summary"][name].items()}, flush=True)
    with open(Path(__file__).resolve().parent.parent / "dashboard" / "public" / "results.json", "w") as f:
        json.dump(out, f)
