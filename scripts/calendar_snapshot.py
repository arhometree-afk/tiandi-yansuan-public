"""Read the 1.5.0 calendar reference exported from sxtwl 2.0.7.
Only the four fields used by this skill plus the annual term rows are provided.
"""
from datetime import date
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
import gzip
import json
import hashlib

HASHES = {
    "day-table.gz":"7f335cd1f11f5d71934fb6968a36676e4c70cec38d86b4a2d17b6daef46ee302",
    "term-table.gz":"cdf3cae60345eed6a8dab449150e14da31862c985f785e96b338bdabae2a7ff0",
}


@lru_cache(maxsize=2)
def _read(name):
    raw=(Path(__file__).resolve().parent/"data"/name).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=HASHES[name]:
        raise ValueError("历表缺失或不完整，请核实安装包")
    return gzip.decompress(raw)


class Day:
    def __init__(self,y,m,d):
        k=(date(y,m,d)-date(1901,1,1)).days*5
        raw=_read("day-table.gz")
        if not 0<=k<=len(raw)-5:
            raise ValueError("超出预计算历表范围")
        self.y,self.m,self.d,self.tg,self.dz=raw[k:k+5]

    def getLunarYear(self):
        return self.y+1900

    def getLunarMonth(self):
        return self.m%16

    def getLunarDay(self):
        return self.d

    def isLunarLeap(self):
        return self.m>=16

    def getDayGZ(self):
        return SimpleNamespace(tg=self.tg,dz=self.dz)


fromSolar=Day


@lru_cache(maxsize=1)
def _index():
    terms=json.loads(_read("term-table.gz"))
    jd={}
    for rows in terms.values():
        for _,n,y,m,d,h,minute,s in rows:
            jd[n]=SimpleNamespace(Y=y,M=m,D=d,h=h,m=minute,s=s)
    return terms,jd


def getJieQiByYear(year):
    return [SimpleNamespace(jqIndex=r[0],jd=r[1]) for r in _index()[0][str(year)]]


def JD2DD(jd):
    return _index()[1][jd]
