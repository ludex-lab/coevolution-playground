"""w55 independent integer-only oracle (shares no code with targeted_review.py).

Rationals are (numerator, denominator) integer pairs. Gains use the covariance identity
gain = cov^2 / (p1 * p0), a different formula from the engine. Valid documents only.
"""
import json
import math


def rn(n, d):
    if d < 0:
        n, d = -n, -d
    g = math.gcd(n, d)
    return (n // g, d // g)


def rp(s):
    a, _, b = s.partition("/")
    return rn(int(a), int(b or "1"))


def add(x, y):
    return rn(x[0] * y[1] + y[0] * x[1], x[1] * y[1])


def sub(x, y):
    return rn(x[0] * y[1] - y[0] * x[1], x[1] * y[1])


def mul(x, y):
    return rn(x[0] * y[0], x[1] * y[1])


def div(x, y):
    return rn(x[0] * y[1], x[1] * y[0])


def lt(x, y):
    return x[0] * y[1] < y[0] * x[1]


def tot(xs):
    s = (0, 1)
    for x in xs:
        s = add(s, x)
    return s


def txt(x):
    return str(x[0]) if x[1] == 1 else "%d/%d" % x


ZERO, ONE, HALF = (0, 1), (1, 1), (1, 2)


class Model:
    def __init__(self, doc):
        self.grid = [rp(s) for s in doc["grid"]]
        self.prior = [rp(s) for s in doc["prior"]]
        order = [b["id"] for b in doc["bins"]]
        self.bins = {bid: (order.index(bid), rp(b["l1"]), rp(b["l0"])) for b in doc["bins"] for bid in [b["id"]]}
        self.items = doc["items"]
        self.thr = rp(doc["threshold"])
        self.alpha = rp(doc["alpha"])
        self.budget = doc["budget"]
        self.cap = doc["ring_cap"]
        self.seed = doc["seed"]
        self.stop = doc.get("stop_on_decision", True)
        self.policy = doc.get("policy")
        self.above = [lt(self.thr, g) for g in self.grid]

    def lik(self, i, g, state):
        _, l1, l0 = self.bins[self.items[i]["bin"]]
        pres = mul(g, l1)
        absn = mul(sub(ONE, g), l0)
        if state == "present":
            return pres
        if state == "absent":
            return absn
        return add(pres, absn)

    def post(self, state):
        w = []
        for g, p in zip(self.grid, self.prior):
            x = p
            for i in range(len(self.items)):
                x = mul(x, self.lik(i, g, state.get(i, "none")))
            w.append(x)
        z = tot(w)
        return [div(x, z) for x in w]

    def q(self, i):
        _, l1, l0 = self.bins[self.items[i]["bin"]]
        out = []
        for g in self.grid:
            a = mul(g, l1)
            out.append(div(a, add(a, mul(sub(ONE, g), l0))))
        return out

    def cov_gain(self, post, i, val):
        q = self.q(i)
        p1 = tot(mul(p, x) for p, x in zip(post, q))
        p0 = sub(ONE, p1)
        if p1 == ZERO or p0 == ZERO:
            return ZERO
        eq = tot(mul(mul(p, x), v) for p, x, v in zip(post, q, val))
        ev = tot(mul(p, v) for p, v in zip(post, val))
        c = sub(eq, mul(p1, ev))
        return div(mul(c, c), mul(p1, p0))

    def hi(self, post):
        return tot(p for p, a in zip(post, self.above) if a)

    def gate(self, post):
        h = self.hi(post)
        if not lt(h, sub(ONE, self.alpha)):
            return "ESCALATE", "rate_above_threshold", h
        if not lt(self.alpha, h):
            return "HEALTHY", "rate_at_or_below_threshold", h
        return "HOLD", "undecided", h

    def keys(self, n):
        x, ks = self.seed, []
        for _ in range(n):
            x = (1103515245 * x + 12345) % 2147483648
            ks.append(x)
        return ks

    def choose(self, post, taken, pol, used):
        cand = [i for i in range(len(self.items)) if i not in taken and used.get(self.items[i]["ring"], 0) < self.cap]
        if not cand:
            return None, None
        if pol == "first_k":
            return cand[0], (cand[0], 1)
        if pol == "random_lcg":
            ks = self.keys(len(self.items))
            b = cand[0]
            for i in cand[1:]:
                if ks[i] < ks[b]:
                    b = i
            return b, (ks[b], 1)
        if pol == "max_score":
            b = cand[0]
            for i in cand[1:]:
                if self.bins[self.items[i]["bin"]][0] > self.bins[self.items[b]["bin"]][0]:
                    b = i
            return b, None
        if pol == "uncertain":
            def dist(i):
                p1 = tot(mul(p, x) for p, x in zip(post, self.q(i)))
                d = sub(p1, HALF)
                return (abs(d[0]), d[1])
            b, bd = cand[0], dist(cand[0])
            for i in cand[1:]:
                d = dist(i)
                if lt(d, bd):
                    b, bd = i, d
            return b, bd
        val = [(1, 1) if a else ZERO for a in self.above] if pol == "target_vr" else self.grid
        b, bg = cand[0], self.cov_gain(post, cand[0], val)
        for i in cand[1:]:
            g = self.cov_gain(post, i, val)
            if lt(bg, g):
                b, bg = i, g
        return b, bg


FIELD = {"target_vr": "target_gain", "theta_vr": "theta_gain", "max_score": "score_bin",
         "uncertain": "distance_to_half", "random_lcg": "lcg_key", "first_k": "position"}
POLS = ["target_vr", "theta_vr", "max_score", "uncertain", "random_lcg", "first_k"]


def start(m):
    return {i: it["review"] for i, it in enumerate(m.items) if it["review"] != "none"}


def rank_lines(doc):
    m = Model(doc)
    st = start(m)
    post = m.post(st)
    v, why, h = m.gate(post)
    lines = ["%s %s" % (v, why), "p_above=%s" % txt(h)]
    taken, used = dict(st), {}
    for _ in range(m.budget):
        i, k = m.choose(post, taken, m.policy, used)
        if i is None:
            break
        it = m.items[i]
        taken[i] = "x"
        used[it["ring"]] = used.get(it["ring"], 0) + 1
        shown = it["bin"] if m.policy == "max_score" else txt(k)
        lines.append("review %s ring=%s %s=%s" % (it["id"], it["ring"], FIELD[m.policy], shown))
    return lines


def run_one(m, pol):
    st = start(m)
    post = m.post(st)
    n, used = 0, {}
    v, why, h = m.gate(post)
    while n < m.budget:
        if m.stop and v != "HOLD":
            break
        i, k = m.choose(post, st, pol, used)
        if i is None:
            if v == "HOLD":
                why = "ring_caps_or_pool_exhausted"
            break
        if pol in ("target_vr", "theta_vr") and k == ZERO:
            break
        st[i] = m.items[i]["truth"]
        n += 1
        used[m.items[i]["ring"]] = used.get(m.items[i]["ring"], 0) + 1
        post = m.post(st)
        v, why, h = m.gate(post)
    if why == "undecided":
        why = "budget_exhausted"
    mean = tot(mul(p, g) for p, g in zip(post, m.grid))
    var = tot(mul(p, mul(sub(g, mean), sub(g, mean))) for p, g in zip(post, m.grid))
    return v, why, n, h, mean, var


def simulate_lines(doc):
    m = Model(doc)
    res = {p: run_one(m, p) for p in POLS}
    t = res["target_vr"]
    if t[0] == "HOLD":
        top = "HOLD " + t[1]
    elif any(res[p][0] != "HOLD" and res[p][0] != t[0] for p in POLS):
        top = "ESCALATE policies_disagree"
    else:
        top = t[0] + " " + t[1]
    lines = [top]
    for p in POLS:
        v, why, n, h, mean, var = res[p]
        lines.append("%s verdict=%s reason=%s reviews=%d p_above=%s mean=%s var=%s" % (p, v, why, n, txt(h), txt(mean), txt(var)))
    return lines


def lines_for(text):
    doc = json.loads(text)
    return rank_lines(doc) if doc["schema"] == "w55-rank/1" else simulate_lines(doc)
