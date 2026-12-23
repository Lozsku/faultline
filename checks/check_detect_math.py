"""Does the detector count correctly? No shop needed: uv run -m checks.check_detect_math"""
from checks.tools import check
from detect import compare, quantile, symptoms

INF = float('inf')


def shot(page, status, process, *counts, buckets=(0.005, 0.01, 0.025, INF)):
    return {(page, status, bucket, process): n for bucket, n in zip(buckets, counts)}


P = '/products'
check('all under 5 ms: the median is about 2.5', quantile({0.005: 100, 0.01: 100, INF: 100}, 0.5) == 2.5)
check('half in 5-10 ms, half in 10-25: the median is 10', abs(quantile({0.005: 0, 0.01: 50, 0.025: 100, INF: 100}, 0.5) - 10) < 1e-9)
check('too few requests: no opinion', quantile({0.005: 3, INF: 3}, 0.5) is None and not compare(shot(P, 200, 'a', 4, 4, 4, 4), {}))
before, now = shot(P, 200, 'a', 100, 100, 100, 100), shot(P, 200, 'a', 110, 110, 110, 110)
check('only what is new counts', compare(now, before)[P][0] == 10)
check('healthy: no symptoms', symptoms(now, before) == {})
restarted = before | shot(P, 200, 'b', 8, 8, 8, 8)
check('a restarted process starts from zero', compare(restarted, before)[P][0] == 8)
failing = now | shot(P, 500, 'a', 10, 10, 10, 10)
check('the first failures ever are seen at once', symptoms(failing, before) == {f'{P} failing': '50% of requests'})
slow = shot(P, 200, 'a', 100, 100, 120, 120)
check('slow is seen', list(symptoms(slow, before)) == [f'{P} slow'])
check('quick failures cannot hide slow successes', len(symptoms(slow | shot(P, 500, 'a', 50, 50, 50, 50), before)) == 2)
check('nothing happened: no symptoms', symptoms(before, before) == {})
unlucky = shot(P, 200, 'a', 116, 116, 117, 118)
check('two unlucky customers of 18 are no incident (the real false alarm)', symptoms(unlucky, before) == {} and symptoms(unlucky, before, hurt=1))
check('three are', list(symptoms(shot(P, 200, 'a', 115, 115, 117, 118), before)) == [f'{P} slow'])
check('two failures of 18 are no incident, three are', [len(symptoms(now | shot(P, 500, 'a', *[n] * 4), before)) for n in (2, 3)] == [0, 1])
