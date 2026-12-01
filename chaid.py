"""Nominal CHAID with Pearson tests and Stirling-number adjustment."""
from math import comb
import numpy as np
from scipy.stats import chi2_contingency


def stirling(n, k):
    counts = [1] + [0]*k
    for _ in range(n):
        counts = [0] + [counts[j-1] + j*counts[j] for j in range(1, k+1)]
    return counts[k]


def p_value(table):
    table = table[:, table.sum(axis=0) > 0]
    return 1.0 if min(table.shape) < 2 else chi2_contingency(table, correction=False).pvalue


def merge(values, target, alpha, min_leaf):
    categories, indices = np.unique(values, return_inverse=True)
    groups = [(category,) for category in categories]
    table = np.zeros((len(groups), 2), dtype=int)
    np.add.at(table, (indices, target), 1)
    while len(groups) > 1:
        small = set(np.flatnonzero(table.sum(axis=1) < min_leaf))
        pairs = [(p_value(table[[i, j]]), i, j)
                 for i in range(len(groups)) for j in range(i+1, len(groups))
                 if not small or i in small or j in small]
        p, i, j = max(pairs)
        adjusted = min(1.0, p * comb(len(groups), 2))
        if not small and adjusted < alpha:
            break
        groups[i] += groups.pop(j)
        table[i] += table[j]
        table = np.delete(table, j, axis=0)
    score = min(1.0, p_value(table) * stirling(len(categories), len(groups)))
    return score, groups


class CHAID:
    def fit(self, frame, target, max_depth=3, min_leaf=80):
        self.columns = list(frame.columns)
        data = frame.to_numpy(dtype=str)
        target = np.asarray(target, dtype=int)

        def grow(x, y, depth):
            node = {"rate": (y.sum()+1)/(len(y)+2), "n": len(y)}
            if depth == max_depth or len(y) < 2*min_leaf or len(np.unique(y)) < 2:
                return node
            p, column, groups = min(
                (p, j, groups) for j in range(x.shape[1])
                for p, groups in [merge(x[:, j], y, .05, min_leaf)])
            if p*x.shape[1] >= .05:
                return node
            node.update(column=column, adjusted_p=p*x.shape[1], children=[])
            for group in groups:
                keep = np.isin(x[:, column], group)
                node["children"].append((group, grow(x[keep], y[keep], depth+1)))
            return node

        self.tree = grow(data, target, 0)
        return self

    def predict(self, frame):
        def score(row):
            node = self.tree
            while "children" in node:
                match = next((child for group, child in node["children"]
                              if row[node["column"]] in group), None)
                if match is None:
                    break
                node = match
            return node["rate"]
        return np.array([score(row) for row in frame[self.columns].to_numpy(dtype=str)])
